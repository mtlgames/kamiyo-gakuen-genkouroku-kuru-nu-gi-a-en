"""Phase 7 is done: python -X utf8 tools/phase7_check.py exits 0 only when

- phase 6 still holds (tools/phase6_check.py: text lint with control codes, every line reviewed as it reads now,
  story verdicts, redraws);
- every string fits its measured box (tools/textboxes.py);
- every note in docs/polish.md is ticked;
- the image builds from the dump, and it differs from the dump only where the translation writes and holds all of the
  text and redraws (tools/build.py, then tools/romcheck.py)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTS = ("tools/phase6_check.py", "tools/textboxes.py", "tools/build.py", "tools/romcheck.py")


def main():
    # stdin=DEVNULL: a harness may start this without a valid stdin handle, which breaks Popen here and in the children.
    failed = [part for part in PARTS
              if subprocess.run([sys.executable, "-X", "utf8", part], cwd=ROOT, stdin=subprocess.DEVNULL).returncode]
    notes = [line for line in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines()
             if line.lstrip().startswith("- [ ]")]
    if notes:
        failed.append(f"docs/polish.md: {len(notes)} notes not ticked")
    print(f"phase 7: {'FAIL ' + ', '.join(failed) if failed else 'ok'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
