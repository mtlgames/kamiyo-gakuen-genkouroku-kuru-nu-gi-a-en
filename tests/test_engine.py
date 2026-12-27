"""The English text engine: patch, widths, moved strings, long table texts (docs/re/engine.md)."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import dwarf1  # noqa: E402
import engine  # noqa: E402
import font  # noqa: E402
import textio  # noqa: E402

needs_rom = pytest.mark.skipif(not build.ORIGINAL.is_file() or not engine.ARMIPS.is_file(),
                               reason="no dump in rom/ or no armips")


@pytest.fixture(scope="module")
def elf():
    return disc.read(build.ORIGINAL, build.EXECUTABLE)


def word(data, va):
    return struct.unpack_from("<I", data, engine.file_offset(va))[0]


def string_at(data, va):
    at = engine.file_offset(va)
    return data[at:data.index(b"\0", at)]


def test_encoding_uses_one_byte_per_letter_and_refuses_unknown_characters():
    assert engine.encode("caf\u00e9 \u2014 I\u2019m") == b"caf\xa6 \xa5 I\xa2m"
    assert engine.encode("room #2#n#Name[0]") == b"room \xa72#n#Name[0]"
    with pytest.raises(UnicodeEncodeError):
        engine.encode("\U0001f600")


def test_the_name_grid_types_one_byte_letters_and_shows_two_byte_caps():
    keys = "".join(engine.KEYS)
    assert len(keys) == 60 and len(set(keys)) == 60 and len(engine.encode(keys)) == 60
    for cap in engine.KEY_CAPS.values():
        assert len(cap.encode("cp932")) == 2


@needs_rom
def test_strings_copied_into_a_fixed_buffer_are_never_moved(elf):
    assert textio.elf_slot(elf, 0x226F10) == 31 and textio.elf_slot(elf, 0x227640) == 19
    found = textio.copied_strings(elf, {0x226EF0, 0x227640, 0x227720, 0x227960, 0x32D3A0})
    assert set(found) == {0x226EF0, 0x227640, 0x227720, 0x227960}
    files = textio.game_files()
    docs = {"exe.json": [{"id": "exe:226f10", "jp": "\u8a2d\u5b9a", "en": "S" * 32, "box": "exe_data"}]}
    with pytest.raises(ValueError):
        textio.insert(files, docs, english_engine=True)


def test_text_width_skips_codes():
    table = [10] * 256
    assert engine.text_px(table, b"#Scale[0.8]ab") == 16
    assert engine.text_px(table, "\u3042b".encode("cp932")) == 35


def test_every_character_is_rounded_on_its_own_as_the_renderer_does():
    table = [7.5] * 256
    assert engine.text_px(table, b"ab") == 16          # 7.5 rounds up, twice
    assert engine.text_px(table, b"ab", 0.9) == 14     # 6.75 + 0.5, cut
    assert engine.text_px(table, "\u3042\u3042".encode("cp932"), 0.9) == 44  # 22.49..: the game's own code only cuts
    table = [10] * 256
    assert engine.text_px(table, b"a", 0.9) == 9 and engine.text_px(table, b"a#Scale[0.5]a", 0.9) == 14


@needs_rom
def test_strings_with_full_width_spaces_are_extracted(elf):
    # str.isprintable() is False for U+3000; that once hid every yes/no prompt
    assert "\u3000" in textio.elf_strings(elf)[0x32D3A0][0].decode("cp932")


@needs_rom
def test_every_letter_is_drawn_and_has_a_width(elf):
    out, _info = engine.patch(elf)
    table = engine.widths(elf)
    fnt = font.Font(out)
    for code in [*range(0x21, 0x7F), *engine.EXTRA.values()]:
        width, height, bitmap = fnt.glyph(fnt.index(code))
        assert 4 <= table[code] <= 25 and height == 23 and any(bitmap), hex(code)
        if chr(code) != "#":  # starts a code; the sign itself is NUMBER_SIGN
            assert out[engine.file_offset(engine.DRAW_FLAGS) + code] != 0xFF, chr(code)


@needs_rom
def test_the_patch_stays_inside_the_segment_and_out_of_the_original_code(elf):
    out, info = engine.patch(elf, {}, [b"long"])
    assert len(out) == len(elf) and out[:0x80] == elf[:0x80]
    assert info["free"] > 400_000
    assert engine.CAVE[1] <= font.FONT_VA + max(
        struct.unpack_from("<BBHI", elf, engine.file_offset(font.FONT_VA) + font.Font(elf).info + i * 8)[3]
        for i in range(7119)) + font.Font(elf).bitmaps + 138


@needs_rom
def test_every_full_name_is_printed_given_name_first(elf):
    """No call is left that hands sprintf a "%s %s" name format directly."""
    patched, _info = engine.patch(elf, {}, [])
    formats = {at - 0x80 + 0x100000 for at in (elf.find(b"\0" + f + b"%s %s\0") + 1 for f in
               (b"", b"#Scale[0.85]", b"#Color[3]", b"#Scale[0.9]"))}
    calls = {"old": 0, "new": 0}
    for low, high, _name, _unit in dwarf1.functions(elf):
        for pc in range(low, high, 4):
            if word(elf, pc) != (3 << 26 | 0x129768 >> 2):
                continue
            lui, passed = 0, None
            for at in range(max(low, pc - 0x50), pc + 8, 4):
                w = word(elf, at)
                if w >> 16 == 0x3C05:  # lui a1
                    lui = (w & 0xFFFF) << 16
                elif w >> 16 == 0x24A5:  # addiu a1, a1
                    passed = lui + (w & 0xFFFF) - ((w & 0x8000) << 1)
            if passed in formats:
                calls["old" if word(patched, pc) == word(elf, pc) else "new"] += 1
    assert calls == {"old": 0, "new": 22}


@needs_rom
def test_a_long_string_moves_with_its_references_and_a_long_description_gets_a_code():
    files = textio.game_files()
    docs = textio.extract(files, textio.read_classes(ROOT / "tools/exe_strings.tsv"))
    prompt = next(e for e in docs["exe.json"] if e["id"] == "exe:32d3a0")
    prompt["en"] = "#Scale[0.8]" + "Do you want to go inside this place right now? " * 3
    desc = next(e for e in docs["tables.json"] if e["id"] == "SCRIPT/54:000:desc")
    desc["en"] = "Takes thirty percent off the damage#nfrom every attack of the fire element."
    out = textio.insert(files, docs, english_engine=True)
    (kind, lui, low), = engine.reference_sites(files["ELF"], [0x32D3A0])[0x32D3A0]
    high, = struct.unpack_from("<H", out["ELF"], engine.file_offset(lui))
    low, = struct.unpack_from("<h", out["ELF"], engine.file_offset(low))
    assert kind == "pair" and string_at(out["ELF"], (high << 16) + low) == engine.encode(prompt["en"])
    assert b"#T[0]\0" in out["SCRIPT/54"][:120] and engine.encode(desc["en"]) in out["ELF"]
    with pytest.raises(ValueError):
        textio.insert(files, docs)


@needs_rom
def test_a_map_point_name_longer_than_its_record_becomes_a_code():
    """MapBaseSet keeps 20 bytes of a name: longer ones showed cut ("Civiliza") on the town map."""
    files = textio.game_files()
    docs = textio.extract(files, textio.read_classes(ROOT / "tools/exe_strings.tsv"))
    name = next(e for e in docs["names.json"] if e["box"] == "place")
    name["en"] = "#Scale[0.85]Civilization Street"
    out = textio.insert(files, docs, english_engine=True)
    scripts = [data for key, data in out.items() if key.startswith("SCRIPT/") and textio.is_stcm2(data)]
    places = [s for data in scripts for _off, op, s in textio.stcm2_strings(data) if textio.BOX_OF[op] == "place"]
    assert any(s.startswith(b"#T[") for s in places)
    assert all(len(s) < textio.PLACE_FIELD for s in places)
    assert engine.encode(name["en"]) in out["ELF"]
