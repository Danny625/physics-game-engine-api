"""Exercise the native app outside the checkout, with isolated saves."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

executable = Path(sys.argv[1]).resolve(strict=True)
with tempfile.TemporaryDirectory(prefix="Physics Game ") as home:
    env = dict(
        os.environ,
        SDL_VIDEODRIVER="dummy",
        SDL_AUDIODRIVER="dummy",
        PHYSICS_GAME_HOME=home,
        GAME_API_URL="",
    )
    subprocess.run(
        [executable, "--test-offline"], cwd=home, env=env, check=True, timeout=60
    )
    del env["GAME_API_URL"]
    subprocess.run(
        [executable, "--test-online"], cwd=home, env=env, check=True, timeout=210
    )
