from hashlib import sha256
from ipaddress import ip_address
import os
from pathlib import Path
import secrets
from time import monotonic, time
from typing import Annotated

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from api.schemas import Publish, Start, Finish

CLEANUP_AT = 450
MAX_LEVELS = 500
DAILY_LIMIT = 3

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

    counts = {}

    def client_ip(request):
        # Only the Render deployment sits behind its managed edge proxy.
        if os.getenv("RENDER") == "true":
            address = (
                request.headers.get("cf-connecting-ip")
                or request.headers.get("x-forwarded-for", "").partition(",")[0]
            )
            try:
                return str(ip_address(address.strip()))
            except ValueError:
                pass
        return request.client.host if request.client else "unknown"

    # Single-process fixed minute window. Reject streaming writes without a length.
    @app.middleware("http")
    async def bounds(request: Request, call_next):
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if not size.isdecimal() or len(size) > 5 or int(size) > 32768:
                return JSONResponse({"detail": "Body must fit 32 KiB"}, 413)
            minute = int(monotonic() / 60)
            if counts.get("window") != minute:
                counts.clear()
                counts["window"] = minute
            ip = client_ip(request)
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

    @app.get("/levels/{level_id}")
    def level(level_id: int):
        with connect() as db:
            row = db.execute(
                "SELECT id,name,author,layout,created_at FROM published WHERE id=%s",
                (level_id,),
            ).fetchone()
            if not row:
                raise HTTPException(404, "Unknown level")
            return row

    @app.post("/levels", status_code=201)
    def publish(data: Publish, request: Request):
        layout = Jsonb(data.layout.model_dump())
        with connect() as db:
            # One publisher at a time across workers. Roll back cleanup if insert fails.
            db.execute("SELECT pg_advisory_xact_lock(73101)")
            now = time()
            day, seconds = divmod(int(now), 86400)  # UTC midnight
            key = sha256(f"{day}:{client_ip(request)}".encode()).digest()
            counts = db.execute(
                """SELECT count(*) AS total, count(*) FILTER (WHERE publisher_key=%s) AS today
                FROM published""",
                (key,),
            ).fetchone()
            if counts["today"] >= DAILY_LIMIT:
                raise HTTPException(
                    429,
                    "Daily publication limit reached",
                    headers={"Retry-After": str(86400 - seconds)},
                )
            if db.execute(
                "SELECT 1 FROM published WHERE layout=%s", (layout,)
            ).fetchone():
                raise HTTPException(409, "This layout is already published")

            count = counts["total"]
            if count >= CLEANUP_AT:
                stale = db.execute(
                    """SELECT id FROM published
                    WHERE last_played_at < now() - interval '30 days'
                    ORDER BY last_played_at, id LIMIT 1 FOR UPDATE SKIP LOCKED"""
                ).fetchone()
                if stale:
                    db.execute("DELETE FROM attempts WHERE level_id=%s", (stale["id"],))
                    db.execute("DELETE FROM published WHERE id=%s", (stale["id"],))
                    count -= 1
            if count >= MAX_LEVELS:
                raise HTTPException(507, "Community is full. Try again later")
            # Discard previous days' quota keys on the next successful publication.
            db.execute(
                """UPDATE published SET publisher_key=NULL
                WHERE publisher_key IS NOT NULL AND created_at < to_timestamp(%s)""",
                (day * 86400,),
            )
            return db.execute(
                """INSERT INTO published(name,author,layout,publisher_key,created_at,last_played_at)
                VALUES (%s,%s,%s,%s,to_timestamp(%s),to_timestamp(%s)) RETURNING id,name,author""",
                (data.name, data.author, layout, key, now, now),
            ).fetchone()

    @app.post("/levels/{level_id}/sessions", status_code=201)
    def start(level_id: int, data: Start):
        with connect() as db:
            db.execute("DELETE FROM attempts WHERE expires < now() AND score IS NULL")
            snapshot = db.execute(
                """UPDATE published SET last_played_at=clock_timestamp() WHERE id=%s
                RETURNING id,name,author,layout,created_at""",
                (level_id,),
            ).fetchone()
            if not snapshot:
                raise HTTPException(404, "Unknown level")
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
