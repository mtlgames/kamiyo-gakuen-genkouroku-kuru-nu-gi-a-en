"""explore.py PLAN.json [NAME...]: many short looks at the marker build at once, one contact sheet per name.

PLAN is {"name": {"state": "battle" (work/marker/battle.p2s) or "scene": "shop" (cold boot), "extra": "circle*200 -60"
(press 6 frames then wait 200; -60 only waits), "hunt": steps once a random fight starts, "vars": ["RICH=1"],
"frames": 1200, "shots": [first, every], "proof": {"300": "option_menu", "final": "check"}}}. Sheets and logs
(textlog.tsv too) go to work/qa/x/, proof frames to work/qa/shots/boxes/NAME.png (docs/boxes.tsv names them).
"""
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

JOBS = 4  # owner's limit: each PCSX2 takes about 1.1 GB, and 10 at once exhausted the PC's memory. Do not raise
PROOFS = ROOT / "work/qa/shots/boxes"


def steps(s):
    out = []
    for t in s.split():
        if t.startswith("-"):
            out.append(f"{t[1:]} -")
            continue
        button, _, wait = t.partition("*")
        out += [f"6 {button}", f"{wait or 60} -"]
    return ";".join(out)


def run(name, r):
    out = ROOT / "work/qa/x" / name
    cmd = [sys.executable, "-X", "utf8", f"{SKILL}/scripts/emu.py", str(ROOT / r.get("rom", "build/marker.iso")),
           "--out", str(out), "--script", str(ROOT / "tools/debug/warp.lua"), "--var", "TEXTLOG=1",
           "--frames", str(r["frames"])]
    if r.get("scene"):
        cmd += ["--var", f"SCENE='{r['scene']}'"]
    else:
        cmd += ["--state-in", str(ROOT / f"work/marker/{r['state']}.p2s")]
    for k in ("extra", "hunt"):
        if r.get(k):
            cmd += ["--var", f"{k.upper()}='{steps(r[k])}'"]
    for v in r.get("vars", []):
        cmd += ["--var", v]
    frames = {int(f) for f in r.get("proof", {}) if f != "final"}
    if r.get("shots"):
        first, every = r["shots"]
        frames |= set(range(first, r["frames"], every))
    if frames:
        cmd += ["--shots", ",".join(map(str, sorted(frames)))]
    for old in (*out.glob("f0*.png"), out / "final.png"):
        old.unlink(missing_ok=True)
    env = {**os.environ, "EMU_SLOTS": "16"}
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    shots = [s.name for s in sorted(out.glob("f0*.png"))]
    missing = "" if (out / "final.png").is_file() else " the run stopped early (game or emulator crash)"
    for frame, proof in r.get("proof", {}).items():
        source = out / ("final.png" if frame == "final" else f"f{int(frame):06d}.png")
        PROOFS.mkdir(parents=True, exist_ok=True)
        if source.is_file():
            shutil.copy(source, PROOFS / f"{proof}.png")
        else:
            missing += f" no frame for {proof}.png"
    if shots:
        subprocess.run([sys.executable, "-X", "utf8", f"{SKILL}/scripts/sheet.py", *shots, "--cols", "5", "--div", "2",
                        "--out", f"../{name}.png"], cwd=out, capture_output=True)
    return (name, p.returncode or int(bool(missing)), len(shots),
            missing + (p.stdout + p.stderr)[-300:] if p.returncode or missing else "")


if __name__ == "__main__":
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    names = sys.argv[2:] or list(plan)
    with ThreadPoolExecutor(JOBS) as ex:
        results = list(ex.map(lambda n: run(n, plan[n]), names))
    for r in results:
        print(*r)
    sys.exit(any(r[1] for r in results))
