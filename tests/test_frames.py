"""Wider stack frames: only the listed functions change, and only by moving what sits behind the text buffer."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import dwarf1  # noqa: E402
import frames  # noqa: E402

SW_RA, ADDIU = 0xAFBF0000, 0x27A40000  # sw ra, x(sp); addiu a0, sp, x


def test_only_offsets_behind_the_buffer_move():
    ends, extra, frame = (0xB0, 0x100), 0x40, 0x100
    assert frames.new_word(0x27BD0000 | -frame & 0xFFFF, frame, extra, ends) == 0x27BD0000 | -(frame + 0x80) & 0xFFFF
    assert frames.new_word(0x27BD0000 | frame, frame, extra, ends) == 0x27BD0000 | (frame + 0x80)
    assert frames.new_word(SW_RA | 0xA0, frame, extra, ends) == SW_RA | 0xA0  # the buffer's own start
    assert frames.new_word(ADDIU | 0xB0, frame, extra, ends) == ADDIU | 0xF0  # the next local
    assert frames.new_word(SW_RA | 0x108, frame, extra, ends) == SW_RA | 0x188  # an argument in the caller's frame
    assert frames.new_word(0x24840010, frame, extra, ends) == 0x24840010  # addiu a0, a0, 16: no stack pointer


def test_an_unknown_use_of_the_stack_pointer_stops_the_build():
    with pytest.raises(ValueError):
        frames.new_word(0x03A0202D, 0x100, 0x40, (0x100,))  # move a0, sp


def test_an_indexed_array_must_lie_before_the_buffer():
    index = 0x005D1021  # addu v0, v0, sp
    assert frames.indexes_below([index, 0x24510040], 0, 0x100)  # addiu s1, v0, 0x40
    assert not frames.indexes_below([index, 0x24510140], 0, 0x100)
    assert not frames.indexes_below([0x24510040, 0], 0, 0x100)


@pytest.mark.skipif(not build.ORIGINAL.is_file(), reason="needs the dump in rom/")
def test_nothing_outside_the_listed_functions_changes():
    elf = disc.read(build.ORIGINAL, build.EXECUTABLE)
    functions = dwarf1.functions(elf)
    grown = frames.grow(elf, functions)
    assert len(grown) == len(elf)
    inside = {low: high for low, high, _name, _unit in functions if low in frames.GROW}
    pos = 0
    for low, high in sorted(inside.items()):
        assert grown[pos:low - frames.BASE] == elf[pos:low - frames.BASE]
        pos = high - frames.BASE
        first = struct.unpack_from("<I", elf, low - frames.BASE)[0]
        assert first >> 16 != 0x27BD or grown[low - frames.BASE:low - frames.BASE + 4] != struct.pack("<I", first)
    assert grown[pos:] == elf[pos:]
