"""The debug tool's scene list stays in step with warp.lua, and stcm2.py walks a script file."""
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from stcm2 import parse  # noqa: E402


def test_every_scene_is_defined_in_warp_lua():
    lua = (ROOT / "tools/debug/warp.lua").read_text(encoding="utf-8")
    known = set(re.findall(r'\b(\w+) = "\d+:\w+"', lua)) | set(re.findall(r"^  (\w+) = \{", lua, re.M))
    rows = [line.split("\t") for line in (ROOT / "tools/debug/scenes.tsv").read_text(encoding="utf-8").splitlines()
            if line and not line.startswith("#")]
    assert rows
    assert [r[0] for r in rows if r[0] not in known] == []
    assert len({r[0] for r in rows}) == len(rows)


def test_parse_walks_one_instruction():
    text = b"abc\0"
    block = struct.pack("<4I", 0, 1, 1, len(text)) + text
    insn = struct.pack("<4I3I", 0, 0xd2, 1, 16 + 12 + len(block), 0, 0, 0) + block
    head = b"STCM2".ljust(0x20, b"\0")
    code = b"CODE_START_".ljust(12, b"\0")
    start = 0x28 + len(code)
    export_off = start + len(insn) + 12
    export = struct.pack("<I32sI", 0, b"sure1", start)
    data = head + struct.pack("<II", export_off, 1) + code + insn + b"EXPORT_DATA\0" + export
    exports, insns = parse(data)
    assert exports == {start: "sure1"}
    assert [(i[2], i[4][0][1]) for i in insns] == [(0xd2, text)]
