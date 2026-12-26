"""The width gate: every entry has a measured box, the marker build fits it, and a wide or long line is caught."""
import copy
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


def test_marker_text_fits_the_boxes_except_where_the_id_is_wider(entries, table):
    docs = marker.marked({"all": copy.deepcopy(entries)}, table)
    wide = [p for p in textboxes.problems(docs["all"], textboxes.load(), table)[0] if " px, " in p]
    # Boxes narrower than an id, and messages with names or ASCII between the Japanese (an id beside a full skill name
    # in stone_prompt; the English puts the name on its own line).
    allowed = {"option_mark", "option_slider", "card_date", "prompt_yesno", "battle_yesno", "default_name",
               "battle_log", "card_message", "option_info", "stone_info", "prompt", "stone_prompt"}
    assert {p.split(" px, ")[1].split()[0] for p in wide} <= allowed
    assert len(wide) < 70
