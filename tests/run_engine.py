"""Run unittest cases and legacy script assertions without modifying the engine."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "backend/engine/timeline"
TEST = ROOT / "tests/engine"

def main():
    env = dict(os.environ, PYTHONUTF8="1", PYTHONPATH=str(ENGINE),
               NOTO_MUSIC_FONT=str(ROOT / "tests/fonts/NotoMusic-Regular.ttf"))
    failures = []
    for path in sorted(TEST.glob("test_*.py")):
        args = ["-m", "unittest", path.stem] if "unittest.TestCase" in path.read_text("utf8") else [path.name]
        print(path.name, flush=True)
        if subprocess.call([sys.executable, "-B", *args], cwd=TEST, env=env):
            failures.append(path.name)
    print("Failed:", failures)
    return bool(failures)

if __name__ == "__main__":
    sys.exit(main())
