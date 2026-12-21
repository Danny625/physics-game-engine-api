import os
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi.testclient import TestClient
from api.app import create_app
from angrybirds.levels import load_level
from angrybirds.scores import layout

url = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not url, reason="Set TEST_DATABASE_URL to a disposable PostgreSQL database"
)


@pytest.fixture
def client(monkeypatch):
    # Each test has its own publication quota and capacity.
    schema = "test_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as db:
        db.execute(f"CREATE SCHEMA {schema}")
        isolated = psycopg.conninfo.make_conninfo(
            url, options=f"-csearch_path={schema}"
        )
        monkeypatch.setitem(globals(), "url", isolated)
        try:
            with TestClient(create_app(isolated)) as c:
                yield c
        finally:
            db.execute(f"DROP SCHEMA {schema} CASCADE")


def publish(c, level="level1"):
    r = c.post(
        "/levels",
        json={
            "name": "CI demo",
            "author": "QA",
            "layout": layout(load_level(level)),
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_health_and_list(client):
    assert client.get("/health").json() == {"status": "ok"}
    key = publish(client)
    row = client.get("/levels?limit=1").json()[0]
    assert row["id"] == key and "layout" not in row
    assert client.get("/levels?limit=51").status_code == 422


def test_two_players(client):
    key = publish(client)
    with TestClient(create_app(url)) as other:

        def start(c, name):
            r = c.post(f"/levels/{key}/sessions", json={"player": name})
            assert r.json()["layout"] == client.get(f"/levels/{key}").json()["layout"]
            return r.json()["token"]

        first = start(client, "A")
        second = start(other, "B")
        third = start(other, "A")
        body = {"token": second, "score": 1200}

        def submit(c):
            return c.post("/scores", json=body)

        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(submit, [client, other])
        assert a.status_code == 200 and a.json() == b.json() == submit(client).json()
        assert client.post("/scores", json=dict(body, score=100)).status_code == 409
        for token, points in [(third, 100), (first, 1200)]:
            assert client.post(
                "/scores", json={"token": token, "score": points}
            ).is_success
        assert other.get(f"/leaderboard/{key}").json() == [
            {"rank": 1, "player": "A", "score": 1200},
            {"rank": 2, "player": "B", "score": 1200},
            {"rank": 3, "player": "A", "score": 100},
        ]
        edited = layout(load_level("level1"))
        edited["birds"] = ["red"]
        new = client.post(
            "/levels", json={"name": "Edited", "author": "QA", "layout": edited}
        ).json()["id"]
        assert other.get(f"/levels/{key}").json()["layout"]["birds"] != edited["birds"]
        assert other.get(f"/leaderboard/{new}").json() == []
        assert len(client.get(f"/leaderboard/{key}").json()) == 3


def test_invalid(client):
    data = layout(load_level("level1"))
    data["objects"][0]["material"] = "plastic"
    assert (
        client.post(
            "/levels", json={"name": "Test", "author": "A", "layout": data}
        ).status_code
        == 422
    )
    assert client.post("/levels", content="x" * 33000).status_code == 413
    key = publish(client)
    token = client.post(f"/levels/{key}/sessions", json={"player": "A"}).json()["token"]
    for extra in (
        {"player": "B"},
        {"level_id": key},
        {"score": -1},
        {"score": True},
        {"score": 999999},
    ):
        assert (
            client.post(
                "/scores", json=dict({"token": token, "score": 100}, **extra)
            ).status_code
            == 422
        )
    assert client.post("/scores", json={"score": 0}).status_code == 422
    assert (
        client.post("/scores", json={"score": 0, "token": "x" * 43}).status_code == 404
    )
    with psycopg.connect(url) as db:
        db.execute("UPDATE attempts SET expires=now() WHERE token=%s", (token,))
    assert client.post("/scores", json={"score": 0, "token": token}).status_code == 410


def test_top_eight_runs(client):
    key = publish(client)
    sessions = f"/levels/{key}/sessions"
    board = f"/leaderboard/{key}"
    tokens = [
        client.post(sessions, json={"player": "BlueFalcon42"}).json()["token"]
        for _ in range(13)
    ]

    def finish(i):
        body = {"token": tokens[i], "score": i * 100}
        return client.post("/scores", json=body).raise_for_status().json()

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(finish, range(12)))
    assert finish(12)["ranked"]
    assert finish(12)["ranked"]  # Retrying a retained score is safe.
    expected = [
        {"rank": i, "player": "BlueFalcon42", "score": 1300 - 100 * i}
        for i in range(1, 9)
    ]
    for score in [0, 500]:  # A later session loses a tie at the cutoff.
        token = client.post(sessions, json={"player": "Other"}).json()["token"]
        body = {"token": token, "score": score}
        assert client.post("/scores", json=body).json()["ranked"] is False
        assert client.post("/scores", json=body).status_code == 404
    assert client.get(board + "?limit=50").json() == expected
    assert client.get(board + "?limit=2").json() == expected[:2]
    with psycopg.connect(url) as db:
        assert db.execute(
            "SELECT count(*) FROM attempts WHERE level_id=%s", (key,)
        ).fetchone() == (8,)


def test_existing_boards(client):
    keys = [publish(client), publish(client, "level2")]
    with psycopg.connect(url) as db:
        for key in keys:
            db.execute(
                """INSERT INTO attempts(level_id,player,token,score)
                SELECT %s,'Old',%s || i, i*100 FROM generate_series(1,10) i""",
                (key, f"old-{key}-"),
            )
    token = client.post(f"/levels/{keys[0]}/sessions", json={"player": "A"}).json()[
        "token"
    ]
    create_app(url)
    with psycopg.connect(url) as db:
        for key in keys:
            assert db.execute(
                "SELECT count(score),min(score) FROM attempts WHERE level_id=%s", (key,)
            ).fetchone() == (8, 300)
    assert client.post("/scores", json={"token": token, "score": 2000}).json()["ranked"]


def submission(n):
    return dict(name="New", author="QA", layout=layout(load_level(f"level{n}")))


def test_publish_limits(client):
    key = publish(client)
    duplicate = dict(submission(1), name="Renamed", author="Other")
    assert client.post("/levels", json=duplicate).status_code == 409
    assert "publisher_key" not in client.get(f"/levels/{key}").json()
    publish(client, "level2")
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda n: client.post("/levels", json=submission(n)), [3, 4])
        )
    assert sorted(r.status_code for r in results) == [201, 429]
    with TestClient(create_app(url)) as restarted:
        blocked = restarted.post("/levels", json=submission(5))
        assert blocked.status_code == 429 and "Retry-After" in blocked.headers
        assert restarted.post(
            f"/levels/{key}/sessions", json={"player": "A"}
        ).is_success
    with TestClient(create_app(url), client=("192.0.2.2", 1234)) as other:
        publish(other, "level5")


