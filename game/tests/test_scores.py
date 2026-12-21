import sqlite3
import time
from threading import Event
import pygame
import pytest
from angrybirds import community
from angrybirds.pygame_client import PygameClient
from angrybirds.levels import save_level, load_level
from angrybirds.scores import Library, layout


def test_library(tmp_path):
    home = tmp_path / "with spaces"
    path = home / "library.db"
    save_level(load_level("level1"), home / "saved_levels/builder_level_02.json")
    (home / "saved_levels/builder_level_03.json").write_text("{")
    (home / "data").mkdir()
    with sqlite3.connect(home / "data/physics_game.db") as legacy:
        legacy.execute("CREATE TABLE local_high_scores(level_id,score)")
        legacy.execute("INSERT INTO local_high_scores VALUES ('level1',1200)")
    with pytest.warns(UserWarning):
        lib = Library(path, home)
    assert lib.best("level1") == 1200 and not lib.record("level1", 800)
    assert lib.record("level1", 1600)
    (key,) = lib.levels()
    lib.record(key, 100)
    level = lib.levels()[key]
    level.name = "Changed"
    lib.save(level, key)
    assert Library(path, None).best(key) == 100
    level.birds.pop()
    lib.save(level, key)
    assert lib.best(key) == 0 and lib.best("level1") == 1600
    lib.delete(key)
    with pytest.warns(UserWarning):
        assert not Library(path, home).levels()


def press(ui, *keys):
    for key in keys:
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=chr(key)))
        ui._handle_events()
        ui._draw()


def wait(ui):
    deadline = time.monotonic() + 3
    while ui.worker.pending:
        ui.worker.poll()
        assert time.monotonic() < deadline
        time.sleep(0.001)


def test_menu_and_retry(tmp_path, monkeypatch):
    calls = []

    def request(path, body):
        calls.append((path, body))
        if path == "/scores":
            if len(calls) == 2:
                raise OSError
            return {}
        return dict(
            id=1,
            name="Ranked",
            layout=layout(load_level("level1")),
            token=str(len(calls)),
        )

    monkeypatch.setattr(community, "request", request)
    lib = Library(tmp_path / "game.db", None)
    lib.save(load_level("level1"), "1")
    ui = PygameClient(lib)
    press(ui, pygame.K_b, pygame.K_p)
    ui.engine.state.won = True
    ui._record_completed_score()
    press(ui, 27, pygame.K_m, 49, 13, pygame.K_r)
    ui.engine.state.won = True
    ui.engine.state.score = 100
    ui._record_completed_score()
    assert not calls and lib.best("1") == 100
    ui._ranked("1")
    wait(ui)
    ui.engine.state.won = True
    ui.engine.state.score = 500
    ui._record_completed_score()
    ui._record_completed_score()
    wait(ui)
    press(ui, pygame.K_t)
    wait(ui)
    assert calls[1] == calls[2] and lib.best("1") == 100
    press(ui, pygame.K_r)
    wait(ui)
    assert ui.attempt.token == "4"
    press(ui, 27)
    assert ui.mode == "community" and ui.attempt is None
    press(ui, 27, 49)
    assert not ui.attempt.token


def test_late(tmp_path, monkeypatch):
    gate = Event()

    def slow(path, body):
        gate.wait(2)
        return [{"id": 1}]

    monkeypatch.setattr(community, "request", slow)
    ui = PygameClient(Library(tmp_path / "game.db", None))
    press(ui, pygame.K_c, 27, 49)
    gate.set()
    deadline = time.monotonic() + 3
    while ui.worker.results.empty():
        assert time.monotonic() < deadline
        time.sleep(0.001)
    ui.worker.poll()
    assert not ui.rows and ui.mode == "level"


def test_builder_restart_and_publish(tmp_path, monkeypatch):
    db = tmp_path / "folder with spaces" / "game.db"
    ui = PygameClient(Library(db, None))
    press(ui, pygame.K_b)
    ui.engine.add_builder_bird("red")
    ui.engine.place_builder_item("pig1", 910, 500)
    press(ui, pygame.K_s, 13, 27)
    ui = PygameClient(Library(db, None))
    press(ui, pygame.K_b, pygame.K_l, 49)
    assert len(ui.engine.state.pigs) == 1
    calls = []

    def publish(path, body):
        calls.append((path, body))
        return {"id": 23}

    monkeypatch.setattr(community, "request", publish)
    press(ui, 27, pygame.K_m, 49, pygame.K_p)
    assert not calls
    press(ui, 13)
    wait(ui)
    assert ui.published_id == 23
    assert set(calls[0][1]) == {"layout", "author", "name"}
    assert "id" not in calls[0][1]["layout"]


def test_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("GAME_API_URL", "")
    ui = PygameClient(Library(tmp_path / "game.db", None))
    press(ui, pygame.K_c)
    wait(ui)
    assert ui.worker.failed
    press(ui, 27, 49)
    assert ui.attempt.mode == "local"


def test_display_name_survives_restart(tmp_path):
    path = tmp_path / "game.db"
    ui = PygameClient(Library(path, None))
    assert ui.player.isalnum() and ui.player[-2:].isdigit() and len(ui.player) <= 20
    assert Library(path, None).player_name() == ui.player
    ui._rename()
    ui.name_input = "  Alex  "
    ui._apply_name()
    assert ui.player == Library(path, None).player_name() == "Alex"


@pytest.mark.parametrize(
    "code,headers,message",
    [
        (409, {}, "already in Community"),
        (429, {"Retry-After": "600"}, "midnight UTC"),
        (429, {}, "minute"),
        (507, {}, "Community is full"),
    ],
)
def test_publication_errors(monkeypatch, code, headers, message):
    def reject(path, body):
        raise community.HTTPError(path, code, "Rejected", headers, None)

    monkeypatch.setattr(community, "request", reject)
    worker = community.Worker()
    worker.send("/levels", {}, lambda _: pytest.fail("Publish should fail"))
    deadline = time.monotonic() + 3
    while worker.pending:
        worker.poll()
        assert time.monotonic() < deadline
        time.sleep(0.001)
    assert message in worker.message
