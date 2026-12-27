# Text engine

Code: `asm/engine.asm` (hooks), `tools/engine.py` (widths, glyphs, moved strings), `tools/marker.py` (marker build).
Addresses are va; file offset = va - 0xfff80. `python -X utf8 tools/fdis.py work/disc/SLPM_550.65 NAME` disassembles.

## Booting an edited executable (**verified** by build variants)

PCSX2's GameIndex patches this game only for the original CRC (938DF440): `initMedia` aligns its IOP command buffer
below its own stack frame, and the data is corrupted unless the EE cache is emulated. Any edited executable loses that
patch and hangs on black. `asm/engine.asm` gives `initMedia` a static 64-byte aligned `MediaBuffer` at 0x131a60 instead.

## Drawing

- `MkFontPrint` 0x1e5cf0 (a0 window name, a1 text, f12 speed, f13 scale) draws every text. Callers: `AD_WindowProc`
  0x177f84, `AD_WinTxtSetEnd` 0x17828c and the memory card functions `mcs*`.
- Double-byte characters advance 25 pixels, single-byte ones by the glyph's own width (table in half pixels, ours).
  English is one-byte: ASCII plus the codes in `engine.EXTRA` (curly quotes, dash, é, and `#` on 0xA7).
- `#` starts a code only before a letter; `engine.encode` sends a real `#` as 0xA7. The font had ¥ on `\` and nothing
  on `` ` ``: both have new glyphs.
- Draw-flag table 0x229ce0: 0xFF = advance without drawing.
- **Advances are rounded per character** (**verified**, `engine.advance`): a one-byte glyph moves the pen
  `trunc(half_width * scale * 0.5 + 0.5)` pixels, a two-byte one `trunc(25 * scale)`. A width check that adds
  fractions first undercounts. The space is 14 half pixels (15 drew as 8 px and pushed 223 rows past 560).
- The scale: window factor (1.0; op_game .949, op_skip .899, memory card frame 1.25) times the string's `#Scale`.
  `textlog` runs write it to `drawscale.tsv`; `docs/boxes.tsv` has it as `scale=` per group.
- Full player names (two names of up to 100 px) don't fit most windows: `FitName` (asm) measures them and, only when
  too wide, prints them at a smaller `#Scale`, setting the window's scale back behind (line pitch follows the scale).
  Budgets: 155 px before "LV" (status), 182 px beside the HP column (item use), affinity and Stonehenge.
- `#T[n]` (ours) prints long text n, for strings that don't fit their field.
- Font windows: 0x13d0560, 64 entries of 0x118 bytes: u16 used, name +2, x +0x2c, y +0x30, text x +0x34, text y +0x38,
  w +0x40, h +0x44 (floats). `TEXTLOG=1` in `warp.lua` logs them.
- AD windows: 0x12f2ce0, 0x40c bytes each: name +1, text +0x15 (about 800 bytes), speed +0x348, scale +0x34c.
  `AD_WinMake` 0x178fc0, `AD_WinTxtSet` 0x178350, `AD_WinTxtPlus` 0x1782e0, `AD_WinTxtSetEnd` 0x1781d0.

## Limits

| Text | Limit |
|---|---|
| dialogue line | 95 bytes (was 45), 560 pixels, 3 lines (`STCM2_maintxt_print` 0x2199f0) |
| speaker | 23 bytes |
| choice | 54 bytes, 560 pixels |
| place | 43 bytes; a map point's record holds 20 (`MapBaseSet`), so `textio` writes a longer name as `#T[n]` and `DisplayLength` follows it |
| location card name | centred by `MapPointSelectWinMake` (0x1a1d30): offset 75 px less half the drawn width, `#Scale[0.x]` included; the original picked it from the byte length |
| player name | 10 bytes and 100 pixels (`AD_TextInputProc` 0x1cd850, buffer 0x130e8e2) |
| map menu entries | 31 bytes: `char[5][32]` at 0x226ef0, indexed |
| 力 魔 防 運 labels | 19 bytes with `#Scale[0.85]`: copied into 20-byte buffers |
| はずす | 39 bytes: copied into a 40-byte buffer |

The last three rows are in `textio.ELF_FIXED`. `extract.py --verify` scans the code for strings that are copied with
fixed-size loads and fails on one that isn't listed: a longer or moved string there shows garbage after its text.
Every other executable string moves to free space when it outgrows its slot (`engine.patch`).

## Text on the stack

Menu lists, battle messages, descriptions and names are put together with `sprintf` (0x129768) and `strcat` (0x129968)
in stack buffers of 16 to 200 bytes, sized for Japanese. A longer English list overwrites the return address: on the
first marker build, opening a battle skill list with six skills killed the game (`SkillWinMake`, 80 bytes).
`tools/frames.py` widens the frames of the 56 functions in its `GROW` table right behind the buffer and moves everything
stored above it. The build stops on any use of the stack pointer that it doesn't know. `tests/test_frames.py` checks
that nothing else changes.

Texts that also pass through fixed fields in global memory have a `bytes=` limit in `docs/boxes.tsv`, which
`tools/textboxes.py` enforces and the `--fill 2` build fills up. `tools/debug/stress.json` opens the lists, menus and
battle windows on that build: every look must reach its last frame.

