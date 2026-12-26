"""Independent reviews by the review agent (docs/decisions.md D11), several at once, and the check that they cover the text.

    python -X utf8 tools/review.py lines b001 r001 ...     pairs work/review/NAME.txt -> report NAME.md (bNNN: a translation
                                                           batch; rNNN: written by `batches.py rest`)
    python -X utf8 tools/review.py story [CHAPTER ...]     chapter files of `batches.py chapters` -> work/qa/story/reports/,
                                                           with a copy of the text reviewed (NAME.reviewed.txt)
    python -X utf8 tools/review.py findings [NAME ...]     open Critical and Important findings (--minor: Minor ones too)
    python -X utf8 tools/review.py verdicts                a story verdict for each report of the text as it is now; the Minor
                                                           findings of passed chapters and of the line reviews go to
                                                           docs/polish.md
    python -X utf8 tools/review.py check                   exit 1 unless the English as it is now was reviewed: every chapter
                                                           in the wording the reviewer saw, every other line too, and no
                                                           Critical or Important finding is open
    --jobs 6    --again: also those that have a report of the same text

A finding is closed when its line was changed (that needs a new review) or when docs/rulings.tsv says why it stays; the
reviewer gets that file too. The reviewer sees only its prompt: brief, glossary, style reference, synopsis, rulings and the
text. `lines` and `story` exit 1 if a report is missing or has no Assessment (run again: finished ones are skipped).
"""
import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches  # noqa: E402

AGENT = "codex"
BRIEFS = {"lines": "docs/reviewer-brief.md", "story": "docs/story-reviewer-brief.md"}
RULINGS = ROOT / "docs/rulings.tsv"
LINES, STORY = ROOT / "work/review", ROOT / "work/qa/story"
SYNOPSIS = ROOT / "docs/synopsis.md"
POLISH = ROOT / "docs/polish.md"
finished = batches.finished


def prompt(kind, text):
    parts = [(ROOT / BRIEFS[kind]).read_text(encoding="utf-8")]
    parts += [f"\n\n===== {name} =====\n\n" + (ROOT / name).read_text(encoding="utf-8")
              for name in ("glossary.md", "docs/style-reference.md", "docs/synopsis.md", "docs/rulings.tsv")]
    return "".join(parts) + "\n\n===== THE TEXT TO REVIEW =====\n\n" + text


def seen_text(report):
    """Where the text a report judged is kept."""
    return report.with_suffix(".reviewed.txt")


