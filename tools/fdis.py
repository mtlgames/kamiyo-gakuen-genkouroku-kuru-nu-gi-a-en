"""Disassemble a function of the game's executable by name, with call targets named.

usage: python -X utf8 tools/fdis.py ELF NAME [NAME...]
       python -X utf8 tools/fdis.py ELF --callers NAME|hex va [...]    who calls it, with the call addresses
Needs capstone. R5900-only instructions come out as `.word`.
"""
import struct
import sys

import capstone

import dwarf1

BASE, FILE_OFFSET = 0x100000, 0x80
REGS = ["$" + r for r in ("zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 "
                          "k0 k1 gp sp fp ra").split()]


def main(argv):
    with open(argv[0], "rb") as f:
        data = f.read()
    funcs = dwarf1.functions(data)
    names = {low: name for low, _high, name, _unit in funcs}
    if argv[1] == "--callers":
        for want in argv[2:]:
            hits = {}
            for low, high, name, _unit in funcs:
                for pc in range(low, high, 4):
                    word, = struct.unpack_from("<I", data, pc - BASE + FILE_OFFSET)
                    if word >> 26 == 3 and (names.get((word & 0x3FFFFFF) << 2) == want
                                            or f"{(word & 0x3FFFFFF) << 2:x}" == want):
                        hits.setdefault(name, []).append(f"{pc:x}")
            print(f"{want}: " + (", ".join(f"{n} ({' '.join(a)})" for n, a in hits.items()) or "no direct call"))
        return
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS64 | capstone.CS_MODE_LITTLE_ENDIAN)
    for low, high, name, _unit in funcs:
        if name not in argv[1:]:
            continue
        print(f"== {name} {low:08x}-{high:08x}")
        for pc in range(low, high, 4):
            word, = struct.unpack_from("<I", data, pc - BASE + FILE_OFFSET)
            ins = next(md.disasm(struct.pack("<I", word), pc), None)
            text = f"{ins.mnemonic} {ins.op_str}" if ins else f".word {word:#010x}"
            if word >> 26 in (0x1e, 0x1f):  # R5900 lq/sq: capstone reads them as MIPS32 DSP opcodes
                imm = (word & 0xffff) - ((word & 0x8000) << 1)
                text = f"{'lq' if word >> 26 == 0x1e else 'sq'} {REGS[(word >> 16) & 31]}, {imm:#x}({REGS[(word >> 21) & 31]})"
            if word >> 26 in (2, 3):
                text += f"  ; {names.get((word & 0x3FFFFFF) << 2, '?')}"
            print(f"{pc:08x}  {text}")


if __name__ == "__main__":
    main(sys.argv[1:])
