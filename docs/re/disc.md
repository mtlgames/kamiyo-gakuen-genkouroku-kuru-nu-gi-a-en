# Disc and archives

PS2 DVD, single-layer ISO (SLPM-55065). **Verified** by listing and unpacking.

| Path | What |
|---|---|
| `/SLPM_550.65` | executable: MIPS ELF, `va = file offset + 0x100000 - 0x80`. Keeps its DWARF 1 `.debug` section: `tools/dwarf1.py` names 2,162 functions, `tools/fdis.py NAME` disassembles one (**verified**) |
| `/UNION/*.UNI` | UNI2 archives, `tools/uni2.py`. SCRIPT = script and game tables; SYSTEM, SUB, ETC, MEMORY, BACK, CHARA = ART2 images (some SUB files are tables); SOUND = sound |
| `/PSS/*.PSS`, `/LOGO/*.PSS` | MPEG-2 movies |
| `*.VBG` | voice, BGM, SE |
| `/ZERO_D~1..3.DAT`, `/DUMMY.DAT` | padding (**guess**, from the names: about 196 MB) |

## UNI2 (**verified**: every archive unpacks, sizes match the file headers)

Header: `"UNI2"`, u32 version 0x10000, u32 count, u32 TOC sector (1), u32 data start sector (2). TOC entries are 16
bytes: u32 id, u32 sector (from data start), u32 sector count, u32 byte size. Sectors are 0x800 bytes.

All UNI2 archives are regular (entries in id order, back to back, zero padding, TOC sectors = `ceil(count*16/2048)`),
so `uni2.pack(uni2.unpack(x)) == x` (**verified**: `tests/test_identity.py`).

## File systems (**verified**)

The disc is a UDF bridge: ISO9660 (PVD at sector 16) and UDF 1.02 (anchors at 256 and the last sector, partition
start 268, one file entry with one short extent per file). UDF names differ (`/union/script.uni`,
`ZERO_DAMMY1.DAT`), so `tools/disc.py` pairs the two by extent, and `disc.patch` updates both.

**The game reads ISO9660**: with all eight archives moved, their old sectors zeroed and the UDF entries left pointing
at them, title, status screen, chapters 1-1 and 7-1 all ran (phase 3 probe).

## Free space and growth

Sectors 506465-602299 (196 MB) are the four padding files: `ZERO_D~3/1/2.DAT` (the character '0' in CRLF lines) and
`DUMMY.DAT`. The executable never names them and holds no u32 copy of the SCRIPT, BACK, SYSTEM, ETC or OP.PSS start
sectors (**verified** by search). `disc.patch` keeps a file in place while it fits its sectors and else moves it there,
so the image keeps its size. The padding files' own directory entries are left as they were (the extents overlap).
