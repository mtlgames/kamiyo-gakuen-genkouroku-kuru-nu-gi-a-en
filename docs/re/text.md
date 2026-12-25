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
data blocks (u32 type, u32 words, u32 1, u32 byte length, words*4 bytes). A string block is type 0, words =
len//4 + 1, NUL-padded. **Verified**: walking by length ends exactly at `EXPORT_DATA` in every STCM2 file.

Offsets are absolute in the file. The only ones are (**verified** across all 37 files; `stcm2.build` moves them and
`tools/extract.py --verify` checks the code structure is unchanged with longer strings): call targets (opcode when
is_call=1), label params `(0xffffff41, offset, 0xff000000)`, data params (first word points at a block of its own
instruction), export entry offsets and the header's export offset. Small param values point into `GLOBAL_DATA`, which
is before the code and never moves. Block contents that look like offsets are numbers.

A text box is a run of 1-3 `0xd2` instructions closed by `0xd3`; no jump lands inside one (**verified**), so the
inserter may add or remove lines. A `0xd2` with no data block prints a string variable (37 cases, after op 0xbc).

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

## Fixed-record tables (**verified**: round trip)

`SCRIPT.UNI` 50-56 (party, skills, items, enemies, ujat charms, key items, combo attacks; 57 has no text) and `SUB.UNI`
58, 72, 102, 103 (character, album file and calendar-voice entries): u32 count, u32 header size (8), records of a fixed
stride; each text field has a fixed width, NUL-terminated and padded with 0xFF. Strides and fields: `textio.TABLES`.
English is limited to width - 1 bytes unless the engine is changed.

## Pointers and free space in the executable

Strings are reached two ways (**verified** on samples with `disasm.py`-style scans): pointer words in data tables, and
`lui` + `addiu` pairs in code. A moved string needs every reference patched. The one loaded segment is file 0x80,
va 0x100000, file size 0x237400, memory size 0x1b67580, so there is no room to append after it (BSS follows). Zero runs
of 6,996 bytes at va 0x223054 and 2,656 at 0x222568 are **candidates** only; trap-fill before use. STCM2 files and UNI2
archives can be rebuilt at any size.

## Executable strings

751 Japanese strings, mostly at va `0x329f00-0x337400`, plus name arrays at `0x226f10` and the name entry palette at
`0x227ab0-0x229500`. `tools/exe_strings.tsv` is the reviewed list (class by the referring function and the call the
string is passed to); `--verify` fails when the scan and the list differ. `ui` and `cmp` go into `script/exe.json`.

- **`cmp` (verified by disassembly):** `BtlDataInit` and `BtlSetBg` `strcmp` the enemy's name against boss names
  (battle BGM and background), and `MapPointSelectWinMake` compares map point names. Their English must be the same as
  in the table (`SCRIPT/53`) or the place name.
- **`namepal`:** the name entry screen's kana palette. Engine work (phase 5): an English keyboard.
- Slot size is the string plus its padding (8-byte aligned). Longer English needs relocation (not written yet:
  patch the data pointer or the `lui`/`addiu` pair).

## Entries (`script/`, written by `tools/extract.py`)

`scenario/NNN.json` (one box per entry, lines joined with `\n`; choices, titles; id = `file:offset`), `names.json`
(speaker, place, default name and label strings, once each), `tables.json`, `exe.json`. `textio.insert` puts `en`
(else `jp`) back.
