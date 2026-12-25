# Text

## Encoding (**verified**: decodes readable dialogue)

Shift-JIS (cp932), NUL-terminated. The engine also takes single-byte ASCII (`GetWordByte` 0x1e3da0 returns 1 for
bytes outside the SJIS lead ranges; **verified** by disassembly, not yet seen on screen).

Control codes seen in text: `#n` (line break, ELF strings), `#Name[1]`..`#Name[4]` (player-entered names),
`#Scale[x]`. The list is from what the data uses; `MkFontPrint` (0x1e5cf0) handles `#` codes and was not mapped fully.

## STCM2 script files (`SCRIPT.UNI` ids 0-7 and 101-130)

Magic `STCM2` (id 5 is `STCM2L`, no Japanese: skill/effect data). Header: 0x20 bytes of magic, u32 export table
offset (just past the `EXPORT_DATA` tag), u32 export count. Then `GLOBAL_DATA`, `CODE_START_`, the instructions,
`EXPORT_DATA` and 40-byte export entries (u32, 32-byte label, u32 offset).

Instruction: u32 is_call, u32 opcode (call: target offset), u32 param count, u32 length; then 12 bytes per param; then
data blocks (u32 type 0, u32 words, u32 1, u32 byte length, bytes padded). **Verified**: walking by length ends exactly
at `EXPORT_DATA` in every STCM2 file. Offsets are absolute in the file, so a longer string means relocating data
offsets in params, call targets, jump params and export offsets (**guess** for which param types are offsets: map them
in phase 3/4 and prove with a relocation round trip).

| Opcode | Text | Count of Japanese blocks |
|---|---|---|
| 0xd2 | one dialogue line | 12,506 |
| 0xd3 | end of the text box | - |
| 0xd4 | speaker name | 5,528 |
| 0xe7 | choice / menu item | 344 |
| 0x1e6 | place name | 139 |
| 0xd8, 0x3f | chapter / scene title | 52 |
| 0x34, 0x1d8 | affection label, small name lists | 33 |

(0x20, 0x22, 0x23 carry a byte string that only looks like text.) About 188,000 Japanese characters, 159,000 in unique
strings. A box holds up to 3 lines (a few hold more); lines run to about 22 full-width characters.

## Script files

id 101 is a debug menu (`システムデバック`, with "start scenario" and "choose chapter"): the lead for the phase 2 debug
tool. 102-130 are the story. 0-7 are system scripts (6 = map, 7 = enemy entry).

## Fixed-record tables (**guess** on field layout; strings seen)

`SCRIPT.UNI` 50-57: u32 count, u32 header size (8), fixed records with NUL-terminated names and descriptions padded
with 0xFF (skills, items, enemies, ujat charms, key items, combo attacks, stats). `SUB.UNI` 58, 72, 102, 103: the same
shape (character, file and calendar-voice entries).

## Pointers and free space in the executable

Strings are reached two ways (**verified** on samples with `disasm.py`-style scans): pointer words in data tables, and
`lui` + `addiu` pairs in code. A moved string needs every reference patched. The one loaded segment is file 0x80,
va 0x100000, file size 0x237400, memory size 0x1b67580, so there is no room to append after it (BSS follows). Zero runs
of 6,996 bytes at va 0x223054 and 2,656 at 0x222568 are **candidates** only; trap-fill before use. STCM2 files and UNI2
archives can be rebuilt at any size.

## Executable strings

About 730 strings with Japanese in `0x22a000-0x237480` of the file (about 15,000 characters): memory card and save
messages, battle and skill prompts with `#Scale`/`#n`, menu labels, and many debug or developer messages that never
show. The extractor needs a reviewed list, not a blanket scan.
