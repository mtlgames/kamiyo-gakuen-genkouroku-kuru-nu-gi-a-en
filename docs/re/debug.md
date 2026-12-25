# Debug tool: warps, scene list, string viewer

`tools/debug/warp.lua` (PCSX2 QA fork) reaches any scene from a cold boot; `tools/debug/scenes.tsv` lists them.
All findings below are **verified** by the scene run (`work/states/*.png` proof shots) unless marked otherwise.

```
S=$(python tools/skill.py); ISO="rom/Kamiyo Gakuen Genkouroku - Kuru Nu Gi A (Japan).iso"
python -X utf8 $S/scripts/scene_states.py regen tools/debug/scenes.tsv --rom "$ISO" --warp tools/debug/warp.lua --out work/states --jobs 6
python -X utf8 $S/scripts/emu.py "$ISO" --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='shop'" --frames 5200
```

## The game's own debug menu

`SCRIPT.UNI` id 101 is still complete: scenario start, chapter select, map debug (id 124), battle debug (label
`sure1_1`), system debug (id 102, starts at name entry), マレブランケ (id 125). The retail game never calls it.

| Chapter | File | Chapter | File |
|---|---|---|---|
| 1-1 .. 2-2 | 103-106 | 8-1, 8-2 (3 versions), 8-3 | 114, 115/128/129, 116 |
| 3-1, 3-2, 4-1 | 107, 127 (`sure46`), 108 | 9-1, 10-1, 11-1 | 117-119 |
| 5-1 .. 7-2 | 109-113 | endings, after-ending, system scenario | 120-123 |

126 and 130 are not in the debug menu (event files). Ending movies: 120 `sure20`/`sure21`, 122 `sure19`,
126 `sure54` (opcode 0x63, movie name strings `g_e`, `t_e`, `t_e2`, `g_e2`).

## How the warp works

NEW GAME runs `AD_AdvPartStartProc` (0x1420e0), which reads the start file (u16) and label string from the globals
`STCM2_start_stcm` sets (0x342f94) or `STCM2_prologue_stcm` sets (0x342fa0). warp.lua overwrites both at that
function's entry, so `file:label` starts anywhere. Labels fit 9 bytes there.

- Arrival proof: `scenes.tsv` names a function (per-frame screen proc or a one-off) that must have run.
- Random map encounters: byte 0x13091d6 (`BtlSwitchSet`); warp.lua clears it on map scenes.
- The 吃吃 shop is the walk left, down, down, left from 科学通り in the morning map (map debug choice 1).
- Emulator runs are not frame-identical between runs (encounters differ), so routes wait generously.

## Engine facts found here

- STCM2 opcode handlers: pointer table at va 0x3272f0, index = opcode (0x64 init script list, 0x65 start, 0x66
  thread change, 0x67 file change, 0x68 prologue, 0x63 movie play, 0xd2 dialogue line).
- `STCM2_maintxt_print` (0x2199f0) takes its string pointer from 0x13c04d0, copies it into the text window struct at
  *0x417614, and raises a developer error if it is 46 bytes or longer (**disasm only**; matters for phase 5).

## String viewer

`--var VIEW="path"` replaces each dialogue line the game prints with the next line of the file, so any string shows
in the game's own box; `SHOWN id frame` goes to log.txt. Make the file with
`python -X utf8 tools/stcm2.py work/uni/SCRIPT/00104.bin --strings > work/view.tsv` and run a chapter scene with
`--mash 40 --mash-key circle`. Choices, place names and table strings are not covered; the marker build (phase 5)
shows them where they belong. Single-byte ASCII draws in the dialogue box as is, with wide letter spacing
(**verified** on the first disclaimer screen): a starting point for the phase 5 font work.

Chapters 3-2, 6-2, 7-2 and file 126 open on the town map, not on dialogue: their scenes prove the map, and the
text is reached by walking to a point.

## Not covered

- Game over has no screen of its own (**verified**: a lost fight prints 全滅した！ in the battle window and returns to
  the title); `battle_result` without the stat poke reaches it some runs.
- Party records: 12 x 0x14c bytes at 0x1308140: HP +0xe, MP +0x10, stats +0x12..+0x18, max HP +0x28, max MP +0x2a
  (`StaPlayerDataRecover`). `--var GOD=1` sets the hero's to 999 (must be set before a fight starts).
- CONTINUE with a real save: `save_slots` shows the slot list; a save fixture can be taken from that run's card.
