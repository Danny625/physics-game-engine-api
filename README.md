# Physics game engine and community API

Drag a bird back, release to launch and clear all pigs. The desktop game works offline after installation. The shared server is pending deployment. Community needs a configured service.

## Play

Install Python 3.14 with pip. Start in the repository root. On macOS and Linux run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r player.txt
.venv/bin/python play.py
```

On Windows use PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r player.txt
.\.venv\Scripts\python.exe play.py
```

Repeat only the last line to play again. With the environment activated, use `python play.py`. Absolute paths also work from outside the repository. Windows users can instead double-click `play_game.bat` for setup and launch. Run `.\play_game.bat update` to refresh packages explicitly. The original `python game/pygame_main.py` entry point still works.

| Where | Controls |
|---|---|
| Home | 1–5 built-ins, B builder, M personal levels, C community, N display name |
| Play | Drag and release, Space activates special abilities, H help, R replay, Esc home |
| Builder | Choose birds and drag objects from the palette. S saves a new draft, L loads, Replace updates the current draft. P playtests, E returns to editing. |
| My levels | Left/right pages, 1–8 select, Enter plays locally. P then Enter publishes only this saved layout, title and display name. |
| Community | Left/right pages, 1–8 select, L leaderboard, Enter ranked play. R requests a fresh session. |

Names are public and unverified. Use 1–28 letters, digits, spaces or simple punctuation. Publishing requires 1–20 birds, 1–40 pigs and at most 100 blocks. Save edits locally first. Each publication gets a new ID and an empty leaderboard. Retrying publication after a lost response can create another copy.

## Design and storage

```text
Pygame → local physics engine
       → Library → SQLite (built-ins, drafts, personal bests)
       → HTTP worker → FastAPI → PostgreSQL (snapshots, attempts)
```

The original engine, renderer, builder, JSON layouts and separate API came first. This refactor connects them through explicit run types. Playtests never score. Local wins only update the matching SQLite best. Renaming preserves a best, editing the layout clears it. Ranked wins use the session returned with the canonical snapshot. A row lock makes equal retries idempotent and rejects conflicting scores. Ties favor earlier session IDs. Sessions limit duplicate submissions but cannot prove anyone played or earned the score.

SQLite lives in `physics_game_engine/data/library.sqlite3` under these folders

- macOS — `~/Library/Application Support`
- Windows — `%LOCALAPPDATA%`
- Linux — `$XDG_DATA_HOME` or `~/.local/share`

Set `PHYSICS_GAME_HOME` to replace the entire physics_game_engine directory. First use imports old system-temp physics_game_engine saves (or the specified override), reading saved_levels/builder_*.json and data/physics_game.db without modifying them. Warnings identify unreadable files. Imported paths stay recorded after deletion. Legacy temp files already purged by the OS cannot be recovered.

## Development and two-player demo

Activate the virtual environment and run `python -m pip install -r requirements.txt`. In a server-only terminal set DATABASE_URL to a dedicated PostgreSQL connection using your secret manager. Use TLS for hosted PostgreSQL. From the root run

```sh
cd game
python -m uvicorn api.app:create_app --factory --no-access-log
```

Startup applies api/001.sql and requires DATABASE_URL. Alternatively build from the root with `docker build -t physics-api .` and run `docker run --rm -p 8000:8000 -e DATABASE_URL physics-api` with a database reachable from Docker. Only the API is copied. Use /health and PORT (default 8000). For Render Free verify a free workspace without a payment method first. Bandwidth and build overages can be billed with a payment method. Check provider terms before deploying.

In two separate player terminals set `export GAME_API_URL=http://127.0.0.1:8000` (PowerShell `$env:GAME_API_URL='http://127.0.0.1:8000'`). Use separate PHYSICS_GAME_HOME directories and launch both games. Remote URLs require HTTPS. Choose names with N. Save and publish a draft on A. Open C on B, choose its public ID and win. Reopen C on A and press L after selecting that ID. The author must also play through C to rank.

Free servers may sleep. Community shows an animated wait with a 90-second socket timeout. Esc returns immediately and ignores late replies. Requests already sent may finish on the server. T retries failures, including the same score token while the result stays open. There is no background sync, health check at launch or automatic keepalive.

### HTTP example

With the development service running, use Python from the developer environment

```python
import httpx
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=90) as c:
    layout = dict(birds=["red"], pigs=[dict(x=850,y=450)], objects=[],
                  stars=dict(one=100,two=200,three=300))
    key = c.post("/levels", json=dict(name="Demo",author="A",layout=layout)).raise_for_status().json()["id"]
    session = c.post(f"/levels/{key}/sessions",json={"player":"B"}).raise_for_status().json()
    result = {"token":session["token"],"score":300}
    c.post("/scores",json=result).raise_for_status()
    print(c.get(f"/leaderboard/{key}").json())
```

See /docs for pagination and schemas. Send JSON with Content-Length up to 32 KiB. Writes are limited to 60 per minute per client IP per process. Sessions expire after two hours. Starting a run prunes expired unfinished attempts. Keep tokens out of logs.

From game/ run `python -m pytest -q`. Set TEST_DATABASE_URL to a disposable PostgreSQL database to include API tests. Tests create records. CI runs headless desktop tests on all three systems and a Linux PostgreSQL and Docker job.

## 🎨 Asset Credits

This project was built for learning and portfolio purposes. The artwork is not original, and this project is not affiliated with Rovio or the official Angry Birds franchise.

- Angry Birds logo image from the Angry Birds Wiki
- Bird, pig, block, background, star, and UI sprites adapted from GitHub user `estevaofon`'s Angry Birds Python resources
