"""Exercise the game's rendered hit regions using SDL mouse events only."""

import time

import pygame
import pytest

from angrybirds import community
from angrybirds.levels import load_level
from angrybirds.pygame_client import PygameClient
from angrybirds.scores import Library, layout


def wait(game):
    deadline = time.monotonic() + 3
    while game.worker.pending:
        game.worker.poll()
        assert time.monotonic() < deadline
        time.sleep(0.001)


@pytest.fixture
def game(tmp_path):
    return PygameClient(Library(tmp_path / "profile.db", None))


def click(game, label, drop=None):
    game._draw()
    rect = next(rect for text, rect, action in game.buttons if text == label and action)
    drag(game, rect.center, drop or rect.center)


def drag(game, start, end):
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=start, button=1))
    pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=end))
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=end, button=1))
    game._handle_events()
    game._draw()


def test_first_visit(game):
    click(game, "How to play")
    click(game, "Close")
    click(game, "Play")
    click(game, "Play")
    click(game, "Back")
    assert game.mode == "story"
    click(game, "Back")
    click(game, "My Levels")
    click(game, "Level Builder")
    click(game, "Birds")
    click(game, "Blue")
    click(game, "Tools")
    click(game, "Pigs")
    click(game, "Pig", (750, 585))
    click(game, "Tools")
    click(game, "Back")
    assert game.dialog == "discard"
    click(game, "Cancel")
    click(game, "Playtest")
    click(game, "Edit")
    click(game, "Save")
    click(game, "Save new")
    click(game, "View My Levels")
    assert game.mode == "personal" and len(game.rows) == 1
    click(game, "Play")
    drag(game, (190, 525), (80, 575))
    assert game.engine.state.flying
    click(game, "Ability")
    assert len(game.engine.state.birds_in_flight) == 3
    click(game, "Back")
    click(game, "Edit")
    click(game, "Blocks")
    click(game, "Boxes")
    click(game, "Wood", (750, 650))
    click(game, "Load")
    click(game, "Load")
    assert game.dialog == "load_confirm"
    click(game, "Cancel")
    click(game, "Back")
    click(game, "Replace")
    click(game, "Replace")
    click(game, "Back")
    assert len(game.rows) == 1 and len(game.rows[0].objects) == 1
    click(game, "Delete")
    click(game, "Cancel")
    assert len(game.library.levels()) == 1
    click(game, "Delete")
    click(game, "Delete")
    assert not game.library.levels()


def test_mouse_community(game, monkeypatch):
    level = load_level("level1")
    game.library.save(level)
    row = dict(id=18, name=level.name, author="Player")
    calls = []

    def request(path, body):
        calls.append(path)
        if path == "/levels":
            return row
        if path.startswith("/levels?"):
            return [row]
        if path.startswith("/leaderboard"):
            return []
        if path.endswith("/sessions"):
            return dict(row, layout=layout(level), token="test")
        raise AssertionError(path)

    monkeypatch.setattr(community, "request", request)
    click(game, "My Levels")
    click(game, "Publish")
    assert not calls
    click(game, "Publish")
    wait(game)
    click(game, "Community")
    wait(game)
    click(game, "Leaderboard")
    wait(game)
    click(game, "Play ranked")
    wait(game)
    assert game.attempt.token == "test"
    click(game, "Back")
    assert game.mode == "board" and not game.attempt
    click(game, "Back")
    assert game.mode == "community" and game.rows == [row]
    click(game, "Back")
    assert game.mode == "home" and len(calls) == 4


def test_retry_and_page(game, monkeypatch):
    results = iter([None, range(6), range(5, 6)])

    def request(path, body):
        rows = next(results)
        if rows is None:
            raise OSError()
        return [dict(id=i, name=str(i), author="A") for i in rows]

    monkeypatch.setattr(community, "request", request)
    click(game, "Community")
    wait(game)
    click(game, "Retry")
    wait(game)
    assert len(game.rows) == 5
    click(game, "Next")
    wait(game)
    assert len(game.rows) == 1 and game.page == 1
