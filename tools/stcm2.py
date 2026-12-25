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


def show(raw):
    s = raw.rstrip(b"\0")
    try:
        t = s.decode("cp932")
        if t and t.isprintable():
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