## Boxes

`docs/boxes.tsv` has the pixels per line of every text group, `tools/textboxes.py` maps entries to groups and is the
width gate. A window's pixels are its room on screen divided by the scale it draws with. Several boxes already
overflow slightly in Japanese; the `over=` counts keep that known.

The windows as logged (x y w h, text x, scale):

| Window | Geometry | Shows |
|---|---|---|
| mainwin | -4 312 648 120, tx 44 | dialogue |
| speaker | 23 273, tx 20 | speaker; the frame follows the text |
| select# | -26 y 692 41, tx 26 | choices |
| save# | 46 y 588 154, tx 40 | backlog; window factor 0.9375 (ours, 0x1341a8): 540 px to its frame, not the story's 560 |
| check, win# | 166 141 309 78 / 155 227 150 34 | yes/no question: each caller of AD_CheckWinMake (0x1606d0) gives the frame's width, the text has 34 less |
| op_main, op_info | 38 30 296 192 / 20 376 600 48 | options, help line |
| op_game, op_skip, op_sound | 93 71 454 263 (.949) / 160 42 460 321 (.899) / 79 81 406 186 | option pages |
| mapmenu_win, map_pointname, map_selectname | 80 140 140 170 / 5 17 250 37 / 72 175 180 70 | map |
| mapys_win, sta_yesno_win | 200 245 300 40 (.8) | map questions |
| btl_log | 185 258 440 45, tx 15 | battle messages |
| btlsub_iwin, btlsub_swin, uniwin | 290 69 220 222 (.9) | battle lists |
| btlsub_win_i | 290 240 320 80 (.8) | their descriptions |
| escape_win, escape_yes, escape_no | 215 122 210 37 / 160 and 360 162 120 37 | escape |
| result_win, result_iwin | 290 60 300 70 / 180 203 300 175 (.9) | battle result |
| stasub_iwin, stasub_viwin | 295 102 210 296 (.9; .8 when empty) | item lists |
| item_infowin, vitem_infowin | 320 x 80 (.8) | item descriptions |
| shop_topwin, shop_top2win, shop_leftupwin | 75 105 250 190 / 300 100 300 190 / 50 55 300 190 (.9) | shop |
| sta_name_win, sta_pon_win | w 200 (.85 for the weapon) | name and weapon, "LV" on the right |
| sta_ainfo_win, sta_cinfo_win | 400 x 200 (.8) | affinity text |
| st_titlewin, st_karmamwin, st_yswin, st_getwin | -12 27 200 40 / 60 305 400 90 / 215 165 300 90 / 245 175 300 90 | Stonehenge |
| _MCS_MESSAGE_WINDOW, _MCS_FRAME_WINDOW#, _MCS_HEADER_WINDOW# | 37 330 (.76) / 225 y (.76) / (.70) | memory card |

Memory card titles (`_MCS_FRAME_WINDOW#`) are set to scale .76 but draw at 0.94, from x = 342 - 3 x bytes (so centred
only roughly) up to the frame at 576.

Empty skill slots in STATUS print skill number -1: 126 bytes before the skill table (0x130c910), inside the eighth and
last row of the choice menu buffer (60 bytes a row). Only the debug menus (101, 124) have more than six choices, so stray
text there is a debug-warp artefact, not a bug.

## Texts nobody saw on screen

- `Mode_ResultInit` 好感度 (0x332f30) names mode 7. Only `AD_AdvSubProc` 0x208864 starts that mode, in story sub-state 4,
  which needs `AD_BackLogModeProc` to return 4; it returns 0, 1 or 3 only.
- `STCM2_cglib_movie_set` (0x336780) is script opcode 0x5d, which no script uses.
- The boss names at 0x32bf30-0x32bfc0 are compared with the enemy's name, never drawn.
- `AD_CgOpt*` (0x3339a0-0x333bc0) are the settings of an older album, `AD_CgLibMain` 0x1fcf20. The album on the title menu
  is `CgMainProc`; a Lua hook on `AD_CgLibMainProc` never fired in it. Only three places start the old one, none reachable:
  `Mode_EndProc` 0x1f97cc wants 0x342fbc = 2, which only `AD_CgLib*` passes to `AD_AdvPartStartProc`; `adv_mainmenu` 0x204adc
  wants its state (0x342d56) 8, which nothing sets; `AD_AdvSubProc` 0x209ff8 is sub-state 16, set only by sub-state 17, which
  nothing sets.
- The emotion texts (0x32d598-0x32d5c8), 時間切れ (0x32d678) and → (0x32d690) are lines of the backlog.

They are translated anyway, in the narrowest box of their kind. `McWriteIconSysFile` 0x334000 is the save's name in the console's browser: it needs full-width
Shift-JIS. Not extracted: `SCRIPT/55` and `SUB` 58, 72, 102, 103 (placeholder tables, `textio.UNUSED_TABLES`).
Script opcodes that no script uses: 0xd9, 0xea, 0x5d, 0x1dc-0x1de, 0x1f1, 0x1f2.
