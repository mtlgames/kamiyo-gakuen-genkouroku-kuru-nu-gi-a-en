"""tools/batches.py's adapter: typed English becomes wrapped, typeset script text, and the game's rules are enforced."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches  # noqa: E402
import build  # noqa: E402

pytestmark = pytest.mark.skipif(not build.ORIGINAL.is_file(), reason="needs the dump in rom/")


def entry(jp, box="dialogue", ident="103:000000", **more):
    return {"id": ident, "jp": jp, "en": "", "box": box, "speaker": "", **more}


SPEECH = entry("「長い話だ。\nとても長い」")
LONG = '"It is a long story, a very long one, and nobody -- not even you -- will want to hear all of it tonight."'


def test_dialogue_is_wrapped_and_typeset():
    en = batches.normalise(SPEECH, LONG)
    assert en.count("\n") == 2 or en.count("\n") == 1
    assert en.startswith("\u201cIt") and en.endswith("tonight.\u201d") and "nobody\u2014not" in en
    assert batches.problems(SPEECH, en, []) == []


def test_stored_text_reads_back_as_typed_and_normalising_twice_changes_nothing():
    en = batches.normalise(SPEECH, LONG)
    back = batches.shown({**SPEECH, "en": en})
    assert "\n" not in back
    assert batches.normalise(SPEECH, back) == en
    assert batches.plain_typing(back) == batches.plain_typing(LONG)


def test_an_explicit_break_stays():
    en = batches.normalise(SPEECH, '"One.\\nTwo."')
    assert en == "\u201cOne.\nTwo.\u201d"
    assert batches.shown({**SPEECH, "en": en}) == "\u201cOne.\\nTwo.\u201d"


def test_quotes():
    assert batches.typeset("'Tis 'fine' and it's \"ok\"") == "\u2019Tis \u2018fine\u2019 and it\u2019s \u201cok\u201d"
    assert batches.typeset("(\"a\")") == "(\u201ca\u201d)"
    assert batches.typeset("\"'Scuse me--\"") == "\u201c\u2019Scuse me\u2014\u201d"


def test_too_much_text_is_caught():
    assert any("lines" in p for p in batches.problems(SPEECH, batches.normalise(SPEECH, LONG[:-1] + LONG[1:]), []))


def test_scene_card_is_centred():
    card = entry("#Scale[1.4]　　　　―　翌　日　―")
    en = batches.normalise(card, "#Scale[1.4]The Next Day")
    assert en.startswith("#Scale[1.4]   ") and en.endswith("The Next Day")
    assert batches.problems(card, en, []) == []


def test_speech_marks_and_player_honorifics():
    line = entry("「#Name[2]君！」")
    assert batches.problems(line, batches.normalise(line, '"#Name[2]-kun!"'), []) == []
    assert any("honorific" in p for p in batches.problems(line, batches.normalise(line, '"#Name[2]!"'), []))
    assert any("quote" in p for p in batches.problems(line, batches.normalise(line, "#Name[2]-kun!"), []))


def test_glossary_term_over_a_line_break():
    line = entry("神代\n學園だ")
    terms = [(["神代學園"], ["Kamiyo Academy"], [])]
    assert batches.problems(line, batches.normalise(line, "The school."), terms) == ["glossary: 神代學園 -> Kamiyo Academy"]
    assert batches.problems(line, batches.normalise(line, "It's Kamiyo Academy."), terms) == []


def test_names_in_fixed_fields_are_measured_in_bytes():
    name = entry("司摩", "SCRIPT53_name", "SCRIPT/53:000:name", max=31)
    assert any("bytes" in p for p in batches.problems(name, "i" * 32, []))


def test_unreachable_files_stay_japanese():
    keep = batches.keep_jp()
    assert batches.kept("102:0041d8", keep) and not batches.kept("103:0041d8", keep)
