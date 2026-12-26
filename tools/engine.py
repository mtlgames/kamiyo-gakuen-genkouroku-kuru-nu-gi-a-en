"""engine.py: the English text engine, applied to the executable (docs/re/engine.md).

patch() assembles asm/engine.asm, fills the width table, adds glyphs, moves strings that outgrew their slot into the
font's rare-kanji bitmaps and stores the long texts that #T[n] shows. encode() is the build's character encoding."""
import functools
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import dwarf1  # noqa: E402
import font  # noqa: E402
import frames  # noqa: E402

ARMIPS = ROOT / "tools/armips" / ("armips.exe" if sys.platform == "win32" else "armips")
ASM = ROOT / "asm/engine.asm"
BASE, FILE_OFFSET, SEGMENT = 0x100000, 0x80, 0x237400

# Free space: bitmaps of the level-2 kanji (0x989F-0xEAA4), which no English text uses. The font's range table is cut
# before them, so the game treats those characters as missing instead of drawing code.
FIRST_FREED_CODE = 0x989F
CAVE = (0x2B4040, 0x326300)

DRAW_FLAGS = 0x229CE0  # MkFontPrint's table: 0xFF = advance without drawing
FIGURE_SPACE = 0x1F    # as wide as a digit and never drawn: pads right-aligned numbers
PADDED_NUMBERS = (0x32BEF0, 0x32BF30)  # "  %d" formats of NumRightSift2/3/6
DIGIT_WIDTH = 25       # half pixels: what the game's number fields were laid out with
WIDTHS = {" ": 14,"I": 18, "~": 34, "'": 9}  # half pixels, where the font's own width reads badly
NAME_LETTERS, NAME_PX = 10, 100  # what the name entry screen takes (NAME_BYTES, NAME_WIDTH in asm/engine.asm)

# Characters outside ASCII, on the half-width katakana codes (one byte, and the English has no katakana).
EXTRA = {"\u2018": 0xA1, "\u2019": 0xA2, "\u201c": 0xA3, "\u201d": 0xA4, "\u2014": 0xA5, "\u00e9": 0xA6,
         "\uff03": 0xA7}
NUMBER_SIGN = "\uff03"
UNDRAWN = [ord(c) for c in ";$@[]~{|}_\\^`"] + list(EXTRA.values())  # DRAW_FLAGS entries the patch clears


# Name entry grid: 4 lines of 3 groups of 5 keys. KEY_CAPS is what the grid shows where it is not the full-width letter.
KEYS = ("ABCDE", "FGHIJ", "KLMNO", "PQRST", "UVWXY", "Z\u2019-. ", "abcde", "fghij", "klmno", "pqrst", "uvwxy", "z!?&,")
KEY_CAPS = {" ": "\uff3f", "\u2019": "\u2019", "-": "\uff0d"}
KEY_STRINGS = 0x227AB0  # 12 strings of 11 bytes
KEY_POPUPS = 0x227A70   # popup of each cell; -1 = the cursor skips the cell


def encode(text):
    """English text to the game's bytes. Raises UnicodeEncodeError on a character the font can't show. A '#' starts a
    code only before a letter; elsewhere it is the sign, on its own character code (the game skips a stray 0x23)."""
    out = bytearray()
    text = re.sub(r"#(?![A-Za-z])", NUMBER_SIGN, text)
    for ch in text:
        out += bytes([EXTRA[ch]]) if ch in EXTRA else ch.encode("cp932")
    return bytes(out)


def file_offset(va):
    return va - BASE + FILE_OFFSET


