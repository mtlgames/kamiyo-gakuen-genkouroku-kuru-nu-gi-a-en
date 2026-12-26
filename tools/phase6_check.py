"""Phase 6 is done: python -X utf8 tools/phase6_check.py exits 0 only when

- every Japanese entry has English that passes the text checks (batches.py lint);
- all of that English was reviewed in the wording it has now, with no Critical or Important finding open (review.py check);
- every chapter has a current story-pass verdict, ok or fixed (work/qa/story/, not in git: remake it with
  batches.py chapters, qa_gate.py init, review.py story, review.py verdicts);
- docs/graphics.tsv and the redraw code agree, and the redraws use only listed open fonts (tests/test_graphics.py)."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

STORY = "work/qa/story"
PARTS = (["tools/batches.py", "lint"],
         ["tools/review.py", "check"],
         [f"{SKILL}/scripts/qa_gate.py", "check", f"{STORY}/manifest.tsv", f"{STORY}/verdicts"],
         ["-m", "pytest", "-q", "tests/test_graphics.py"])


def run(args):
    # stdin=DEVNULL: a harness may start this without a valid stdin handle, which breaks Popen here and in the children.
    done = subprocess.run([sys.executable, "-X", "utf8", *args], cwd=ROOT, stdin=subprocess.DEVNULL,
                          capture_output=True, encoding="utf-8", errors="replace")
    return args, done.returncode, (done.stdout + done.stderr).strip()


def main():
    with ThreadPoolExecutor() as pool:
        results = list(pool.map(run, PARTS))
    for args, code, text in results:
        print(f"{'ok  ' if code == 0 else 'FAIL'} {' '.join(args[-2:])}\n{text}\n")
    return 0 if all(code == 0 for _, code, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
