"""frames.py: more room for the texts that the game puts together on the stack.

Menu lists, battle messages, descriptions and names are built with sprintf and strcat in buffers of 32 to 200 bytes,
sized for two-byte Japanese: a full English list runs over the caller's registers and the game dies. grow() widens the
frame of each function in GROW right behind the buffer and moves everything stored above it.
docs/re/engine.md, section "Text on the stack"."""
import struct

BASE = 0xFFF80  # file offset = va - BASE

# {function: (name, bytes added, offsets where a text buffer ends)}
NAMES_6, NAMES_8, INFO, LOG, DESC, NAME, PARTY = 0x100, 0x80, 0x100, 0x60, 0x60, 0x40, 0x100
GROW = {
    # six names in a battle window (80 bytes)
    0x1B2720: ("SkillWinMake", NAMES_6, (0x100,)), 0x1B2470: ("SkillWinUpdate", NAMES_6, (0x60,)),
    0x1946F0: ("UniWinMake", NAMES_6, (0x110,)), 0x1944D0: ("UniWinUpdate", NAMES_6, (0xC0,)),
    0x19CFC0: ("ItemWinMake", NAMES_6, (0x170,)), 0x19CD30: ("ItemWinUpdate", NAMES_6, (0xD0,)),
    # eight names in a menu or shop (200 bytes)
    0x1997D0: ("VItemStaWinMake", NAMES_8, (0x290,)), 0x1995D0: ("VItemStaWinUpdate", NAMES_8, (0x200,)),
    0x19A5A0: ("ItemStaWinMake", NAMES_8, (0x280,)), 0x199FF0: ("ItemStaWinUpdate", NAMES_8, (0x260,)),
    0x19A340: ("ItemStaWinUpdate", NAMES_8, (0x1E0,)),
    0x19AE50: ("ItemShopSellWinMake", NAMES_8, (0x270,)), 0x19A9E0: ("ItemShopSellWinUpdate", NAMES_8, (0x2B0,)),
    0x19B770: ("AcceShopSellWinMake", NAMES_8, (0x270,)), 0x19B380: ("AcceShopSellWinUpdate", NAMES_8, (0x2A0,)),
    0x19BFF0: ("AcceShopWinMake", NAMES_8, (0x340,)), 0x19BC30: ("AcceShopWinUpdate", NAMES_8, (0x360,)),
    0x19C870: ("ItemShopWinMake", NAMES_8, (0x2B0,)), 0x19C490: ("ItemShopWinUpdate", NAMES_8, (0x260,)),
    0x1C3350: ("StaEquipWinMake", NAMES_8, (0x270,)), 0x1C2F80: ("StaEquipWinUpdate", NAMES_8, (0x1D0,)),
    0x1913F0: ("BtlResultItemMake", NAMES_8, (0x260,)), 0x1CCB90: ("StoneSkillMainWinMake", NAMES_8, (0x250,)),
    # five lines about a character (200 bytes)
    0x1C2680: ("StaAffInfoWinMake", INFO, (0x190,)), 0x1C2390: ("StaAffInfoWinUpdate", INFO, (0xE0,)),
    0x1C2B50: ("StaCharaInfoWinMake", INFO, (0x180,)), 0x1C2AB0: ("StaCharaInfoWinUpdate", INFO, (0xE0,)),
    # battle messages (64 or 100 bytes)
    0x1848D0: ("BtlEnemyAction", LOG, (0x220,)), 0x185C50: ("BtlPlayerAction", LOG, (0x230,)),
    0x185A90: ("BtlStatusCheck", LOG, (0xB0,)), 0x179860: ("BtlModeProc", LOG, (0xA0,)),
    0x193060: ("UniActionProc", LOG, (0xD0,)), 0x1977E0: ("ItemActionProc", LOG, (0x90,)),
    0x198210: ("ItemActionProc", LOG, (0x80,)), 0x1B05A0: ("SkillActionProc", LOG, (0xF0,)),
    0x1B1390: ("SkillActionProc", LOG, (0xC0,)), 0x198950: ("ItemStaAction", LOG, (0xA0,)),
    # descriptions (64 or 100 bytes)
    0x1993B0: ("VItemInfoWinMake", DESC, (0x120,)), 0x199230: ("VItemInfoWinUpdate", DESC, (0x70,)),
    0x199CB0: ("ItemInfoWinMake", DESC, (0x120,)), 0x199B00: ("ItemInfoWinUpdate", DESC, (0x80,)),
    0x199B90: ("ItemInfoWinTxtUpdate", DESC, (0x50,)),
    0x1B2180: ("SkillInfoWinMake", DESC, (0xF0,)), 0x1B2100: ("SkillInfoWinUpdate", DESC, (0x50,)),
    # one name with its #Scale code (16 or 32 bytes), yes/no questions, the party in the item menu
    0x1C46E0: ("StaWeaponWinMake", NAME, (0xD0,)), 0x1C45B0: ("StaWeaponWinUpdate", NAME, (0xD0,)),
    0x1C4A40: ("StaNameWinMake", NAME, (0xC0,)), 0x1C48A0: ("StaNameWinUpdate", NAME, (0xC0,)),
    0x1C4C40: ("StaNameStaWinMake", NAME, (0xD0,)),
    0x1C7210: ("StaPlayerNameWinMake", NAME, (0x100,)), 0x1C6D90: ("StaPlayerNameWinUpdate", NAME, (0xD0,)),
    0x1C5790: ("StaSkillNameWinMake", NAME, (0x100,)), 0x1C52A0: ("StaSkillNameWinUpdate", NAME, (0x120,)),
    0x1C17D0: ("StaYesnoWinMake", NAME, (0x110,)),
    # six names with the #Scale codes FitName adds to the wide ones
    0x1C20E0: ("StaItemUseWinMake", PARTY, (0x1B0,)), 0x1C1F30: ("StaItemUseWinUpdate", PARTY, (0x1C0,)),
}
SP = 29
LOADS_AND_STORES = {*range(0x1A, 0x1C), 0x1E, 0x1F, *range(0x20, 0x2F), 0x31, 0x35, 0x36, 0x37, 0x39, 0x3D, 0x3E, 0x3F}


