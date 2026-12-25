"""Text extraction: script/ matches the dump, inserts back byte for byte, and no Japanese is left out."""
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import stcm2  # noqa: E402
import textio  # noqa: E402

needs_rom = pytest.mark.skipif(not build.ORIGINAL.is_file(), reason="no dump in rom/")


def script(lines, label_target):
    """A tiny STCM2 file: a text box of `lines`, an instruction with a label param pointing at the last one, and one
    export naming the box."""
    head = bytearray(0x60)
    head[:5] = b"STCM2"
    head[-12:] = b"CODE_START_\0"
    code = b""
    offs = []
    for line in lines:
        offs.append(len(head) + len(code))
        block = stcm2.string_block(line)
        start = offs[-1] + 16 + 12
        code += struct.pack("<4I", 0, stcm2.DIALOGUE, 1, 28 + len(block))
        code += struct.pack("<3I", start, 0xff000000, 0xff000000) + block
    last = len(head) + len(code)
    offs.append(last)
    code += struct.pack("<4I", 0, 0xd3, 1, 28)
    code += struct.pack("<3I", stcm2.LABEL_PARAM, label_target(offs), 0xff000000)
    d = head + code + b"EXPORT_DATA\0"
    struct.pack_into("<II", d, 0x20, len(d), 1)
    d += struct.pack("<I32sI", 0, b"sure1", offs[0])
    return bytes(d), offs


def test_box_grows_and_shrinks_and_offsets_follow():
    data, offs = script([b"ab", b"cd"], lambda o: o[-1])
    assert stcm2.build(data, {}) == data
    grown = stcm2.build(data, {offs[0]: [b"longer line one", b"two", b"three"]})
    exports, insns = stcm2.parse(grown)
    assert [i[2] for i in insns] == [0xd2, 0xd2, 0xd2, 0xd3]
    assert list(exports) == [insns[0][0]]
    assert insns[3][3][0][1] == insns[3][0]  # the label param still names the closing instruction
    assert stcm2.build(grown, {insns[0][0]: [b"ab", b"cd"]}) == data


def test_a_jump_into_a_box_is_refused():
    data, offs = script([b"ab", b"cd"], lambda o: o[1])
    with pytest.raises(ValueError):
        stcm2.build(data, {offs[0]: [b"x"]})


@needs_rom
def test_script_round_trips_and_covers_the_text():
    assert subprocess.call([sys.executable, "-X", "utf8", str(ROOT / "tools/extract.py"), "--verify"]) == 0


@needs_rom
def test_english_is_inserted_into_every_kind_of_text():
    files = textio.game_files()
    docs = textio.extract(files, textio.read_classes(ROOT / "tools/exe_strings.tsv"))
    box = next(e for e in docs["scenario/103.json"] if e["box"] == "dialogue" and "\n" in e["jp"])
    name = next(e for e in docs["names.json"] if e["box"] == "speaker")
    item = next(e for e in docs["tables.json"] if e["id"] == "SCRIPT/52:000:name")
    word = next(e for e in docs["exe.json"] if e["max"] >= 3)
    box["en"], name["en"], item["en"], word["en"] = "One line now.", "Noin", "Salve", "Yes"
    out = textio.insert(files, docs)
    off = int(box["id"].split(":")[1], 16)
    assert next(lines for o, _who, lines in textio.stcm2_boxes(out["SCRIPT/103"]) if o == off) == ["One line now."]
    assert b"Noin\0" in out["SCRIPT/103"]
    assert b"Salve\0\xff" in out["SCRIPT/52"]
    va = int(word["id"].split(":")[1], 16)
    assert out["ELF"][va - textio.ELF_BASE + textio.ELF_FILE_OFFSET:][:4] == b"Yes\0"
    assert len(out["ELF"]) == len(files["ELF"])
