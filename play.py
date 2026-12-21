"""Launch the desktop game without changing the caller's directory."""
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    game = Path(__file__).resolve().parent / "game"
    sys.exit(subprocess.call([sys.executable, str(game / "pygame_main.py")], cwd=game))
