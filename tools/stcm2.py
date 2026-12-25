"""stcm2.py: walk an STCM2 script file (format: docs/re/text.md).

    python -X utf8 tools/stcm2.py FILE [--labels] [--op 0x21d3f0,...]

Prints one line per instruction: offset, export label, opcode or call target, params and string blocks."""
import argparse
import struct
import sys
from pathlib import Path

DIALOGUE = 0xd2  # STCM2_maintxt_print


def parse(d):
    """Return (exports {offset: label}, instructions [(off, is_call, opcode, params, blocks)])."""
    exp_off, count = struct.unpack_from("<II", d, 0x20)
    exports = {}
    for i in range(count):
        e = exp_off + i * 40
        name = d[e + 4:e + 36].split(b"\0")[0].decode("cp932", "replace")
        exports[struct.unpack_from("<I", d, e + 36)[0]] = name
    off = d.index(b"CODE_START_") + 12
    end = exp_off - 12
    insns = []
    while off < end:
        is_call, op, n, length = struct.unpack_from("<4I", d, off)
        if length < 16 or off + length > end + 16:
            break
        params = [struct.unpack_from("<3I", d, off + 16 + 12 * i) for i in range(n)]
        blocks = []
        p = off + 16 + 12 * n
        while p + 16 <= off + length:
            _, words, _, size = struct.unpack_from("<4I", d, p)
            blocks.append((p, d[p + 16:p + 16 + size]))
            p += 16 + words * 4
        insns.append((off, is_call, op, params, blocks))
        off += length
    return exports, insns


LABEL_PARAM = 0xffffff41  # param (LABEL_PARAM, target instruction offset, 0xff000000)


def string_block(s):
    """A data block holding the string s: u32 0, u32 words, u32 1, u32 bytes, s NUL-padded to words * 4."""
    words = len(s) // 4 + 1
    return struct.pack("<4I", 0, words, 1, words * 4) + s.ljust(words * 4, b"\0")


def blocks_of(data):
    """The instruction's data region as whole blocks, or [data] when it is not made of blocks (some ops carry
    12 zero bytes)."""
    out, p = [], 0
    while p + 16 <= len(data):
        size = 16 + struct.unpack_from("<I", data, p + 4)[0] * 4
        if p + size > len(data):
            break
        out.append(data[p:p + size])
        p += size
    return out if p == len(data) else [data]


