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

## Free space and growth

About 196 MB of padding files (`DUMMY.DAT`, `ZERO_D~*.DAT`) and no size limit short of DVD-5. The ELF opens archives by
path (`cdrom0:\UNION\SCRIPT.UNI`) and holds no u32 copy of the SCRIPT, BACK, SYSTEM, ETC or OP.PSS start sectors
(**verified** by search), so a grown archive can likely move. Whether it reads ISO9660 or UDF is open (phase 3).
