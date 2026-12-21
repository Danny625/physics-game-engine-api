from __future__ import annotations

from angrybirds.levels import (
    level_from_dict,
    level_to_dict,
    load_level,
    load_level_file,
    save_level,
)
from angrybirds.models import LevelSpec


def test_level_dict_round_trip_preserves_fields() -> None:
    level = LevelSpec(
        level_id="roundtrip",
        name="Round Trip",
        birds=["red", "blue"],
        pigs=[{"x": 800, "y": 400, "angle": 0}],
        objects=[{"kind": "box", "material": "wood", "x": 760, "y": 520, "angle": 0}],
        stars=(100, 200, 300),
    )

    restored = level_from_dict(level_to_dict(level))

    assert restored.level_id == level.level_id
    assert restored.name == level.name
    assert restored.birds == level.birds
    assert restored.pigs == level.pigs
    assert restored.objects == level.objects
    assert restored.stars == level.stars


def test_save_and_load_level_file(tmp_path) -> None:
    level = LevelSpec(
        level_id="saved",
        name="Saved Level",
        birds=["yellow", "eagle"],
        pigs=[{"x": 900, "y": 420, "angle": 0}],
        objects=[
            {"kind": "column", "material": "stone", "x": 940, "y": 600, "angle": 0}
        ],
        stars=(250, 500, 750),
    )
    output_path = tmp_path / "saved_level.json"

    save_level(level, output_path)
    loaded = load_level_file(output_path)

    assert loaded == level


def test_stable_ids_after_delete(tmp_path):
    from angrybirds.scores import Library

    library = Library(tmp_path / "test.db", None)
    a = library.save(load_level("level1"))
    b = library.save(load_level("level2"))
    assert list(library.levels()) == [a, b]
    library.delete(a)
    assert list(library.levels()) == [b]


def test_builtin_level_loads_expected_structure() -> None:
    level = load_level("level1")

    assert level.level_id == "level1"
    assert level.name == "Level 1"
    assert level.birds
    assert level.pigs
    assert level.objects
