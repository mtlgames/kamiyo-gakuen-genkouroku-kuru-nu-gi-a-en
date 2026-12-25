"""The English text engine: patch, widths, moved strings, long table texts (docs/re/engine.md)."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import engine  # noqa: E402
import font  # noqa: E402
import textio  # noqa: E402

needs_rom = pytest.mark.skipif(not build.ORIGINAL.is_file() or not engine.ARMIPS.is_file(),
                               reason="no dump in rom/ or no armips")


@pytest.fixture(scope="module")
def elf():
    return disc.read(build.ORIGINAL, build.EXECUTABLE)


def string_at(data, va):
    at = engine.file_offset(va)
    return data[at:data.index(b"\0", at)]


def test_encoding_uses_one_byte_per_letter_and_refuses_unknown_characters():
    assert engine.encode("caf\u00e9 \u2014 I\u2019m") == b"caf\xa6 \xa5 I\xa2m"
    with pytest.raises(UnicodeEncodeError):
        engine.encode("\U0001f600")


def test_text_width_skips_codes():
    table = [10] * 256
    assert engine.text_px(table, b"#Scale[0.8]ab") == 20
    assert engine.text_px(table, "\u3042b".encode("cp932")) == 35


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
        if chr(code) not in "#\\^`":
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
