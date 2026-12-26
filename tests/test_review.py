"""The review gate: a review counts only for the wording the reviewer saw."""
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches  # noqa: E402
import review  # noqa: E402

REPORT = """### Issues
#### Critical
none
#### Important
- exe:32ba20 - JP - wrong - suggested EN: "Right."
- SCRIPT/54:000:desc - JP - wrong - suggested EN: "Right."
#### Minor
- 103:006ca4 - JP - stiff - suggested EN: "Fine."
### Assessment
Needs fixes - two lines.
"""


def test_findings_are_open_until_the_line_changes_or_is_ruled(tmp_path):
    report = tmp_path / "r001.md"
    report.write_text(REPORT, encoding="utf-8")
    assert [(level, i) for level, i, _ in review.findings(report)] == [
        ("Important", "exe:32ba20"), ("Important", "SCRIPT/54:000:desc"), ("Minor", "103:006ca4")]
    entries = {"exe:32ba20": {"en": "Wrong."}, "SCRIPT/54:000:desc": {"en": "Wrong."}}
    seen = {i: batches.digest(e["en"]) for i, e in entries.items()}

    def still_open(ruled=()):
        return [i for _, i, _ in review.open_findings(report, seen, entries, ruled)]
    assert still_open() == ["exe:32ba20", "SCRIPT/54:000:desc"]
    assert still_open(["exe:32ba20"]) == ["SCRIPT/54:000:desc"]
    entries["SCRIPT/54:000:desc"]["en"] = "Right."
    assert still_open() == ["exe:32ba20"]


def test_an_edit_needs_a_new_line_review_outside_the_chapters(monkeypatch):
    staged, table = {"id": "103:000001", "en": "New."}, {"id": "exe:1", "en": "New."}
    monkeypatch.setattr(batches, "story", lambda _synopsis: [("1", [staged])])
    entries = {"103:000001": staged, "exe:1": table}
    monkeypatch.setattr(batches, "reviewed_lines", lambda: {i: {batches.digest("Old.")} for i in entries})
    assert batches.unreviewed(entries) == ["exe:1"]      # the chapter's text is compared as a whole
    monkeypatch.setattr(batches, "reviewed_lines", lambda: {"exe:1": {batches.digest("New.")}})
    assert batches.unreviewed(entries) == ["103:000001"]


def test_a_chapter_counts_only_in_the_wording_reviewed(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "STORY", tmp_path)
    monkeypatch.setattr(batches, "chapter_texts", lambda _synopsis: {"01.txt": "now"})
    report = tmp_path / "reports/01.md"
    report.parent.mkdir()
    report.write_text(REPORT, encoding="utf-8")
    copy = review.seen_text(report)
    copy.write_text("before", encoding="utf-8")
    assert not review.story_reports()[0][2]
    copy.write_text("now", encoding="utf-8")
    assert review.story_reports()[0][2]


@pytest.mark.parametrize("code, written, passes", [
    (1, None, False),                                           # the agent is not there
    (1, REPORT, False),                                         # it broke off after writing
    (0, None, False),
    (0, "### Issues\n### Assessment\n", False),                 # no judgement in it
    (0, REPORT, True)])
def test_a_failed_review_certifies_nothing(tmp_path, monkeypatch, code, written, passes):
    """A report of the old text lies there, the text changed, and the reviewer runs with this exit code and output."""
    monkeypatch.setitem(sys.modules, "skill", types.SimpleNamespace(SKILL="skill"))
    monkeypatch.setattr(review, "STORY", tmp_path)
    monkeypatch.setattr(batches, "chapter_texts", lambda _synopsis: {"01.txt": "now"})
    source, report = tmp_path / "chapters/01.txt", tmp_path / "reports/01.md"
    source.parent.mkdir()
    report.parent.mkdir()
    source.write_text("now", encoding="utf-8")
    report.write_text("### Assessment\nok\n", encoding="utf-8")
    review.seen_text(report).write_text("before", encoding="utf-8")

    def reviewer(args, **_):
        assert not report.exists()
        if written:
            report.write_text(written, encoding="utf-8")
        return subprocess.CompletedProcess(args, code, "", "codex not on PATH")
    monkeypatch.setattr(review.subprocess, "run", reviewer)
    monkeypatch.setattr(sys, "argv", ["review.py", "story", "01"])
    assert review.main() == (0 if passes else 1)
    (_, found, now), = review.story_reports()
    assert bool(found and now) is passes
    assert report.exists() is passes


def test_minor_notes_of_line_reviews_reach_the_checklist_once(tmp_path, monkeypatch):
    entries = {"103:006ca4": {"en": "Stiff."}, "103:000001": {"en": "Dull."}}
    report = tmp_path / "b001.md"
    report.write_text("#### Minor\n- 103:006ca4 - JP - stiff\n- 103:000001 - JP - dull\n### Assessment\nok\n", encoding="utf-8")
    seen = {i: batches.digest(e["en"]) for i, e in entries.items()}
    monkeypatch.setattr(review, "STORY", tmp_path)
    monkeypatch.setattr(review, "POLISH", tmp_path / "polish.md")
    monkeypatch.setattr(review, "story_reports", list)
    monkeypatch.setattr(review, "line_reports", lambda: [(report, seen)])
    monkeypatch.setattr(review, "rulings", dict)
    monkeypatch.setattr(batches, "index", lambda: entries)
    review.POLISH.write_text("- [ ] 103:006ca4 - JP - the story reviewer's words\n", encoding="utf-8")
    review.verdicts()
    review.verdicts()
    assert review.POLISH.read_text(encoding="utf-8").splitlines() == [
        "- [ ] 103:006ca4 - JP - the story reviewer's words", "- [ ] 103:000001 - JP - dull"]


def test_rulings_have_a_reason():
    ruled = review.rulings()
    assert ruled and all(ruled.values()) and set(ruled) <= set(batches.index())
