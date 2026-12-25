"""Independent reviews by the review agent (docs/decisions.md D8), several at once.

    python -X utf8 tools/review.py lines b001 b002 ...     pairs -> work/review/bNNN.txt, report -> work/review/bNNN.md
    python -X utf8 tools/review.py story [CHAPTER ...]     chapter files of `batches.py chapters` -> work/qa/story/reports/
    --jobs 6    --again: also those that have a report newer than their input

The reviewer sees only its prompt: brief, glossary, style reference, synopsis and the text. Exit 1 if a report is missing or
has no Assessment (run it again: finished ones are skipped).
"""
import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

AGENT = "antigravity:gemini-4-neon-high"
BRIEFS = {"lines": "docs/reviewer-brief.md", "story": "docs/story-reviewer-brief.md"}


def prompt(kind, text):
    parts = [(ROOT / BRIEFS[kind]).read_text(encoding="utf-8")]
    parts += [f"\n\n===== {name} =====\n\n" + (ROOT / name).read_text(encoding="utf-8")
              for name in ("glossary.md", "docs/style-reference.md", "docs/synopsis.md")]
    return "".join(parts) + "\n\n===== THE TEXT TO REVIEW =====\n\n" + text


def finished(report):
    return report.is_file() and "### Assessment" in report.read_text(encoding="utf-8", errors="replace")


def run(kind, source, report, again):
    if finished(report) and report.stat().st_mtime > source.stat().st_mtime and not again:
        return f"{report.name}: kept"
    report.parent.mkdir(parents=True, exist_ok=True)
    done = subprocess.run([sys.executable, "-X", "utf8", f"{SKILL}/scripts/review_agent.py", AGENT, "--out", str(report)],
                          input=prompt(kind, source.read_text(encoding="utf-8")), cwd=ROOT, capture_output=True,
                          encoding="utf-8", errors="replace")
    if not finished(report):
        return f"{report.name}: FAILED {done.stderr.strip()[-200:]}"
    return f"{report.name}: " + report.read_text(encoding="utf-8").split("### Assessment")[1].strip().splitlines()[0][:150]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=BRIEFS)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--again", action="store_true")
    a = ap.parse_args()
    if a.kind == "lines":
        work = [(ROOT / f"work/review/{n}.txt", ROOT / f"work/review/{n}.md") for n in a.names]
        for n, (source, report) in zip(a.names, work):
            if a.again or not finished(report):
                subprocess.run([sys.executable, "-X", "utf8", "tools/batches.py", "pairs", n, "--out", str(source)],
                               cwd=ROOT, check=True, capture_output=True)
    else:
        chapters = ROOT / "work/qa/story/chapters"
        sources = [chapters / f"{n}.txt" for n in a.names] or sorted(chapters.glob("*.txt"))
        work = [(s, ROOT / f"work/qa/story/reports/{s.stem}.md") for s in sources]
    with ThreadPoolExecutor(a.jobs) as pool:
        for line in pool.map(lambda w: run(a.kind, *w, a.again), work):
            print(line, flush=True)
    return 0 if all(finished(report) for _s, report in work) else 1


if __name__ == "__main__":
    sys.exit(main())