def seed(n):
    with psycopg.connect(url) as db:
        db.execute(
            """INSERT INTO published(name,author,layout)
            SELECT 'Seed','QA',jsonb_build_object('seed', i) FROM generate_series(1,%s) i""",
            (n,),
        )


def test_cleanup_threshold_and_activity(client):
    seed(449)
    with psycopg.connect(url) as db:
        db.execute(
            """UPDATE published SET last_played_at=now() - (40-id)*interval '1 day'
                      WHERE id <= 3"""
        )
        db.execute("""INSERT INTO attempts(level_id,player,token,score)
                      VALUES (2,'A','old',100)""")
    publish(client)
    assert client.get("/levels/2").is_success
    assert client.post("/levels", json=submission(1)).status_code == 409
    assert client.get("/levels/2").is_success
    assert client.post("/levels/1/sessions", json={"player": "A"}).is_success
    publish(client, "level2")
    assert client.get("/levels/1").is_success
    assert client.get("/levels/2").status_code == 404
    assert client.get("/levels/3").is_success
    assert client.get("/leaderboard/2").json() == []
    with psycopg.connect(url) as db:
        assert db.execute("SELECT count(*) FROM published").fetchone() == (450,)


def test_hard_cap(client):
    seed(499)
    with ThreadPoolExecutor(2) as pool:
        statuses = pool.map(
            lambda n: client.post("/levels", json=submission(n)).status_code, [1, 2]
        )
    assert sorted(statuses) == [201, 507]
    with psycopg.connect(url) as db:
        assert db.execute("SELECT count(*) FROM published").fetchone() == (500,)
        db.execute(
            "UPDATE published SET last_played_at=now()-interval '31 days' WHERE id=1"
        )
    publish(client, "level3")
    assert client.get("/levels/1").status_code == 404
    assert client.post("/levels", json=submission(4)).status_code == 507


def test_midnight_reset(client, monkeypatch):
    # Last second of a UTC day, followed by the first second of the next.
    midnight = 21000 * 86400
    monkeypatch.setattr("api.app.time", lambda: midnight - 1)
    for n in (1, 2, 3):
        publish(client, f"level{n}")
    response = client.post("/levels", json=submission(4))
    assert response.status_code == 429 and response.headers["Retry-After"] == "1"
    monkeypatch.setattr("api.app.time", lambda: midnight)
    publish(client, "level4")
    with psycopg.connect(url) as db:
        assert db.execute("SELECT count(publisher_key) FROM published").fetchone() == (
            1,
        )


def test_proxy_quota(client, monkeypatch):
    monkeypatch.delenv("RENDER", raising=False)
    for n in (1, 2, 3):
        publish(client, f"level{n}")
    headers = {"CF-Connecting-IP": "192.0.2.1", "X-Forwarded-For": "192.0.2.2"}
    assert (
        client.post("/levels", json=submission(4), headers=headers).status_code == 429
    )

    monkeypatch.setenv("RENDER", "true")
    assert (
        client.post("/levels", json=submission(4), headers=headers).status_code == 201
    )
    for n in (1, 2):
        data = submission(n)
        data["layout"]["pigs"][0]["x"] = 77
        assert client.post("/levels", json=data, headers=headers).status_code == 201
    headers["X-Forwarded-For"] = "192.0.2.3, 192.0.2.4"
    assert (
        client.post("/levels", json=submission(5), headers=headers).status_code == 429
    )
    del headers["CF-Connecting-IP"]
    assert (
        client.post("/levels", json=submission(5), headers=headers).status_code == 201
    )
