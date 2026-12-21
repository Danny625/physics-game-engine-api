# 🐦 Physics Game Engine + Level Sharing API

A local-first 2D physics game upgraded from an Angry Birds-inspired class project into a more complete Python software engineering project.

Play five built-in levels, build your own, and track personal bests offline. The optional **Community** menu shares a copy of a saved level and gives it a separate leaderboard. Click **Community** to browse the [live service](https://physics-game-danny625.onrender.com/levels) or **My Levels** to play a personal level.

## 📥 Desktop downloads

**Download, extract, and play.** No Python, terminal, or installer required.

| Download for your computer | Open after extracting |
|---|---|
| [Windows · x64 (ZIP)](https://github.com/Danny625/slingshot-engine/releases/latest/download/PhysicsGame-Windows.zip) | `PhysicsGame.exe` |
| [macOS · Apple silicon (ZIP)](https://github.com/Danny625/slingshot-engine/releases/latest/download/PhysicsGame-macOS.zip) | `PhysicsGame.app` |
| [Linux · x64 (tar.gz)](https://github.com/Danny625/slingshot-engine/releases/latest/download/PhysicsGame-Linux.tar.gz) | `PhysicsGame` |

Extract the whole archive and keep its files together. On Windows, right-click the ZIP and choose **Extract All**. On a Mac, double-click the ZIP, then drag the app to **Applications**. On Linux, use your file manager’s **Extract** command.

Windows and macOS may warn or block launch because these builds lack a paid signing certificate and Apple notarization. Linux requires a compatible desktop environment. To update, extract the [latest release](https://github.com/Danny625/slingshot-engine/releases/latest) into a fresh folder. Your levels and scores stay in your user profile.

## 🍿 Demo

[![32-second gameplay demo showing a shot in Level 5, building Triple Stack and winning a ranked run](docs/demo/preview.gif)](https://raw.githubusercontent.com/Danny625/slingshot-engine/main/docs/demo/physics-game.mp4)

[Download the full-resolution video](https://raw.githubusercontent.com/Danny625/slingshot-engine/main/docs/demo/physics-game.mp4) · MP4 · 32 seconds · 1.9 MB

Watch **Triple Stack** go from a personal draft to a published level. One blue bird splits into three and clears the level for **1,600 points**. Recorded in v1.1.0 with scripted mouse navigation and a local Community server. The names and scores are demo data.

## 📸 Screenshots

| Home | My Levels · Local scores |
|:---:|:---:|
| [![Home menu with four ways to play](docs/screenshots/home.png)](docs/screenshots/home.png) | [![Triple Stack draft and personal best](docs/screenshots/my-levels.png)](docs/screenshots/my-levels.png) |
| **Gameplay · Level 5** | **Builder · Triple Stack** |
| [![Aiming a shot at three towers in Level 5](docs/screenshots/gameplay.png)](docs/screenshots/gameplay.png) | [![Arranging blocks and targets in Builder](docs/screenshots/builder-mode.png)](docs/screenshots/builder-mode.png) |
| **Community · Published levels** | **Leaderboard · Ranked scores** |
| [![Community level browser listing Triple Stack first](docs/screenshots/community.png)](docs/screenshots/community.png) | [![Triple Stack leaderboard with four completed runs](docs/screenshots/leaderboard.png)](docs/screenshots/leaderboard.png) |

## Contents

- [Demo](#-demo)
- [Screenshots](#-screenshots)
- [Quick Start](#-quick-start)
- [What This Project Shows](#-what-this-project-shows)
- [Technologies](#-technologies)
- [Features](#-features)
- [How to Play](#-how-to-play)
- [How to Run the API](#-how-to-run-the-api)
- [How to Run Tests](#-how-to-run-tests)
- [Docker](#-docker)
- [Architecture](#-architecture)
- [Example API Payloads](#-example-api-payloads)
- [Runtime Data](#-runtime-data)
- [Design Decisions](#-design-decisions)
- [What I Learned](#-what-i-learned)
- [Future Improvements](#-future-improvements)
- [Packaging](#-packaging)
- [Asset Credits](#-asset-credits)

## 🚀 Quick Start

These instructions are for running from source. For desktop builds see [Desktop downloads](#-desktop-downloads).

Use Python 3.14. Clone the repository and open the project folder.

```bash
git clone https://github.com/Danny625/slingshot-engine.git
cd slingshot-engine
```

On Windows, double-click `play_game.bat` to set up and launch the game. Use `play_game.bat update` only when you want to refresh dependencies. For isolated screenshots, use `play_screenshot_mode.bat`.

### Manual macOS/Linux setup

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r player.txt
.venv/bin/python play.py
```

### Manual Windows setup

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r player.txt
.\.venv\Scripts\python.exe play.py
```

After setup, repeat just the last command for your operating system. With the environment activated, run `python play.py`. You can also pass an absolute path to `play.py` from another folder. The original `python game/pygame_main.py` still works. The player install includes Pygame and the certifi HTTPS certificate bundle. Offline startup makes no network requests.

## 🧠 What This Project Shows

The original class project grew into a desktop game with a separate physics engine, level builder and FastAPI backend.

- Modular Python architecture
- Game logic separated from rendering and input
- JSON serialization/deserialization for reusable levels
- SQLite for personal drafts and bests, PostgreSQL for community levels and ranked runs
- FastAPI backend for level and leaderboard data
- Pytest coverage for engine, persistence, serialization, and API behavior
- Dockerized backend setup for reproducible local execution
- Clean project layout with the playable game, backend, assets, and tests organized under `game/`

## 📦 Technologies

- Python
- Pygame
- FastAPI
- SQLite and PostgreSQL
- pytest
- Docker
- JSON

## ✨ Features

### 🎮 Modern Pygame Game

Launch birds, hit structures, pop pigs and earn stars. Pygame handles input and drawing while the engine simulates each shot locally.

### 🧱 Builder Mode

Builder Mode lets you create, edit, save, load, and playtest custom levels.

- Add birds to the launch queue
- Place pigs and structures
- Clear birds separately from structures
- Playtest custom layouts
- Save levels with custom names
- Load saved builder levels
- Replace edited saves
- Delete saved levels
- Page through saved levels when the list grows

### 💾 Saved Levels and Personal Bests

Save creates a new draft. Replace updates the selected draft. A rename keeps its best score. Changing the layout clears only that draft’s best. Deleting one draft leaves the others in place. Builder playtests never record scores.

### 🐦 Multiple Bird Types

- **Red Bird** — standard impact bird
- **Yellow Bird** — speed burst
- **Blue Bird** — splits into three smaller birds
- **Mighty Eagle** — redirects downward into a vertical slam

### 🌐 FastAPI Backend

Publishing creates a snapshot. Later edits stay on your computer. Publishing a changed layout creates a new public ID and leaderboard.

```text
GET /health
POST /levels
GET /levels
GET /levels/{level_id}
POST /levels/{level_id}/sessions
POST /scores
GET /leaderboard/{level_id}
```

## 🎮 How to Play

Choose **Play** for the five built-in levels or **My Levels** for a saved draft. Drag a bird back from the slingshot and release to launch. Click during flight to use a special ability. Pop all the pigs before you run out of birds.

| Where | Mouse | Optional keys |
|---|---|---|
| Home | Choose Play, Level Builder, My Levels or Community. Use Change name to personalize your scores. | 1–5 built-in level, B builder, M my levels, C community, N name |
| In a level | Click Ability during flight, Help for controls or Replay to start over. | Space ability, H help, R replay |
| Level Builder | Choose birds and drag objects from the palette. Click Playtest, then Edit to return. Use Save for a new copy, Replace to update a draft or Load to open another. | P playtest, E edit, S save, L load |
| My Levels | Play, Edit, Delete or Publish a copy. Review the title and public name before confirming. | 1–5 select, Enter play, P publish |
| Community | Click Leaderboard to see scores or Play ranked to compete. | 1–5 select, L leaderboard, Enter play |

The game suggests a name like **BlueFalcon42** and remembers it locally. Click **Change name** to choose another. Past runs keep the name used when you played.

Each public level keeps its **eight highest winning runs**. You can earn multiple spots, even with the same name. Ties favor the earlier start. Scores outside the top eight are discarded. Your offline personal bests are separate.

You can keep the suggested title and player name without typing. After saving, click **View My Levels** to find the draft. Use **Back** or Esc to return, and the page buttons or arrow keys to browse longer lists.

Published titles and display names are public. The game accepts up to 20 characters for a display name and 28 for a title. Use letters, digits, spaces or simple punctuation. Publishing requires 1–20 birds, 1–40 pigs and at most 100 blocks. Save edits locally first. Each publication gets a new ID and an empty leaderboard. If a response is lost, check Community before retrying.

**Publishing limits.** Each IP address can publish three levels per day, resetting at midnight UTC. Only successful uploads count. An identical layout already in Community cannot be published again under a different name.

**Community capacity.** Below 450 levels, nothing expires. At 450 or more, each successful publication replaces at most one level, choosing the least recently played level inactive for over 30 days. Its leaderboard goes with it. Starting a ranked run resets that level’s timer. At 500 levels with no eligible replacement, publishing pauses until a spot opens. Local drafts stay on your device.

The [community API](https://physics-game-danny625.onrender.com/health) runs on Render Free and may sleep between visits. Community shows an animated wait with a 90-second socket timeout. **Cancel** or Esc returns immediately and ignores late replies. Requests already sent may finish on the server. **Retry** or T retries failures, including the same score token while the result stays open. There is no background sync, health check at launch or automatic keepalive.

## 🌐 How to Run the API

Skip this section if you only want to play. The hosted API uses Neon PostgreSQL. To develop locally, activate the virtual environment and run `python -m pip install -r requirements.txt`. In a server-only terminal set `DATABASE_URL` to a dedicated PostgreSQL connection using your secret manager. Use TLS for hosted PostgreSQL. From the root run

```sh
cd game
python -m uvicorn api.app:create_app --factory --no-access-log
```

Startup applies `api/001.sql` and requires `DATABASE_URL`. Explore the [interactive API docs](http://127.0.0.1:8000/docs) after startup.

### Two-player demo

1. Use the built-in service address for a shared demo. To use a local server instead, in two player terminals set `export GAME_API_URL=http://127.0.0.1:8000` or `$env:GAME_API_URL='http://127.0.0.1:8000'` in PowerShell. Use separate `PHYSICS_GAME_HOME` folders. Remote servers require HTTPS.
2. Launch the game twice. Click **Change name** to choose different public display names.
3. In the first client, save a draft in **Level Builder**. Click **View My Levels**, then **Publish** and confirm. Note the public ID.
4. In the second client, open **Community**, find that ID and click **Play ranked**. Win the level.
5. In the first client, open **Community** and click **Leaderboard** for the same ID. The author can compete here too.

## 🧪 How to Run Tests

From `game/` run `python -m pytest -q`. Set `TEST_DATABASE_URL` to a disposable PostgreSQL database to include API tests. Tests create records. CI runs headless desktop tests on all three systems and a Linux PostgreSQL and Docker job.

The suite covers bird abilities, layout round trips, legacy import, offline menus, late network replies, duplicate submissions, expiry and leaderboard ordering.

## 🐳 Docker

From the repository root, with `DATABASE_URL` set in the server environment, run

```sh
docker build -t physics-api .
docker run --rm -p 8000:8000 -e DATABASE_URL physics-api
```

Use a database reachable from Docker. The image contains only the API and its dependencies. Configure `PORT` (default 8000) and `/health` on the host. Check [Render’s free limits](https://render.com/docs/free) before deploying. A payment method can enable automatic overage billing.

## 🧠 Architecture

```text
Pygame → local physics engine
       → Library → SQLite (built-ins, drafts, personal bests)
       → HTTP worker → FastAPI → PostgreSQL (snapshots, attempts)
```

### Main layers

| Module under `game/` | Responsibility |
|---|---|
| `angrybirds/engine.py` and `models.py` | Physics, game state, abilities and scoring |
| `angrybirds/pygame_client.py` | Menus, rendering and input |
| `angrybirds/levels.py` | Bundled levels and JSON conversion |
| `angrybirds/scores.py` | SQLite library, migration and personal bests |
| `angrybirds/community.py` | Run identity and background HTTP requests |
| `api/app.py`, `schemas.py` and `001.sql` | Routes, validation and PostgreSQL schema |

## 📡 Example API Payloads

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

See /docs for pagination and schemas. Send JSON with Content-Length up to 32 KiB. Writes are limited to 60 per minute per client IP per process. On Render, the API uses the visitor IP forwarded by the edge proxy. Elsewhere it uses the ASGI client address. Players sharing a public IP share a quota. PostgreSQL stores a daily hash of the address and clears older hashes on the next successful publish. Sessions expire after two hours. Starting a run prunes expired unfinished attempts. Keep tokens out of logs.

## 💾 Runtime Data

SQLite lives in `physics_game_engine/data/library.sqlite3` under these folders

- macOS — `~/Library/Application Support`
- Windows — `%LOCALAPPDATA%`
- Linux — `$XDG_DATA_HOME` or `~/.local/share`

Set `PHYSICS_GAME_HOME` to replace the entire physics_game_engine directory. First use imports old system-temp physics_game_engine saves (or the specified override), reading `saved_levels/builder_*.json` and `data/physics_game.db` without modifying them. Warnings identify unreadable files. Imported paths stay recorded after deletion. Legacy temp files already purged by the OS cannot be recovered.

## 👩‍🍳 Design Decisions

### Why migrate to Pygame?

Pygame is a more recognizable standalone Python game framework than CMU Graphics. Migrating made the project easier to present as an independent software engineering project while keeping the original gameplay idea.

### Why local-first?

SQLite lets players keep building and playing when the shared server is asleep or unavailable. Each run starts with a fixed source and level ID. Only a community run has a server token.

### Why separate the API from the game?

The Pygame game can run on its own, while the FastAPI backend demonstrates REST API and database-backed persistence. Keeping them separate avoids overcomplicating the game loop.

### What does a session prove?

The server binds a player name and snapshot to a token. Finishes are serialized per level. A retained score can be retried with the same token. Changing its score returns 409. Once a run drops off the board its token returns 404. Names are unverified and a client can fabricate a score. The server does not replay the physics.

## 📚 What I Learned

- How to separate game logic from rendering and input
- How to organize a Python project into testable modules
- How to serialize and deserialize game state with JSON
- How to use SQLite for local persistence
- How to build a local REST API with FastAPI
- How to write pytest coverage for engine and API behavior
- How to package a backend service with Docker
- How to turn an older project into a stronger software engineering portfolio project

## 💭 Future Improvements

- Add more regression tests for edge-case physics interactions
- Add level metadata such as description, difficulty, and tags

## 📦 Packaging

The [desktop workflow](.github/workflows/release.yml) runs only on version tags. A release candidate such as `v1.0.0-rc.1` builds and tests the extracted apps without uploading them. Stable tags such as `v1.0.0` publish all three archives together through GitHub Releases only when the repository variable `DESKTOP_ASSETS_CLEARED` is `true`. Set it only after confirming distribution permissions for every bundled asset. See [Rovio’s fan content policy](https://www.rovio.com/rovio-fan-content-policy/) and the credits below.

To reproduce a build locally, install `player.txt` and `pyinstaller==6.22.3` in an isolated Python 3.14 environment and run `python packaging/build.py` from the root. The result in `dist/` targets the build computer. The smoke test `python packaging/check.py PATH_TO_EXECUTABLE` uses a temporary profile and reads the public API without creating levels or scores.

## 🎨 Asset Credits

This project was built for learning and portfolio purposes. The artwork is not original, and this project is not affiliated with Rovio or the official Angry Birds franchise.

- Angry Birds logo image from the Angry Birds Wiki
- Bird, pig, block, background, star, and UI sprites adapted from GitHub user `estevaofon`'s Angry Birds Python resources
