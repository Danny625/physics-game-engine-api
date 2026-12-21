import os
from pathlib import Path
import secrets
import time
from typing import Annotated

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from api.schemas import Publish, Start, Finish

Limit = Annotated[int, Query(ge=1, le=50)]


def create_app(database_url=None):
    url = database_url or os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("Set DATABASE_URL to a PostgreSQL database")
    app = FastAPI(title="Community levels")

    def connect():
        return psycopg.connect(url, row_factory=dict_row, connect_timeout=10)

    with connect() as db:
        db.execute(Path(__file__).with_name("001.sql").read_text())

    # Single-process fixed minute window. Reject streaming writes without a length.
    counts = {}

    @app.middleware("http")
    async def bounds(request: Request, call_next):
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if not size.isdecimal() or len(size) > 5 or int(size) > 32768:
                return JSONResponse({"detail": "Body must fit 32 KiB"}, 413)
            minute = int(time.monotonic() / 60)
            if counts.get("window") != minute:
                counts.clear()
                counts["window"] = minute
            ip = request.client.host if request.client else "unknown"
            counts[ip] = counts.get(ip, 0) + 1
            if counts[ip] > 60:
                return JSONResponse({"detail": "Try again next minute"}, 429)
        return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, error):
        return JSONResponse(
            {"detail": "Invalid layout, display name or submission"}, 422
        )

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/levels")
    def levels(limit: Limit = 20, offset: int = Query(0, ge=0, le=100000)):
        with connect() as db:
            return db.execute(
                "SELECT id,name,author,created_at FROM published ORDER BY id DESC LIMIT %s OFFSET %s",
                (limit, offset),
            ).fetchall()

    def fetch(db, level_id):
        row = db.execute("SELECT * FROM published WHERE id=%s", (level_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Unknown level")
        return row

    @app.get("/levels/{level_id}")
    def level(level_id: int):
        with connect() as db:
            return fetch(db, level_id)

    @app.post("/levels", status_code=201)
    def publish(data: Publish):
        with connect() as db:
            return db.execute(
                "INSERT INTO published(name,author,layout) VALUES (%s,%s,%s) RETURNING id,name,author",
                (data.name, data.author, Jsonb(data.layout.model_dump())),
            ).fetchone()

    @app.post("/levels/{level_id}/sessions", status_code=201)
    def start(level_id: int, data: Start):
        with connect() as db:
            snapshot = fetch(db, level_id)
            db.execute("DELETE FROM attempts WHERE expires < now() AND score IS NULL")
            session = db.execute(
                "INSERT INTO attempts(level_id,player,token) VALUES (%s,%s,%s) RETURNING token,expires",
                (level_id, data.player, secrets.token_urlsafe(32)),
            ).fetchone()
            return snapshot | session

    @app.post("/scores")
    def finish(data: Finish):
        with connect() as db:
            run = db.execute(
                """SELECT id,level_id,player,score,completed,expires
                FROM attempts WHERE token=%s FOR UPDATE""",
                (data.token,),
            ).fetchone()
            if not run:
                raise HTTPException(404, "Unknown session")
            if run["score"] is not None:
                if run["score"] != data.score:
                    raise HTTPException(409, "Already completed")
                return run | {"ranked": True}
            # Serialize finishes on this level so concurrent wins share one cutoff.
            db.execute(
                "SELECT id FROM published WHERE id=%s FOR NO KEY UPDATE",
                (run["level_id"],),
            )
            result = db.execute(
                """UPDATE attempts SET score=%s, completed=clock_timestamp()
                WHERE id=%s AND expires>clock_timestamp()
                RETURNING id,level_id,player,score,completed,expires""",
                (data.score, run["id"]),
            ).fetchone()
            if not result:
                raise HTTPException(410, "Session expired")
            removed = db.execute(
                """DELETE FROM attempts WHERE id IN (
                    SELECT id FROM attempts WHERE level_id=%s AND score IS NOT NULL
                    ORDER BY score DESC,id OFFSET 8
                ) RETURNING id""",
                (run["level_id"],),
            ).fetchall()
            return result | {"ranked": all(row["id"] != run["id"] for row in removed)}

    @app.get("/leaderboard/{level_id}")
    def board(level_id: int, limit: Limit = 8):
        with connect() as db:
            return db.execute(
                """SELECT player,score,row_number() OVER (ORDER BY score DESC,id) AS rank
                FROM attempts WHERE level_id=%s AND score IS NOT NULL ORDER BY score DESC,id LIMIT %s""",
                (level_id, min(limit, 8)),
            ).fetchall()

    return app
