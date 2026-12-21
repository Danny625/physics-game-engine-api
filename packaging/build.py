"""Build a desktop app from the repository root using only player dependencies."""

from importlib.metadata import distribution
from pathlib import Path
import shutil
import sys
import sysconfig

import pygame
from PyInstaller.__main__ import run

sys.path.insert(0, "game")
from angrybirds.constants import SPRITE_PATHS

# Copy only the files the game needs, never saves, credentials or API code.
assets = Path("build/resources")
if assets.exists():
    shutil.rmtree(assets)
for folder in ("levels", "images", "licenses"):
    (assets / folder).mkdir(parents=True)
for level in Path("game/levels").glob("level*.json"):
    shutil.copy(level, assets / "levels")
for filename in SPRITE_PATHS.values():
    shutil.copy(Path("game/images") / filename, assets / "images")

licenses = assets / "licenses"
shutil.copy("LICENSE", licenses)
shutil.copy(Path(pygame.__file__).parent / "docs/generated/LGPL.txt", licenses)
certifi = distribution("certifi")
notice = next(f for f in certifi.files if f.name == "LICENSE")
shutil.copy(notice.locate(), licenses / "certifi.txt")
for folder in (Path(sysconfig.get_path("stdlib")), Path(sys.base_prefix)):
    if (folder / "LICENSE.txt").exists():
        shutil.copy(folder / "LICENSE.txt", licenses / "Python.txt")
        break

run(
    [
        "--noconfirm",
        "--windowed",
        "--onedir",
        "--noupx",
        "--name",
        "PhysicsGame",
        "--paths",
        "game",
        "--specpath",
        "build",
        "--log-level",
        "WARN",
        "--add-data",
        f"{assets.resolve()}:.",
        str(Path("packaging/desktop.py").resolve()),
    ]
)