def build(d, edits):
    """The file with strings replaced. edits: {instruction offset: [string bytes]}. For a DIALOGUE instruction the
    list is the whole text box starting there (the run of DIALOGUE instructions): instructions are added or removed to
    match its length. For any other instruction it is [the string of its first block]. Every offset (calls, label
    params, data pointers, exports) is moved with the code. build(d, {}) == d."""
    exports, insns = parse(d)
    exp_off, count = struct.unpack_from("<II", d, 0x20)
    code = insns[0][0]
    targets = set(exports)
    for _off, is_call, op, params, _blocks in insns:
        if is_call:
            targets.add(op)
        targets.update(b for a, b, _c in params if a == LABEL_PARAM)

    items = []  # [old offset or None, is_call, opcode, params, blocks]
    for off, is_call, op, params, _ in insns:
        length = struct.unpack_from("<I", d, off + 12)[0]
        start = off + 16 + 12 * len(params)
        blocks = blocks_of(d[start:off + length])
        at, positions = start, {}
        for i, b in enumerate(blocks):
            positions[at] = i
            at += len(b)
        moved = []
        for a, b, c in params:
            if start <= a < off + length:
                moved.append(["data", positions[a], b, c])  # KeyError: a pointer into the middle of a block
            else:
                moved.append(["", a, b, c])
        items.append([off, is_call, op, moved, blocks])

    index = {item[0]: i for i, item in enumerate(items)}
    for off in sorted(edits, reverse=True):  # back to front: earlier indexes stay valid
        i, lines = index[off], edits[off]
        first = items[i]
        run = 1
        if first[2] == DIALOGUE and not first[1]:
            # a DIALOGUE without blocks prints a string variable: not part of a box
            while (i + run < len(items) and items[i + run][2] == DIALOGUE and not items[i + run][1]
                   and items[i + run][4]):
                if items[i + run][0] in targets:
                    raise ValueError(f"{off:06x}: a jump lands inside this text box")
                run += 1
        elif len(lines) != 1:
            raise ValueError(f"{off:06x}: op {first[2]:x} takes one string, not {len(lines)}")
        if not lines:
            raise ValueError(f"{off:06x}: a text box needs at least one line")
        box = items[i:i + run]
        while len(box) < len(lines):
            box.append([None, *box[-1][1:]])
        box = box[:len(lines)]
        items[i:i + run] = [[o, c, op, params, [string_block(s), *blocks[1:]]]
                            for (o, c, op, params, blocks), s in zip(box, lines)]

    offmap, pos = {}, code
    for item in items:
        if item[0] is not None:
            offmap[item[0]] = pos
        pos += 16 + 12 * len(item[3]) + sum(map(len, item[4]))

    out = bytearray(d[:code])
    for _off, is_call, op, params, blocks in items:
        start = len(out) + 16 + 12 * len(params)
        out += struct.pack("<4I", is_call, offmap[op] if is_call else op, len(params),
                           16 + 12 * len(params) + sum(map(len, blocks)))
        for kind, a, b, c in params:
            if kind == "data":
                a = start + sum(map(len, blocks[:a]))
            elif a == LABEL_PARAM:
                b = offmap[b]
            out += struct.pack("<3I", a, b, c)
        for block in blocks:
            out += block
    out += d[exp_off - 12:exp_off]  # "EXPORT_DATA\0"
    struct.pack_into("<I", out, 0x20, len(out))
    for i in range(count):
        e = bytearray(d[exp_off + i * 40:exp_off + i * 40 + 40])
        struct.pack_into("<I", e, 36, offmap[struct.unpack_from("<I", e, 36)[0]])
        out += e
    tail = d[exp_off + count * 40:]
    if len(d) % 16 == 0:
        out += bytes(-len(out) % 16)
    else:
        out += tail
    return bytes(out)


def show(raw):
    s = raw.rstrip(b"\0")
    try:
        t = s.decode("cp932")
        if t and t.replace("\u3000", "").isprintable():
            return repr(t)
    except UnicodeDecodeError:
        pass
    return raw.hex()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file")
    ap.add_argument("--labels", action="store_true", help="only list export labels")
    ap.add_argument("--op", default="", help="only these opcodes (hex, comma list)")
    ap.add_argument("--strings", action="store_true", help="dialogue lines as id<TAB>cp932, for warp.lua VIEW")
    a = ap.parse_args()
    exports, insns = parse(Path(a.file).read_bytes())
    if a.strings:
        stem = int(Path(a.file).stem)
        for off, is_call, op, params, blocks in insns:
            if op == DIALOGUE and not is_call:
                for p, raw in blocks:
                    s = raw.rstrip(b"\0")
                    if s and b"\t" not in s and b"\n" not in s:
                        sys.stdout.buffer.write(f"{stem}:{off:06x}\t".encode() + s + b"\n")
        return
    if a.labels:
        for off, name in sorted(exports.items()):
            print(f"{off:06x} {name}")
        return
    ops = {int(x, 16) for x in a.op.split(",") if x}
    for off, is_call, op, params, blocks in insns:
        if off in exports:
            print(f"{exports[off]}:")
        if ops and op not in ops:
            continue
        ps = " ".join(",".join(f"{v:x}" for v in p) for p in params)
        bs = " ".join(show(b) for _, b in blocks)
        kind = "call" if is_call else "op"
        print(f"  {off:06x} {kind} {op:x} [{ps}] {bs}")


if __name__ == "__main__":
    main()
