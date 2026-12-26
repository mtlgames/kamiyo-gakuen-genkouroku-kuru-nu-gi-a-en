"""The review gate: a review counts only for the wording the reviewer saw."""
import sys
from pathlib import Path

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


def test_rulings_have_a_reason():
    ruled = review.rulings()
    assert ruled and all(ruled.values()) and set(ruled) <= set(batches.index())