def pixels(fnt, ch):
    """Glyph as rows of 0-3 levels."""
    _w, img = fnt.image(fnt.index(ord(ch)))
    return [[img.getpixel((x, y)) * 3 // 255 for x in range(img.width)] for y in range(img.height)]


def pack(rows, width):
    """2bpp glyph bitmap, `width` pixels wide, rows of whole bytes, first pixel in the high bits."""
    row_bytes = (width + 3) // 4
    out = bytearray()
    for row in rows:
        row = (row + [0] * (row_bytes * 4))[:row_bytes * 4]
        out += bytes(row[i] << 6 | row[i + 1] << 4 | row[i + 2] << 2 | row[i + 3] for i in range(0, len(row), 4))
    return bytes(out)


def _shift(rows, dx, dy):
    blank = [0] * len(rows[0])
    out = []
    for y in range(len(rows)):
        src = rows[y - dy] if 0 <= y - dy < len(rows) else blank
        out.append([src[x - dx] if 0 <= x - dx < len(src) else 0 for x in range(24)])
    return out


def _merge(*glyphs):
    return [[max(g[y][x] for g in glyphs) for x in range(24)] for y in range(len(glyphs[0]))]


def new_glyphs(fnt):
    """{character: (width, rows)} drawn from the font's own shapes."""
    comma = [row if 16 <= y <= 20 else [0] * 8 for y, row in enumerate(pixels(fnt, ","))]
    close = _shift(comma, 0, -10)
    upside_down = _shift([row[::-1] for row in comma[::-1]], -1, 4)  # ink back at columns 2-4, rows 6-10
    acute = [[0] * 24 for _ in range(23)]
    for y, x in ((5, 7), (6, 6), (7, 5)):
        acute[y][x] = acute[y][x + 1] = 3
    grave = [[0] * 24 for _ in range(23)]
    for y, x in ((4, 2), (5, 3), (6, 4)):
        grave[y][x] = grave[y][x + 1] = 3
    slash_width = fnt.glyph(fnt.index(ord("/")))[0]
    backslash = [(row[:slash_width][::-1] + [0] * 24)[:24] for row in pixels(fnt, "/")]  # the font has a yen sign
    dash = [[3 if y in (13, 14) and 1 <= x <= 18 else 0 for x in range(24)] for y in range(23)]
    capital_i = [row if y < 19 else [0] * 24 for y, row in enumerate(pixels(fnt, "I"))]
    return {"\u2018": (7, upside_down), "\u2019": (7, close),
            "\u201c": (11, _merge(upside_down, _shift(upside_down, 5, 0))),
            "\u201d": (11, _merge(close, _shift(close, 5, 0))),
            "\u2014": (20, dash), "\u00e9": (12, _merge(_shift(pixels(fnt, "e"), 0, 0), acute)),
            NUMBER_SIGN: (fnt.glyph(fnt.index(ord("#")))[0], _shift(pixels(fnt, "#"), 0, 0)),
            "`": (8, grave), "\\": (slash_width, backslash),
            "I": (9, _shift(capital_i, -5, 0))}


def width_table(fnt, glyphs):
    """256 widths in half pixels, by character code."""
    table = bytearray([DIGIT_WIDTH]) * 256
    for code in range(0x21, 0x7F):
        table[code] = fnt.glyph(fnt.index(code))[0] * 2
    for ch, (width, _rows) in glyphs.items():
        table[EXTRA.get(ch, ord(ch) & 0xFF)] = width * 2
    for ch, width in WIDTHS.items():
        table[ord(ch)] = width
    for ch in "0123456789":
        table[ord(ch)] = DIGIT_WIDTH
    table[FIGURE_SPACE] = DIGIT_WIDTH
    return bytes(table)


def widths(elf):
    """{one-byte character code: width in pixels} for the text lint; two-byte characters are 25 px."""
    fnt = font.Font(elf)
    return {code: w / 2 for code, w in enumerate(width_table(fnt, new_glyphs(fnt)))}


def _single(value):
    """value as the console's float unit leaves a result: the nearest single towards zero."""
    near = struct.unpack("<f", struct.pack("<f", value))[0]
    if abs(near) <= abs(value):
        return near
    return struct.unpack("<f", struct.pack("<I", struct.unpack("<I", struct.pack("<f", near))[0] - 1))[0]


def advance(width, scale):
    """Pixels the pen moves for a one-byte character `width` half pixels wide (AdvanceSingle in asm/engine.asm): every
    character is rounded on its own."""
    return int(_single(_single(_single(width * scale) * 0.5) + 0.5))


def text_px(table, raw, scale=1.0):
    """Pixels MkFontPrint's pen moves over one line of encoded text. scale: what the line is drawn at when it starts.
    A #Scale[v] code inside sets v. Other '#' codes count nothing. table: widths(), in pixels."""
    total, i = 0, 0
    scale = struct.unpack("<f", struct.pack("<f", scale))[0]
    while i < len(raw):
        c = raw[i]
        if c == 0x23:
            if raw[i + 1:i + 2] == b"n":
                i += 2
                continue
            end = raw.find(b"]", i) + 1 or len(raw)
            if raw[i:i + 7] == b"#Scale[":
                scale = struct.unpack("<f", struct.pack("<f", float(raw[i + 7:end - 1])))[0]
            i = end
        elif 0x81 <= c < 0xA0 or c >= 0xE0:
            total, i = total + int(_single(25 * scale)), i + 2  # the game's own code: no rounding up
        else:
            total, i = total + advance(int(table[c] * 2), scale), i + 1
    return total


def name_px(table, scale=1.0):
    """The widest a player-entered name can be drawn: up to NAME_LETTERS keys of the grid, NAME_PX pixels in all."""
    return _widest_name(tuple(sorted({int(table[c] * 2) for c in encode("".join(KEYS))})), scale)


@functools.cache
def _widest_name(halves, scale):
    best = {0: 0}  # {half pixels used: most pixels drawn} for names of the length reached
    widest = 0
    for _ in range(NAME_LETTERS):
        step = {}
        for used, drawn in best.items():
            for half in halves:
                if used + half <= NAME_PX * 2:
                    step[used + half] = max(step.get(used + half, 0), drawn + advance(half, scale))
        best = step
        widest = max(widest, max(best.values(), default=0))
    return widest


def reference_sites(elf, wanted):
    """{va: [("word", va) or ("pair", lui va, low va)]} for the wanted addresses. A lui whose register serves any other
    instruction before it is rewritten raises, unless every use is for the same address."""
    out = {va: [] for va in wanted}
    for off in range(FILE_OFFSET, FILE_OFFSET + SEGMENT, 4):
        va = struct.unpack_from("<I", elf, off)[0]
        if va in out:
            out[va].append(("word", off - FILE_OFFSET + BASE))
    for low, high, _name, _unit in dwarf1.functions(elf):
        lui = {}  # register: (lui va, immediate)
        for pc in range(low, high, 4):
            w = struct.unpack_from("<I", elf, file_offset(pc))[0]
            op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
            if op == 0x0F:
                lui[rt] = (pc, imm)
            elif op in (0x09, 0x19) and rs in lui:
                at, high_half = lui[rs]
                va = ((high_half << 16) + imm - ((imm & 0x8000) << 1)) & 0xFFFFFFFF
                if va in out:
                    out[va].append(("pair", at, pc))
                if rt == rs:
                    del lui[rs]
    return out


def shared_lui(sites):
    """lui addresses that serve two different strings: those can't be split."""
    owner, bad = {}, set()
    for va, refs in sites.items():
        for ref in refs:
            if ref[0] == "pair" and owner.setdefault(ref[1], va) != va:
                bad.add(ref[1])
    return bad


def _assemble(elf, long_texts):
    with tempfile.TemporaryDirectory() as tmp:
        src, dst, sym = (Path(tmp) / n for n in ("in.elf", "out.elf", "engine.sym"))
        src.write_bytes(elf)
        run = subprocess.run([str(ARMIPS), str(ASM), "-strequ", "INPUT", src.as_posix(), "-strequ", "OUTPUT",
                              dst.as_posix(), "-equ", "CAVE_CODE", hex(CAVE[0]), "-equ", "CAVE_END", hex(CAVE[1]),
                              "-equ", "LONG_TEXTS", str(max(1, long_texts)), "-sym2", str(sym)],
                             capture_output=True, text=True)
        if run.returncode:
            raise RuntimeError("armips: " + run.stdout + run.stderr)
        symbols = {}
        for line in sym.read_text().splitlines():
            parts = line.split()
            if len(parts) == 2:
                symbols[parts[1].split(",")[0].lower()] = int(parts[0], 16)
        return bytearray(dst.read_bytes()), symbols


def asm_writes(elf):
    """[(start va, end va)] of every byte asm/engine.asm writes, in order: assembled over a file of zeros and one of
    0xFF, the written bytes are the ones that come out the same."""
    zeros, _ = _assemble(bytes(len(elf)), 0)
    ones, _ = _assemble(b"\xff" * len(elf), 0)
    out = []
    for at, (a, b) in enumerate(zip(zeros, ones)):
        if a == b:
            va = at - FILE_OFFSET + BASE
            if out and out[-1][1] == va:
                out[-1][1] = va + 1
            else:
                out.append([va, va + 1])
    return [(low, high) for low, high in out]


def symbols(elf):
    """{label in asm/engine.asm, lower case: va}."""
    return _assemble(elf, 0)[1]


def patch(elf, moved=None, long_texts=()):
    """The patched executable. moved: {va: encoded string} for strings longer than their slot; every reference is
    redirected. long_texts: encoded strings for #T[0], #T[1], ..."""
    moved = moved or {}
    fnt = font.Font(elf)
    out, symbols = _assemble(frames.grow(elf, dwarf1.functions(elf)), len(long_texts))
    free = symbols["cavefree"]

    def store(data, align=8):
        nonlocal free
        free = (free + align - 1) & -align
        at, free = free, free + len(data)
        if free > CAVE[1]:
            raise ValueError("the free space in the font is full")
        out[file_offset(at):file_offset(at) + len(data)] = data
        return at

    glyphs = new_glyphs(fnt)
    table = width_table(fnt, glyphs)
    at = file_offset(symbols["charwidth"])
    out[at:at + 256] = table

    struct.pack_into("<H", out, fnt.pos + 4, next(i for i, r in enumerate(fnt.ranges) if r[0] >= FIRST_FREED_CODE))
    bitmaps_va = font.FONT_VA + fnt.bitmaps
    for ch, (width, rows) in glyphs.items():
        data = pack(rows, width)
        struct.pack_into("<BBHI", out, fnt.pos + fnt.info + fnt.index(EXTRA.get(ch, ord(ch) & 0xFF)) * 8,
                         width, len(rows), len(data), store(data) - bitmaps_va)
    for code in UNDRAWN:
        out[file_offset(DRAW_FLAGS) + code] = 0

    low, high = map(file_offset, PADDED_NUMBERS)
    pos = low
    while pos < high:
        end = out.index(b"\0", pos)
        if out[pos:end].endswith(b"%d"):
            pad = len(out[pos:end]) - len(out[pos:end].lstrip(b" "))
            out[pos:pos + pad] = bytes([FIGURE_SPACE]) * pad
        pos = end + 1

    at = file_offset(symbols["namekeys"])
    out[at:at + 60] = encode("".join(KEYS))
    out[file_offset(KEY_POPUPS):file_offset(KEY_POPUPS) + 60] = bytes(60)
    for i, keys in enumerate(KEYS):
        caps = "".join(KEY_CAPS.get(k, chr(ord(k) + 0xFEE0)) for k in keys).encode("cp932")
        at = file_offset(KEY_STRINGS) + i * 11
        out[at:at + 11] = caps + b"\0"

    for i, text in enumerate(long_texts):
        struct.pack_into("<I", out, file_offset(symbols["longtext"]) + i * 4, store(text + b"\0", 1))

    sites = reference_sites(elf, moved)
    shared = shared_lui(reference_sites(elf, _all_targets(elf, sites))) if moved else set()
    for va, raw in moved.items():
        if not sites[va]:
            raise ValueError(f"{va:x}: no reference to redirect, so this string can't be moved")
        new = store(raw + b"\0")
        for ref in sites[va]:
            if ref[0] == "word":
                struct.pack_into("<I", out, file_offset(ref[1]), new)
                continue
            if ref[1] in shared:
                raise ValueError(f"{va:x}: the lui at {ref[1]:x} also serves another address")
            struct.pack_into("<H", out, file_offset(ref[1]), (new + 0x8000) >> 16 & 0xFFFF)
            struct.pack_into("<H", out, file_offset(ref[2]), new & 0xFFFF)
    return bytes(out), {"free": CAVE[1] - free, **symbols}


def _all_targets(elf, sites):
    """Every address reached through a lui that one of the sites uses."""
    luis = {ref[1] for refs in sites.values() for ref in refs if ref[0] == "pair"}
    out = set(sites)
    for low, high, _name, _unit in dwarf1.functions(elf):
        lui = {}
        for pc in range(low, high, 4):
            w = struct.unpack_from("<I", elf, file_offset(pc))[0]
            op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
            if op == 0x0F:
                lui[rt] = (pc, imm)
            elif op in (0x09, 0x19) and rs in lui:
                if lui[rs][0] in luis:
                    out.add(((lui[rs][1] << 16) + imm - ((imm & 0x8000) << 1)) & 0xFFFFFFFF)
                if rt == rs:
                    del lui[rs]
    return out
