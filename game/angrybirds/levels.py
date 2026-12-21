from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

from angrybirds.constants import LEVEL_DIR
from angrybirds.models import LevelSpec


def level_to_dict(level: LevelSpec) -> dict[str, Any]:
    return {
        "id": level.level_id,
        "name": level.name,
        "birds": list(level.birds),
        "pigs": deepcopy(level.pigs),
        "objects": deepcopy(level.objects),
        "stars": {
            "one": level.stars[0],
            "two": level.stars[1],
            "three": level.stars[2],
        },
    }


def level_from_dict(data: dict[str, Any]) -> LevelSpec:
    stars = data.get("stars", {})
    return LevelSpec(
        level_id=data["id"],
        name=data["name"],
        birds=list(data["birds"]),
        pigs=deepcopy(data["pigs"]),
        objects=deepcopy(data["objects"]),
        stars=(
            int(stars.get("one", 0)),
            int(stars.get("two", 0)),
            int(stars.get("three", 0)),
        ),
    )


def load_level_file(path: str | Path) -> LevelSpec:
    level_path = Path(path)
    data = json.loads(level_path.read_text())
    return level_from_dict(data)


def save_level(level: LevelSpec, path: str | Path) -> Path:
    level_path = Path(path)
    level_path.parent.mkdir(parents=True, exist_ok=True)
    level_path.write_text(json.dumps(level_to_dict(level), indent=2))
    return level_path


def load_level(level_id: str) -> LevelSpec:
    level_path = LEVEL_DIR / f"{level_id}.json"
    return load_level_file(level_path)


def load_all_levels() -> dict[str, LevelSpec]:
    levels: dict[str, LevelSpec] = {}
    for level_path in sorted(LEVEL_DIR.glob("level*.json")):
        level = load_level(level_path.stem)
        levels[level.level_id] = level
    return levels
