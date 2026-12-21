"""Offline library. A layout and its personal best change in one transaction."""

import json
import random
import sqlite3
import warnings
from pathlib import Path
from uuid import uuid4
from contextlib import closing

from angrybirds.constants import DEFAULT_DATABASE_PATH, LEGACY_ROOT
from angrybirds.levels import (
    level_from_dict,
    level_to_dict,
    load_all_levels,
    load_level_file,
)


def layout(level):
    data = level_to_dict(level)
    del data["id"], data["name"]
    return data


class Library:
    def __init__(self, path=DEFAULT_DATABASE_PATH, legacy=LEGACY_ROOT):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS levels(id TEXT PRIMARY KEY,name TEXT,layout TEXT,personal INTEGER);
        CREATE TABLE IF NOT EXISTS best(id TEXT PRIMARY KEY REFERENCES levels ON DELETE CASCADE,score INTEGER);
        CREATE TABLE IF NOT EXISTS profile(singleton INTEGER PRIMARY KEY CHECK(singleton=1), name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS imported(source TEXT PRIMARY KEY);
        """)
        with self.db:
            for level in load_all_levels().values():
                self.db.execute(
                    "INSERT OR IGNORE INTO levels VALUES (?,?,?,0)",
                    (level.level_id, level.name, json.dumps(layout(level))),
                )
            if legacy:
                self.import_old(legacy)

    def player_name(self):
        row = self.db.execute("SELECT name FROM profile").fetchone()
        if row:
            return row[0]
        color = random.choice(("Blue", "Red", "Gold", "Silver", "Green", "Amber", "Ruby", "Jade"))
        bird = random.choice(("Falcon", "Owl", "Swift", "Hawk", "Finch", "Robin", "Raven", "Eagle"))
        name = f"{color}{bird}{random.randint(10, 99)}"
        self.set_player_name(name)
        return name

    def set_player_name(self, name):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO profile VALUES (1, ?)", (name,))

    def import_old(self, root):
        # Read only. Originals remain the backup, even for an overridden home.
        def pending(path):
            return not self.db.execute(
                "SELECT 1 FROM imported WHERE source=?", (str(path),)
            ).fetchone()

        def done(path):
            self.db.execute("INSERT OR IGNORE INTO imported VALUES (?)", (str(path),))

        for path in sorted((root / "saved_levels").glob("builder_*.json")):
            if pending(path):
                try:
                    level = load_level_file(path)
                    if not isinstance(level.name, str) or any(
                        b not in ("red", "yellow", "blue", "eagle") for b in level.birds
                    ):
                        raise ValueError
                    for item in level.pigs + level.objects:
                        if not all(
                            isinstance(v, (int, float)) and abs(v) < 100000
                            for v in (item["x"], item["y"], item.get("angle", 0))
                        ):
                            raise ValueError
                    for item in level.objects:
                        if item["kind"] not in ("column", "box", "wheel") or item[
                            "material"
                        ] not in ("stone", "wood"):
                            raise ValueError
                    self.db.execute(
                        "INSERT OR IGNORE INTO levels VALUES (?,?,?,1)",
                        (path.stem, level.name, json.dumps(layout(level))),
                    )
                    done(path)
                except (
                    OSError,
                    ValueError,
                    KeyError,
                    TypeError,
                    AttributeError,
                    OverflowError,
                ):
                    warnings.warn(f"Cannot import {path}")
        old = root / "data" / "physics_game.db"
        if old.exists() and pending(old):
            try:
                with closing(
                    sqlite3.connect(old.as_uri() + "?mode=ro", uri=True)
                ) as source:
                    rows = source.execute(
                        "SELECT level_id, score FROM local_high_scores"
                    ).fetchall()
                for key, score in rows:
                    if self.db.execute(
                        "SELECT 1 FROM levels WHERE id=?", (key,)
                    ).fetchone():
                        self._update(key, int(score))
                done(old)
            except (sqlite3.Error, ValueError, TypeError):
                warnings.warn(f"Cannot import {old}")

    def levels(self, personal=True):
        rows = self.db.execute(
            "SELECT id,name,layout FROM levels WHERE personal=? ORDER BY rowid",
            (personal,),
        )
        return {
            key: level_from_dict(dict(json.loads(data), id=key, name=name))
            for key, name, data in rows
        }

    def save(self, level, key=None):
        key = key or uuid4().hex
        data = layout(level)
        with self.db:
            old = self.db.execute(
                "SELECT layout FROM levels WHERE id=?", (key,)
            ).fetchone()
            if old and json.loads(old[0]) != data:
                self.db.execute("DELETE FROM best WHERE id=?", (key,))
            self.db.execute(
                """INSERT INTO levels VALUES (?,?,?,1)
                ON CONFLICT(id) DO UPDATE SET name=excluded.name,layout=excluded.layout WHERE personal=1""",
                (key, level.name, json.dumps(data)),
            )
        return key

    def delete(self, key):
        with self.db:
            self.db.execute("DELETE FROM levels WHERE personal=1 AND id=?", (key,))

    def best(self, key):
        return (
            self.db.execute("SELECT score FROM best WHERE id=?", (key,)).fetchone()
            or (0,)
        )[0]

    def _update(self, key, score):
        return (
            self.db.execute(
                """INSERT INTO best VALUES (?,?) ON CONFLICT(id)
            DO UPDATE SET score=excluded.score WHERE excluded.score>best.score""",
                (key, score),
            ).rowcount
            == 1
        )

    def record(self, key, score):
        with self.db:
            return self._update(key, score)
