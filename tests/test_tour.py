"""The QA tour's own checks (tools/tour.py), and the centred texts phase 8 found out of place."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import engine  # noqa: E402

pytestmark = pytest.mark.skipif(not build.ORIGINAL.is_file(), reason="no dump in rom/")

# question -> (width of its frame, scale): AD_CheckWinMake's callers, as asm/engine.asm leaves them
QUESTIONS = {"32a660": (282, 0.8), "332e60": (307, 1), "332e90": (324, 1), "333db0": (279, 0.9), "333cf0": (257, 0.8),
             "333d50": (355, 1), "333d70": (355, 1), "333d90": (355, 1), "333df0": (286, 0.8), "333e20": (260, 0.8),
             "333e60": (240, 0.8)}


@pytest.fixture(scope="module")
def table():
    return engine.widths(disc.read(build.ORIGINAL, build.EXECUTABLE))


@pytest.fixture(scope="module")
def english():
    return {e["id"][4:]: e["en"] for e in json.loads((ROOT / "script/exe.json").read_text(encoding="utf-8"))}


def margins(table, line, room, scale):
    lead = line[:len(line) - len(line.lstrip(" \u3000"))]
    left = engine.text_px(table, engine.encode(lead + "I"), scale) - engine.text_px(table, b"I", scale)
    return left, room - engine.text_px(table, engine.encode(line.rstrip(" \u3000")), scale)


def test_questions_stand_in_the_middle_of_their_frames(table, english):
    for address, (frame, scale) in QUESTIONS.items():
        for line in re.sub(r"#Scale\[[^\]]*\]", "", english[address]).split("#n"):
            left, right = margins(table, line, frame - 34, scale)
            assert left >= 0 and right >= -1 and abs(left - right) <= 15, (address, line, left, right)


def test_yes_and_no_stand_in_the_middle_of_their_buttons(table, english):
    for address in ("32b178", "32b188"):  # win0, win1: 150 wide, text from 41: the button's middle is 34 further
        left, right = margins(table, english[address], 68, 1)
        assert abs(left - right) <= 6, (address, left, right)


def test_a_letter_that_starts_past_the_window_is_reported(table):
    tour = pytest.importorskip("tour")
    name = engine.encode("True Friendship Power")
    assert tour.dropped(table, name, 205, 0.9) == [name]
    assert tour.dropped(table, name, 225, 0.9) == []
    # the scale in front of a line counts, blanks at its end don't, and #Pos starts a new column
    assert tour.dropped(table, b"#Scale[0.8]" + name + b"     ", 205, 0.9) == []
    assert tour.dropped(table, b"#Pos[0,0]Name#Pos[190,0]Name", 205, 1.0)


def test_map_and_item_questions_stand_in_the_middle_of_their_frame(table, english):
    for address in ("32c0f0", "32d3a0", "330ae0", "330b20"):  # mapys_win, sta_yesno_win: text from 210, frame 182 to 458
        line = english[address].split("#n")[0].removeprefix("#Scale[0.8]")
        left, right = margins(table, line, 458 - 210, 0.8)
        assert abs((left + 210 - 182) - right) <= 15, (address, left, right)


def test_the_tour_reads_every_line_and_choice_of_the_script_files():
    """Branches that share one end of a box stand one after the other: none of their boxes may be skipped."""
    tour = pytest.importorskip("tour")
    missed = []
    for number, data in tour.script_files(build.ORIGINAL).items():
        items = tour.items_of(data)
        first = {f"{number:03d}:{a:06x}" for kind, at, _ in items for a in (at[:1] if kind == "box" else at)}
        entries = json.loads((ROOT / f"script/scenario/{number:03d}.json").read_text(encoding="utf-8"))
        missed += [e["id"] for e in entries if e["box"] in ("dialogue", "choice") and e["id"] not in first]
    assert not missed


def test_every_title_and_menu_string_has_a_screen_or_a_reason():
    tour = pytest.importorskip("tour")
    plan = json.loads(tour.PLAN.read_text(encoding="utf-8"))
    groups = {group for entry in plan.values() for group, _window in entry.get("cycle", [])}
    assert {"title", "backlog", "exe:333ea0"} <= groups
    assert {"name_back", "album_open", "battle_lost"} <= set(plan)


def test_steps_of_the_plan():
    tour = pytest.importorskip("tour")
    assert tour.steps("circle*200 -60 !") == "6 circle;200 -;60 -;0 !"
    assert tour.steps("{2 -30 !}") == "30 -;0 !;30 -;0 !"
    assert tour.steps("up") == "6 up;60 -"


def test_every_entry_of_the_plan_names_windows_and_strings_that_exist():
    tour = pytest.importorskip("tour")
    plan = json.loads(tour.PLAN.read_text(encoding="utf-8"))
    scenes = {line.split("\t")[0] for line in (ROOT / "tools/debug/scenes.tsv").read_text(encoding="utf-8").splitlines()}
    for name, entry in plan.items():
        assert entry.get("state", "title") in scenes, name
        assert sum(k in entry for k in ("state", "scene", "boot", "view")) == 1, name
