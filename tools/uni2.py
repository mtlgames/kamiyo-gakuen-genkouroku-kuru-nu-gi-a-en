"""UNI2 archives (/UNION/*.UNI): list and unpack. Layout in docs/re/disc.md.

usage: python -X utf8 tools/uni2.py list FILE.UNI | unpack FILE.UNI OUTDIR
"""
import os
import struct
import sys

SECTOR = 0x800


def entries(data):
    """[(id, offset, size)] in TOC order; offset and size are in bytes."""
    magic, _ver, count, toc, start = struct.unpack_from("<4s4I", data)
    if magic != b"UNI2":
        raise ValueError("not a UNI2 archive")
    out = []
    for i in range(count):
        ident, sector, _sectors, size = struct.unpack_from("<4I", data, toc * SECTOR + i * 16)
        out.append((ident, (start + sector) * SECTOR, size))
    return out


def main(argv):
    with open(argv[1], "rb") as f:
        data = f.read()
    if argv[0] == "list":
        for ident, off, size in entries(data):
            print(f"{ident:5d} {off:#10x} {size:9d} {data[off:off + 16].hex(' ')}")
    elif argv[0] == "unpack":
        os.makedirs(argv[2], exist_ok=True)
        for ident, off, size in entries(data):
            with open(os.path.join(argv[2], f"{ident:05d}.bin"), "wb") as f:
                f.write(data[off:off + size])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
