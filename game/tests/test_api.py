import os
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
def client():
    with TestClient(create_app(url)) as c:
        yield c


def publish(c):
    r = c.post(
        "/levels",
        json={
            "name": "CI demo",
            "author": "QA",
            "layout": layout(load_level("level1")),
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
