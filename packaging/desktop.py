"""PyInstaller entry point. Development still uses play.py."""

import sys

from angrybirds.pygame_client import PygameClient


def smoke_test(game):
    """Run twice in the same temporary home to check a real restart."""
    import pygame
    from angrybirds.constants import SPRITE_PATHS
    from angrybirds.community import request

    assert set(SPRITE_PATHS) <= game.assets.keys()
    assert len(game.engine.levels) == 5
    game._draw()
    game._start_level("level1")
    game._draw()
    if sys.argv[1] == "--test-offline":
        assert not game.library.levels()
        game.library.set_player_name("SmokeTest")
        key = game.library.save(game.engine.levels["level1"])
        game.library.record(key, 300)
    else:
        (key,) = game.library.levels()
        assert game.library.best(key) == 300
        assert game.player == "SmokeTest"
        assert request("/health") == {"status": "ok"}
        assert isinstance(request("/levels?limit=1"), list)
    game.library.db.close()
    pygame.quit()


if __name__ == "__main__":
    game = PygameClient()
    if sys.argv[1:] in (["--test-offline"], ["--test-online"]):
        smoke_test(game)
    else:
        game.run()