def moved(offset, ends, extra):
    return offset + extra * sum(end <= offset for end in ends)


def new_word(word, frame, extra, ends):
    """The instruction for the larger frame. Every use of the stack pointer must be one this knows."""
    op, rs, rt, imm = word >> 26, word >> 21 & 31, word >> 16 & 31, word & 0xFFFF
    offset = imm - ((imm & 0x8000) << 1)
    if op in LOADS_AND_STORES or op in (9, 0x19):
        if rs != SP:
            if rt == SP:
                raise ValueError(f"{word:08x} writes the stack pointer")
            return word
        if rt == SP and op in (9, 0x19):
            if abs(offset) != frame:
                raise ValueError(f"{word:08x} moves the stack pointer by {offset:#x}, not {frame:#x}")
            offset += (extra if offset > 0 else -extra) * len(ends)
        else:
            offset = moved(offset, ends, extra)
        return word & 0xFFFF0000 | offset & 0xFFFF
    if op in (0, 0x1C) and SP in (rs, rt, word >> 11 & 31):
        raise ValueError(f"{word:08x} uses the stack pointer in a way the build doesn't move")
    return word


def grow(elf, functions):
    """The executable with the frames of GROW widened. functions: dwarf1.functions(elf)."""
    out, bounds = bytearray(elf), {low: (high, name) for low, high, name, _unit in functions}
    for low, (name, extra, ends) in GROW.items():
        high, found = bounds[low]
        words = struct.unpack_from(f"<{(high - low) // 4}I", elf, low - BASE)
        frame = next(0x10000 - (w & 0xFFFF) for w in words if w >> 16 == 0x27BD and w & 0x8000)
        if found != name or extra % 16 or max(ends) > frame:
            raise ValueError(f"frames.py: {name} at {low:x} is {found}, frame {frame:#x}")
        struct.pack_into(f"<{len(words)}I", out, low - BASE,
                         *(w if indexes_below(words, i, min(ends)) else new_word(w, frame, extra, ends)
                           for i, w in enumerate(words)))
    return bytes(out)


def indexes_below(words, i, end):
    """True for `addu r, r, sp` whose next uses of r are arrays in front of the buffer: those don't move."""
    if words[i] & 0xFC1F07FF != 0x001D0021 & 0xFC1F07FF:
        return False
    reg = words[i] >> 11 & 31
    offsets = [w & 0xFFFF for w in words[i + 1:i + 4] if w >> 26 and w >> 21 & 31 == reg]
    return bool(offsets) and max(offsets) < end