def run(kind, source, report, again):
    """(a complete review of this text exists, message). A review that fails leaves no report behind, neither the last
    run's nor half of its own: `check` would take it for a review of the text of now."""
    from skill import SKILL     # only here: the check and its tests run without the skill
    text, copy = source.read_text(encoding="utf-8"), seen_text(report)
    if finished(report) and copy.is_file() and copy.read_text(encoding="utf-8") == text and not again:
        return True, f"{report.name}: kept"
    report.parent.mkdir(parents=True, exist_ok=True)
    copy.unlink(missing_ok=True)
    report.unlink(missing_ok=True)
    done = subprocess.run([sys.executable, "-X", "utf8", f"{SKILL}/scripts/review_agent.py", AGENT, "--out", str(report)],
                          input=prompt(kind, text), cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode or not finished(report):
        report.unlink(missing_ok=True)
        return False, f"{report.name}: FAILED (exit {done.returncode}) {done.stderr.strip()[-200:]}"
    copy.write_text(text, encoding="utf-8", newline="\n")
    return True, f"{report.name}: " + assessment(report).splitlines()[0][:150]


def assessment(report):
    return report.read_text(encoding="utf-8").split("### Assessment")[1].strip()


# --- findings ---------------------------------------------------------------------------------------------------

def findings(report):
    """[(level, id, the whole line)] of a report."""
    out, level = [], None
    for line in report.read_text(encoding="utf-8").split("### Assessment")[0].splitlines():
        if line.startswith("#"):
            level = line.strip("# ").split()[0]
        elif line.startswith("- ") and level in ("Critical", "Important", "Minor"):
            ident = re.match(r"- `?([\w/]+:[\w:]+)`?", line)
            out.append((level, ident[1] if ident else "?", line[2:].strip()))
    return out


def rulings():
    """{id: why a finding about it is not followed}."""
    rows = [line.split("\t") for line in RULINGS.read_text(encoding="utf-8").splitlines()[1:] if line.strip()]
    return {ident: why for ident, why in rows}


def open_findings(report, digests, entries, ruled, levels=("Critical", "Important")):
    """Findings about lines that still read as the reviewer saw them (digests: {id: digest}; None: all do)."""
    return [(level, i, line) for level, i, line in findings(report) if level in levels and i not in ruled
            and (digests is None or i not in entries or batches.digest(entries[i]["en"]) == digests.get(i))]


def line_reports():
    """[(report, {id: digest of the English it saw})]"""
    out = []
    for path in sorted(LINES.glob("*.txt.hashes")):
        report = path.with_name(path.name.replace(".txt.hashes", ".md"))
        if finished(report):
            out.append((report, dict(batches.read_tsv(path))))
    return out


def story_reports():
    """[(chapter file name, report or None, reviewed: the text it judged is the text of now)]"""
    out = []
    for name, text in batches.chapter_texts(SYNOPSIS).items():
        report = STORY / "reports" / name.replace(".txt", ".md")
        copy = seen_text(report)
        out.append((name, report if finished(report) else None, copy.is_file() and copy.read_text(encoding="utf-8") == text))
    return out


def show_findings(names, minor):
    entries, ruled = batches.index(), rulings()
    levels = ("Critical", "Important", "Minor") if minor else ("Critical", "Important")
    for report, digests in line_reports() + [(r, None) for _, r, now in story_reports() if r and now]:
        rows = open_findings(report, digests, entries, ruled, levels)
        if rows and (not names or any(report.name.startswith(n) for n in names)):
            print(f"## {report.stem}")
            for level, ident, line in rows:
                print(f"[{level}] {line}\n    JP {entries[ident]['jp']!r}\n    EN {batches.shown(entries[ident])}"
                      if ident in entries else f"[{level}] {line}")
    return 0


def verdicts():
    entries, ruled = batches.index(), rulings()
    out = STORY / "verdicts"
    out.mkdir(parents=True, exist_ok=True)
    # qa_gate keeps when it first saw each wording: a new review in the same words would look older than the chapter
    (out / ".mtimes").unlink(missing_ok=True)
    polish =POLISH.read_text(encoding="utf-8") if POLISH.exists() else ""
    for name, report, now in story_reports():
        stem = name.removesuffix(".txt")
        if not (report and now):
            print(f"{stem}: no review of the text as it is now")
            (out / f"{stem}.tsv").unlink(missing_ok=True)
            continue
        bad = open_findings(report, None, entries, ruled)
        note = "; ".join(i for _, i, _ in bad) or assessment(report).split("\n\n")[0]
        verdict = "issue" if bad else "ok"
        (out / f"{stem}.tsv").write_text(f"{stem}\t{verdict}\t{AGENT}: {' '.join(note.split())}\n", encoding="utf-8")
        print(f"{stem}: {verdict}")
        if not bad:
            polish += "".join(f"- [ ] {line}\n" for _, _, line in open_findings(report, None, entries, ruled, ("Minor",))
                              if line not in polish)
    # the line reviews' notes too, unless a note about the same line is there already
    for report, digests in line_reports():
        for _, ident, line in open_findings(report, digests, entries, ruled, ("Minor",)):
            if f"] {ident} " not in polish:
                polish += f"- [ ] {line}\n"
    POLISH.write_text(polish, encoding="utf-8", newline="\n")
    return 0


def check():
    entries, ruled = batches.index(), rulings()
    bad = [f"{i}: no line review has seen this English" for i in batches.unreviewed(entries)]
    chapters = story_reports()
    bad += [f"{name}: not reviewed as it reads now" for name, report, now in chapters if not (report and now)]
    for report, digests in line_reports() + [(r, None) for _, r, now in chapters if r and now]:
        bad += [f"{report.stem}: open {level}: {line}" for level, _, line in open_findings(report, digests, entries, ruled)]
    english = sum(bool(e.get("en", "").strip()) for e in entries.values())
    print(f"{english} English entries, {len(chapters)} chapters: {len(bad)} without a review or with an open finding")
    print("\n".join(bad[:60]))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=(*BRIEFS, "findings", "verdicts", "check"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--again", action="store_true")
    ap.add_argument("--minor", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.kind == "findings":
        return show_findings(a.names, a.minor)
    if a.kind in ("verdicts", "check"):
        return verdicts() if a.kind == "verdicts" else check()
    if a.kind == "lines":
        work = [(LINES / f"{n}.txt", LINES / f"{n}.md") for n in a.names]
        for n, (source, report) in zip(a.names, work):
            if n.startswith("b") and (a.again or not finished(report)):
                report.unlink(missing_ok=True)      # it judged the pairs file that is replaced now
                subprocess.run([sys.executable, "-X", "utf8", "tools/batches.py", "pairs", n, "--out", str(source)],
                               cwd=ROOT, check=True, capture_output=True)
    else:
        chapters = STORY / "chapters"
        sources = [chapters / f"{n}.txt" for n in a.names] or sorted(chapters.glob("*.txt"))
        work = [(s, STORY / f"reports/{s.stem}.md") for s in sources]
    passed = True
    with ThreadPoolExecutor(a.jobs) as pool:
        for ok, line in pool.map(lambda w: run(a.kind, *w, a.again), work):
            print(line, flush=True)
            passed = passed and ok
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
