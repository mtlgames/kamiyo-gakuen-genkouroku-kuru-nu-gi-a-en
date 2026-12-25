"""The PS2 DVD: an ISO9660 + UDF bridge (docs/re/disc.md). Replace files in a copy of the image.

usage: python -X utf8 tools/disc.py list ISO

Both file systems are updated, so it doesn't matter which one a reader uses. A file that still fits its sectors
stays in place; a larger one moves into the padding files (ZERO_D~*.DAT, DUMMY.DAT), which the executable never
names. The image keeps its size, so the UDF anchors and partition length stay as they are."""
import binascii
import shutil
import struct
import sys

SEC = 2048
FREE_START, FREE_END = 506465, 602300  # sectors of the four padding files, contiguous
UDF_PARTITION, UDF_ROOT_FSD = 268, 0   # partition start sector; the file set descriptor's block in it


def sectors(size):
    return (size + SEC - 1) // SEC


def _read(f, lba, size):
    f.seek(lba * SEC)
    return f.read(size)


def iso_files(f):
    """{path: (lba, size, byte position of its directory record)} from ISO9660."""
    out = {}

    def walk(lba, size, path):
        data = _read(f, lba, size)
        i = 0
        while i < size:
            n = data[i]
            if n == 0:  # records don't cross sectors
                i = (i // SEC + 1) * SEC
                continue
            rec, pos = data[i:i + n], lba * SEC + i
            i += n
            loc, length = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
            name = rec[33:33 + rec[32]]
            if name in (b"\x00", b"\x01"):
                continue
            child = path + "/" + name.decode("latin1").split(";")[0]
            if rec[25] & 2:
                walk(loc, length, child)
            else:
                out[child] = (loc, length, pos)

    root = _read(f, 16, SEC)[156:190]
    walk(struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0], "")
    return out


def udf_files(f):
    """{(lba, size): sector of the file entry} from UDF. Keyed by extent: the two name spaces differ."""
    out = {}

    def entry(block):
        data = _read(f, UDF_PARTITION + block, SEC)
        if struct.unpack_from("<H", data)[0] != 261:
            raise ValueError(f"block {block}: not a UDF file entry")
        size = struct.unpack_from("<Q", data, 56)[0]
        ea_len, ad_len = struct.unpack_from("<II", data, 168)
        ads = data[176 + ea_len:176 + ea_len + ad_len]
        if struct.unpack_from("<H", data, 34)[0] & 7 != 0:
            raise ValueError(f"block {block}: not short allocation descriptors")
        return size, [struct.unpack_from("<II", ads, i) for i in range(0, ad_len, 8)]

    def walk(block):
        size, ads = entry(block)
        data = b"".join(_read(f, UDF_PARTITION + pos, length) for length, pos in ads)[:size]
        i = 0
        while i + 38 <= len(data):  # file identifier descriptors
            chars, name_len = data[i + 18], data[i + 19]
            child = struct.unpack_from("<I", data, i + 24)[0]
            use_len = struct.unpack_from("<H", data, i + 36)[0]
            i += (38 + use_len + name_len + 3) // 4 * 4
            if chars & 8:  # parent
                continue
            if chars & 2:
                walk(child)
                continue
            child_size, child_ads = entry(child)
            if len(child_ads) != 1:
                raise ValueError(f"block {child}: {len(child_ads)} extents")
            out[(UDF_PARTITION + child_ads[0][1], child_size)] = UDF_PARTITION + child

    fsd = _read(f, UDF_PARTITION + UDF_ROOT_FSD, SEC)
    walk(struct.unpack_from("<I", fsd, 404)[0])
    return out


def _set_record(f, pos, lba, size):
    for off, value in ((2, lba), (10, size)):
        f.seek(pos + off)
        f.write(struct.pack("<I", value) + struct.pack(">I", value))


def _set_file_entry(f, sector, lba, size):
    data = bytearray(_read(f, sector, SEC))
    struct.pack_into("<QQ", data, 56, size, sectors(size))
    ea_len = struct.unpack_from("<I", data, 168)[0]
    struct.pack_into("<II", data, 176 + ea_len, size, lba - UDF_PARTITION)
    crc_len = struct.unpack_from("<H", data, 10)[0]
    struct.pack_into("<H", data, 8, binascii.crc_hqx(bytes(data[16:16 + crc_len]), 0))
    data[4] = 0
    data[4] = sum(data[:16]) & 0xFF
    f.seek(sector * SEC)
    f.write(data)


def patch(src, dst, files):
    """Copy src to dst with `files` ({ISO path: bytes}) replaced. Returns {path: new lba} for the ones moved."""
    with open(src, "rb") as f:
        iso, udf = iso_files(f), udf_files(f)
    for path, data in files.items():  # before the copy: a bad path must not leave dst half made
        if path not in iso:
            raise ValueError(f"{path}: not on the disc")
        if iso[path][:2] not in udf:
            raise ValueError(f"{path}: no UDF file entry with the same extent")
        if len(data) >= 1 << 30:
            raise ValueError(f"{path}: {len(data)} bytes is over one UDF extent")
    shutil.copyfile(src, dst)
    moved, free = {}, FREE_START
    with open(dst, "r+b") as f:
        for path in sorted(files):
            data = files[path]
            lba, size, pos = iso[path]
            new_lba, room = lba, sectors(size)
            if sectors(len(data)) > room:
                new_lba, room = free, sectors(len(data))
                free += room
                if free > FREE_END:
                    raise ValueError(f"{path}: the padding area is full ({(free - FREE_END) * SEC} bytes short)")
                moved[path] = new_lba
            f.seek(new_lba * SEC)
            f.write(data)
            if new_lba != lba or len(data) != size:  # no stale bytes after a changed file
                f.write(b"\0" * (room * SEC - len(data)))
            _set_record(f, pos, new_lba, len(data))
            _set_file_entry(f, udf[(lba, size)], new_lba, len(data))
    return moved


def read(src, path):
    with open(src, "rb") as f:
        lba, size, _ = iso_files(f)[path]
        return _read(f, lba, size)


if __name__ == "__main__":
    if sys.argv[1:2] != ["list"] or len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[2], "rb") as image:
        for name, (start, length, _) in sorted(iso_files(image).items(), key=lambda e: e[1]):
            print(f"{start:8d} {length:11d} {name}")
