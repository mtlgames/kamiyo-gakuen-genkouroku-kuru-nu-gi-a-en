"""Function names and addresses from the DWARF 1 `.debug` section the game's executable still carries.

usage: python -X utf8 tools/dwarf1.py ELF [REGEX]      # "start end name source_file", filtered by name or file
"""
import re
import struct
import sys

FUNCTION_TAGS = (0x0006, 0x0014)  # global_subroutine, subroutine
FIXED = {1: 4, 2: 4, 5: 2, 6: 4, 7: 8}  # addr, ref, data2, data4, data8


def debug_section(data):
    shoff, = struct.unpack_from("<I", data, 0x20)
    count, names = struct.unpack_from("<HH", data, 0x30)
    headers = [struct.unpack_from("<10I", data, shoff + i * 40) for i in range(count)]
    strings = headers[names][4]
    for h in headers:
        if data[strings + h[0]:].split(b"\0", 1)[0] == b".debug":
            return data[h[4]:h[4] + h[5]]
    raise ValueError("no .debug section")


def functions(data):
    """[(low_pc, high_pc, name, compile_unit)] sorted by address."""
    d = debug_section(data)
    out, unit, pos = [], "", 0
    while pos + 4 <= len(d):
        length, = struct.unpack_from("<I", d, pos)
        if length < 8:  # null entry
            pos += max(length, 4)
            continue
        tag, = struct.unpack_from("<H", d, pos + 4)
        p, end, attrs = pos + 6, pos + length, {}
        while p + 2 <= end:
            attr, = struct.unpack_from("<H", d, p)
            p += 2
            form = attr & 0xF
            if form in FIXED:
                size = FIXED[form]
                value = int.from_bytes(d[p:p + size], "little")
            elif form in (3, 4):  # block2, block4
                head = 2 if form == 3 else 4
                size = head + int.from_bytes(d[p:p + head], "little")
                value = None
            elif form == 8:  # string
                raw = d[p:d.index(b"\0", p)]
                size = len(raw) + 1
                value = raw.decode("cp932", "replace")
            else:
                break
            attrs[attr] = value
            p += size
        if tag == 0x0011:  # compile_unit
            unit = attrs.get(0x0038, "")
        elif tag in FUNCTION_TAGS and 0x0111 in attrs:
            out.append((attrs[0x0111], attrs.get(0x0121, 0), attrs.get(0x0038, "?"), unit))
        pos = end
    return sorted(out)


def main(argv):
    with open(argv[0], "rb") as f:
        funcs = functions(f.read())
    pattern = re.compile(argv[1] if len(argv) > 1 else "", re.IGNORECASE)
    for low, high, name, unit in funcs:
        if pattern.search(name) or pattern.search(unit):
            print(f"{low:08x} {high:08x} {name}  {unit}")


if __name__ == "__main__":
    main(sys.argv[1:])
