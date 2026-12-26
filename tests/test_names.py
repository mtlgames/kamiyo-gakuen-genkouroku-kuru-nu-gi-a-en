"""Two player-entered names of the longest the screen takes fit every window that prints a full name: the built
executable's own FitName code is run on them (asm/engine.asm), and the result measured as the renderer draws it."""
import random
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import engine  # noqa: E402

pytestmark = pytest.mark.skipif(not build.ORIGINAL.is_file() or not engine.ARMIPS.is_file(),
                                reason="no dump in rom/ or no armips")

A0, A1, A2, A3 = 4, 5, 6, 7
# (hook, pixels the window has, scale of its string in percent)
HOOKS = (("fitstatussmall", 155, 80), ("fitstatus", 155, 100), ("fitpanel", 182, 100), ("fitstone", 182, 90))


@pytest.fixture(scope="module")
def built():
    elf = disc.read(build.ORIGINAL, build.EXECUTABLE)
    out, symbols = engine.patch(elf)
    return out, symbols, engine.widths(elf)


def run(elf, pc, until, regs, memory):
    """Just enough of the CPU for FitName: runs from pc until it reaches `until`."""
    r = [0] * 32
    for reg, value in regs.items():
        r[reg] = value
    lo = hi = 0

    def load(at):
        return memory[at] if at in memory else elf[engine.file_offset(at)]

    target = None
    for _ in range(5000):
        if pc == until:
            return r
        w, = struct.unpack_from("<I", elf, engine.file_offset(pc))
        op, rs, rt, rd, fn = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31, w & 63
        imm = w & 0xFFFF
        signed = imm - ((imm & 0x8000) << 1)
        after, target = target, None
        branch = None
        if w == 0:
            pass
        elif op == 0 and fn in (0x21, 0x2D, 0x25, 0x23):
            r[rd] = (r[rs] - r[rt] if fn == 0x23 else r[rs] | r[rt] if fn == 0x25 else r[rs] + r[rt]) & 0xFFFFFFFF
        elif op == 0 and fn == 0x2A:
            r[rd] = int(r[rs] < r[rt])
        elif op == 0 and fn == 0x19:
            lo, hi = r[rs] * r[rt] & 0xFFFFFFFF, r[rs] * r[rt] >> 32
            if rd:
                r[rd] = lo
        elif op == 0 and fn == 0x1B:
            lo, hi = r[rs] // r[rt], r[rs] % r[rt]
        elif op == 0 and fn in (0x10, 0x12):
            r[rd] = hi if fn == 0x10 else lo
        elif op == 0x0F:
            r[rt] = imm << 16
        elif op in (0x09, 0x19):
            r[rt] = (r[rs] + signed) & 0xFFFFFFFF
        elif op == 0x0B:
            r[rt] = int(r[rs] < signed)
        elif op == 0x24:
            r[rt] = load(r[rs] + signed)
        elif op == 0x28:
            memory[r[rs] + signed] = r[rt] & 0xFF
        elif op in (0x04, 0x05):
            if (r[rs] == r[rt]) == (op == 0x04):
                branch = pc + 4 + signed * 4
        elif op == 0x02:
            branch = (w & 0x3FFFFFF) << 2
        else:
            raise AssertionError(f"{pc:x}: {w:08x} is not an instruction this test runs")
        r[0] = 0
        if after is not None:
            pc = after
        else:
            target, pc = branch, pc + 4
    raise AssertionError("no end")


def formatted(built, hook, given, surname):
    """(line the window draws, whether the game's format was replaced)."""
    elf, symbols, _table = built
    names = {0x1000000: engine.encode(surname), 0x1000100: engine.encode(given)}
    memory = {at + i: b for at, raw in names.items() for i, b in enumerate(raw + b"\0")}
    r = run(elf, symbols[hook], symbols["givennamefirst"], {A1: 0, A2: 0x1000000, A3: 0x1000100}, memory)
    if not r[A1]:
        return engine.encode(f"{given} {surname}"), False
    fmt = bytearray()
    while byte := memory.get(r[A1] + len(fmt), elf[engine.file_offset(r[A1] + len(fmt))]):
        fmt.append(byte)
    return bytes(fmt).replace(b"%s %s", engine.encode(f"{given} {surname}")), True


def legal_names(table):
    """Names the entry screen takes: the widest of each letter, the widest mixes and random ones."""
    keys = "".join(engine.KEYS)
    half = {k: int(table[engine.encode(k)[0]] * 2) for k in keys}
    out = {"WWWWe", "Aki"}
    for k in keys:
        out.add(k * min(engine.NAME_LETTERS, engine.NAME_PX * 2 // half[k]))
    rng = random.Random(1)
    for _ in range(3000):
        name = ""
        for k in rng.choices(keys, k=engine.NAME_LETTERS):
            if sum(half[c] for c in name + k) <= engine.NAME_PX * 2:
                name += k
        out.add(name)
    return sorted(out, key=lambda n: (-sum(half[c] for c in n), n))


def test_two_of_the_widest_names_fit_every_full_name_window(built):
    table = built[2]
    names = legal_names(table)
    pairs = [(a, b) for a in names[:40] for b in names[:40]] + list(zip(names, reversed(names)))
    for hook, room, base in HOOKS:
        for given, surname in pairs:
            line, shrunk = formatted(built, hook, given, surname)
            px = engine.text_px(table, line, base / 100)
            assert px <= room, (hook, given, surname, line, px)
            if shrunk:  # the window's scale is back behind the name
                assert re.search(rb"#Scale\[(\d\.\d\d)\]$", line)[1] == b"%.2f" % (base / 100)


def test_a_name_that_fits_keeps_the_games_own_format(built):
    for hook, _room, _base in HOOKS:
        assert formatted(built, hook, "Rui", "Kusanagi") == (engine.encode("Rui Kusanagi"), False)
    assert formatted(built, "fitstatussmall", "WWWWe", "WWWWe")[1]
