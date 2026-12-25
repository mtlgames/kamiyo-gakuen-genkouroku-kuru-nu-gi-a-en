"""regen.py: phase 2 check: reach every scene in scenes.tsv from a cold boot, each with a state and proof shot.

    python -X utf8 tools/debug/regen.py [--rom ISO] [--jobs N] [--out work/states] [scene_states.py options]

Exit code: 0 only when every scene is reached (skill's scene_states.py)."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

ORIGINAL = "rom/Kamiyo Gakuen Genkouroku - Kuru Nu Gi A (Japan).iso"
MAX_JOBS = 4  # owner's limit: each PCSX2 takes about 1.1 GB, and 10 at once exhausted the PC's memory. Do not raise


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rom", default=ORIGINAL)
    ap.add_argument("--jobs", type=int, default=MAX_JOBS, help=f"at most {MAX_JOBS}")
    ap.add_argument("--out", default="work/states")
    a, rest = ap.parse_known_args()
    return subprocess.call([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/scene_states.py"), "regen",
                            "tools/debug/scenes.tsv", "--rom", a.rom, "--warp", "tools/debug/warp.lua",
                            "--out", a.out, "--jobs", str(min(a.jobs, MAX_JOBS)), *rest], cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main())
