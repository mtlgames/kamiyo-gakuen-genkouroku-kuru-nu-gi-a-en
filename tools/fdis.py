"""Disassemble a function of the game's executable by name, with call targets named.

usage: python -X utf8 tools/fdis.py ELF NAME [NAME...]
Needs capstone. R5900-only instructions come out as `.word`.
"""
import struct
import sys

import capstone

import dwarf1

BASE, FILE_OFFSET = 0x100000, 0x80


def main(argv):
    with open(argv[0], "rb") as f:
        data = f.read()
    funcs = dwarf1.functions(data)
    names = {low: name for low, _high, name, _unit in funcs}
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS64 | capstone.CS_MODE_LITTLE_ENDIAN)
    for low, high, name, _unit in funcs:
        if name not in argv[1:]:
            continue
        print(f"== {name} {low:08x}-{high:08x}")
        for pc in range(low, high, 4):
            word, = struct.unpack_from("<I", data, pc - BASE + FILE_OFFSET)
            ins = next(md.disasm(struct.pack("<I", word), pc), None)
            text = f"{ins.mnemonic} {ins.op_str}" if ins else f".word {word:#010x}"
            if word >> 26 in (2, 3):
                text += f"  ; {names.get((word & 0x3FFFFFF) << 2, '?')}"
            print(f"{pc:08x}  {text}")


if __name__ == "__main__":
    main(sys.argv[1:])
