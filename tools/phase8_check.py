"""Phase 8 is done: python -X utf8 tools/phase8_check.py exits 0 only when

- phase 7 still holds (tools/phase7_check.py: reviews, notes, tests, the image built from the dump);
- the image boots: emu.py --smoke;
- the tour of this image is complete and nothing in it failed (tools/tour.py text, screens, pictures: finished runs of
  the same image are skipped, others run now; every box prints what script/ says);
- every redrawn row of docs/graphics.tsv has a zoomed shot that differs from the original's (tour.py graphics);
- no window drops a letter at its edge (tour.py fit);
- every string was on a screen or docs/text_unshown.tsv says why none can show it (textcover.py);
- the boxes meant to be centred are (docs/centred.tsv, inkbox.py);
- every contact sheet of this image has a reviewer's verdict (qa_gate.py check)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

SCRIPTS = f"{SKILL}/scripts"
IMAGE = "build/kuru_nu_gi_a_en.iso"
STEPS = (
    ("tools/phase7_check.py",),
    (f"{SCRIPTS}/emu.py", IMAGE, "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--smoke"),
    ("tools/tour.py", "states"),
    ("tools/tour.py", "screens"),
    ("tools/tour.py", "pictures"),
    ("tools/tour.py", "screens", "--jp"),
    ("tools/tour.py", "pictures", "--jp"),
    ("tools/tour.py", "graphics"),
    ("tools/tour.py", "text"),
    ("tools/tour.py", "fit"),
    ("tools/tour.py", "cover"),
    (f"{SCRIPTS}/textcover.py", "work/qa/cover", "build/strings.tsv", "--waive", "docs/text_unshown.tsv"),
    (f"{SCRIPTS}/qa_gate.py", "check", "work/qa/manifest.tsv", "work/qa/verdicts"),
)


def centred():
    """docs/centred.tsv: shot under work/qa/run <TAB> x,y,w,h of the box <TAB> tolerance <TAB> what it is."""
    bad = []
    for line in (ROOT / "docs/centred.tsv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            shot, rect, tolerance, what = line.split("\t")[:4]
            if run(f"{SCRIPTS}/inkbox.py", f"work/qa/run/{shot}", rect, "--tol", tolerance, "--ink", "255,255,255",
                   "--diff", "90"):
                bad.append(f"not centred: {what} ({shot})")
    return bad


def run(*command):
    # stdin=DEVNULL: a harness may start this without a valid stdin handle, which breaks Popen here and in the children.
    return subprocess.run([sys.executable, "-X", "utf8", *command], cwd=ROOT, stdin=subprocess.DEVNULL).returncode


def main():
    failed = [" ".join(Path(s[0]).name if i == 0 else s[i] for i in range(min(2, len(s)))) for s in STEPS if run(*s)]
    failed += centred()
    print(f"phase 8: {'FAIL ' + ', '.join(failed) if failed else 'ok'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
