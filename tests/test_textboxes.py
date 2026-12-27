"""The width gate: every entry has a measured box, the marker build fits it, and a wide or long line is caught."""
import copy
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import engine  # noqa: E402
import marker  # noqa: E402
import textboxes  # noqa: E402

pytestmark = pytest.mark.skipif(not build.ORIGINAL.is_file(), reason="needs the dump in rom/")


@pytest.fixture(scope="module")
def table():
    return engine.widths(disc.read(build.ORIGINAL, build.EXECUTABLE))


@pytest.fixture(scope="module")
def entries():
    return [e for doc in build.read_script().values() for e in doc]


def test_every_entry_has_a_measured_box(entries, table):
    japanese_only = [{**e, "en": ""} for e in entries]
    assert textboxes.problems(japanese_only, textboxes.load(), table)[0] == []


def check(entry, table, en, others=()):
    boxes = textboxes.load()
    entries = [{**entry, "en": en}, *others]
    return [p for p in textboxes.problems(entries, boxes, table)[0] if p.startswith(entry["id"] + ":")]


def test_wide_long_and_extra_lines_are_caught(entries, table):
    line = next(e for e in entries if e["box"] == "dialogue" and "\n" not in e["jp"])
    assert check(line, table, "Fine.\nFine.\nFine.") == []
    assert "4 lines" in check(line, table, "a\nb\nc\nd")[0]
    assert "px" in check(line, table, "W" * 60)[0]
    speaker = next(e for e in entries if e["box"] == "speaker")
    assert "24 bytes" in check(speaker, table, "i" * 24)[0]


def test_a_box_drawn_small_is_measured_as_the_game_rounds_it(entries, table):
    desc = next(e for e in entries if e["box"] == "SCRIPT52_desc")
    assert textboxes.bases(desc, textboxes.load()) == [0.8]
    # At 0.8 a 7.5 px space is 6 pixels and W rounds on its own: the sum is not 0.8 times the unscaled one.
    assert textboxes.drawn(table, "i" * 20, engine.encode, 0.8) == 20 * engine.advance(int(table[ord("i")] * 2), 0.8)


def test_a_name_counts_inside_a_battle_message(entries, table):
    by_id = {e["id"]: e for e in entries}
    attack = by_id["exe:32ba00"]
    enemy = next(e for e in entries if e["box"] == "SCRIPT53_name")
    short, wide = {**enemy, "en": "Imp"}, {**enemy, "en": "W" * 14}
    assert check(attack, table, "%s attacks and does it", [short]) == []
    assert "px" in check(attack, table, "%s attacks and does it", [wide])[0]


def test_a_name_the_code_compares_must_match_its_table(entries, table):
    boss = next(e for e in entries if e["id"] == "exe:32bf50")
    enemy = next(e for e in entries if e["box"] == "SCRIPT53_name" and e["jp"] == boss["jp"])
    assert check(boss, table, "Nemesis", [{**enemy, "en": "Nemesis"}]) == []
    assert "must be the same" in check(boss, table, "Nemesis", [{**enemy, "en": "Nemesys"}])[0]


def columns(text, width):
    """Where each part set apart by a full-width space starts and ends, in pixels: [(start, end), ...]"""
    out, x = [], 0
    for part in re.split("(\u3000+)", re.sub(r"#Scale\[[^\]]*\]", "", text).split("#n")[0]):
        ink = part.strip(" \u3000")
        if ink:
            start = x + width(part[:part.index(ink[0])])
            out.append((start, start + width(ink)))
        x += width(part)
    return out


def test_labels_around_a_slider_keep_the_place_the_bar_leaves_them(entries, table):
    by_id = {e["id"]: e for e in entries}
    for ident in ("exe:32a6f0", "exe:32a7b0"):  # the bar is a sprite between the last two columns
        jp = columns(by_id[ident]["jp"], lambda s: sum(25 if ord(c) > 255 else 12.5 for c in s))
        en = columns(by_id[ident]["en"], lambda s: engine.text_px(table, engine.encode(s), 1.0))
        assert len(en) == len(jp)
        assert en[-2][0] >= jp[-2][0] - 1 and en[-2][1] <= jp[-2][1] + 1, ident
        assert abs(en[-1][0] - jp[-1][0]) <= 12, ident


def test_question_frames_are_as_wide_as_the_gate_thinks():
    asm = (ROOT / "asm/engine.asm").read_text(encoding="utf-8")
    boxes = textboxes.load()
    for site, name in ((0x13efa8, "prompt_reset"), (0x1fafa8, "prompt_title"), (0x1fb1b0, "prompt_names"),
                       (0x2085e0, "prompt_story")):
        frame = int(re.search(rf"\.org 0x{site:x} :: addiu a1, zero, (\d+)", asm)[1])
        assert boxes[name]["px"] * boxes[name]["scales"][0] <= frame - 33, name


def test_every_story_line_fits_the_backlog_too(entries, table):
    """The backlog shows dialogue and choices in a narrower box than the story: 935 lines once ran out of it."""
    asm = (ROOT / "asm/engine.asm").read_text(encoding="utf-8")
    assert ".org 0x1341a8 :: lui v0, 0x3f70" in asm  # its window factor: 0x3f700000 = 0.9375
    box = textboxes.load()["backlog"]
    scale, = box["scales"]
    arrow, seen = engine.text_px(table, "→".encode("cp932"), scale), 0
    for e in entries:
        if e.get("en") and textboxes.group(e) in ("dialogue", "choice"):
            lead = arrow if textboxes.group(e) == "choice" else 0
            px = lead + textboxes.drawn(table, re.sub(r"#Scale\[[^\]]*\]", "", e["en"]), engine.encode, scale)
            assert px <= box["px"] * scale, (e["id"], px)
            seen += 1
    assert seen > 8000


def test_marker_text_fits_the_boxes_except_where_the_id_is_wider(entries, table):
    docs = marker.marked({"all": copy.deepcopy(entries)}, table)
    wide = [p for p in textboxes.problems(docs["all"], textboxes.load(), table)[0] if " px, " in p]
    # Boxes narrower than an id, and messages with names or ASCII between the Japanese (an id beside a full skill name
    # in stone_prompt; the English puts the name on its own line).
    allowed = {"option_mark", "option_slider", "card_date", "prompt_yesno", "battle_yesno", "default_name",
               "battle_log", "card_message", "option_info", "stone_info", "prompt", "prompt_reset", "prompt_title",
               "prompt_names", "prompt_story", "stone_prompt"}
    assert {p.split(" px, ")[1].split()[0] for p in wide} <= allowed
    assert len(wide) < 70
