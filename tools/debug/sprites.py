"""Which pieces of which texture each scene draws, from the scene states: python -X utf8 tools/debug/sprites.py [SCENE...]

Runs every state of work/states/ (tools/debug/regen.py makes them) for a moment with warp.lua's SPRITELOG, then prints
"slot<TAB>x y w h in the texture<TAB>x y w h on screen<TAB>scenes", and writes it to work/qa/sprites.tsv.
"""
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

ORIGINAL = "rom/Kamiyo Gakuen Genkouroku - Kuru Nu Gi A (Japan).iso"
JOBS = 4  # the owner's limit
FRAMES = 150


def run(scene):
    out = ROOT / "work/qa/spr" / scene
    subprocess.run([sys.executable, "-X", "utf8", f"{SKILL}/scripts/emu.py", ORIGINAL, "--out", str(out), "--script",
                    "tools/debug/warp.lua", "--var", "SPRITELOG=1", "--state-in", f"work/states/{scene}.p2s",
                    "--frames", str(FRAMES)], cwd=ROOT, capture_output=True)
    log = out / "sprites.tsv"
    return scene, log.read_bytes().decode("cp932", "replace").splitlines() if log.exists() else []


def main():
    scenes = sys.argv[1:] or sorted(p.stem for p in (ROOT / "work/states").glob("*.p2s"))
    seen = defaultdict(set)
    with ThreadPoolExecutor(JOBS) as pool:
        for scene, lines in pool.map(run, scenes):
            if not lines:
                print(f"{scene}: nothing logged", file=sys.stderr)
            for line in lines:
                _frame, slot, *box = line.split("\t")
                sx, sy, sw, sh, dx, dy, dw, dh = box
                seen[slot, f"{sx} {sy} {sw} {sh}"].add((f"{dx} {dy} {dw} {dh}", scene))
    rows = []
    for (slot, src), hits in sorted(seen.items()):
        where = sorted({d for d, _s in hits})
        rows.append(f"{slot}\t{src}\t{' | '.join(where[:3])}\t{','.join(sorted({s for _d, s in hits})[:6])}")
    (ROOT / "work/qa/sprites.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
