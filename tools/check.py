"""check.py: the repo's one-command check (tests, then text lint once it exists). The pre-commit hook runs it.

    python -X utf8 tools/check.py            # fast tests (ROM tests skip when rom/ is absent)
    python -X utf8 tools/check.py --slow     # also tests marked slow (full ISO rebuilds, emulator runs)

Exit code: the first gate that fails, else 0."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.call([sys.executable, "-X", "utf8", *args], cwd=ROOT)


def main():
    rc = run("-m", "pytest", "-q", "tests", *([] if "--slow" in sys.argv else ["-m", "not slow"]))
    if rc:
        return rc
    if (ROOT / "tools/batches.py").exists():
        return run("tools/batches.py", "check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
