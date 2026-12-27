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
  *0x417614, and raises a developer error if it is 46 bytes or longer (96 in our build, `engine.md`).

## String viewer

`--var VIEW="path"` replaces each dialogue line the game prints with the next line of the file, so any string shows
in the game's own box; `SHOWN id frame` goes to log.txt. Make the file with
`python -X utf8 tools/stcm2.py work/uni/SCRIPT/00104.bin --strings > work/view.tsv` and run a chapter scene with
`--mash 40 --mash-key circle`. Choices, place names and table strings are not covered; the marker build
(`tools/marker.py`) shows them where they belong.

Chapters 3-2, 6-2, 7-2 and file 126 open on the town map, not on dialogue: their scenes prove the map, and the
text is reached by walking to a point.

## Looking at the text of a build

- `--var TEXTLOG=1` writes `textlog.tsv`: every distinct text with its window. `python -X utf8 tools/textlog.py DIR...`
  prints the windows; `--unseen` lists the entries no run has shown, `--japanese` the texts still in Japanese.
- `python -X utf8 tools/debug/explore.py PLAN.json [NAME...]` runs many short looks at once (from the states in
  `work/marker/` or a cold boot), one contact sheet each. `tools/debug/boxes.json` is the plan behind the proof shots
  of `docs/boxes.tsv`; make the states first:
  `python -X utf8 tools/marker.py && python -X utf8 tools/debug/regen.py --rom build/marker.iso --out work/marker --jobs 10`.
- Without `SCENE`, warp.lua goes on from `--state-in`: `EXTRA` steps, `HUNT` (find a random fight), `RICH=1` (three
  members, all items, money, skills), `POINT_TYPE=4` (Stonehenge at the shop's point), `BONUS=2` (level-up window).

- **The QA tour** (`tools/tour.py`, phase 8; its header lists the commands). `tools/debug/tour.json` is the plan: an entry
  starts from a savestate (`state`), a script label (`scene`), power-on (`boot`) or a script file's boxes (`view`), then
  plays `extra` steps (`circle*200` press then wait, `-60` wait, `!` shot, `{3 ...}` repeat) and may put every string of a
  text group in one window in turn (`cycle`). `tour.py fit` compares each printed string with its window: a window
  silently drops letters that start past its width minus the text's x, so a wide `docs/boxes.tsv` limit hides a cut name.
- `tools/debug/viewer.lua` (with warp.lua): every text box and choice of a script file in order (`FROM`, `COUNT`), by
  moving the interpreter from box to box: `SCENE='103:sure1'`. It counts what the scene queued before the take-over in
  the game's own queue (0x342fc0, step 0x2c9c, current entry at 0x417614, kind byte +0x1c3: 0x0d box, 0x10 choice).
  A branch may leave its box open and jump to an end-of-box op it shares with others: the viewer borrows the next one.
- `tools/debug/album.lua` (with warp.lua, from the `album` state): all 42 pictures of the album unlocked. An entry of
  tour.json loads such an extra script with `also`.
- `tools/debug/lose.lua` (with warp.lua and `WEAK=1`): the hero's stats are 0 too, so the fight is lost whoever turns up.
- `tools/debug/pictures.lua` (with warp.lua): the picture of `BACK.UNI` numbered `PIC=307`, one a run, through the story's
  background command (op 0x13): it points the background table's rows (0x803bc0, 18 bytes) at them.
- More warp.lua variables: `CYCLE`, `CYCLE_HOLD`, `FRAME` (a question's frame), `PLAYER` (the four names), `WEAK=1` (lose the
  first fight), `ICONS={0x73,0x77}` (status icons by the hero, from a battle state). `tour.py graphics` enlarges the text of each
  redrawn picture beside the original's: signs are found by comparing the two shots, the rest is `graphics_shots.tsv`.
  Name entry is op 0x1d6 (parameter 0 hero, 1 heroine), both at the start of file 103. Its "Return to the title screen?"
  opens from the Back button: start (to OK), left, circle.

Buttons in the story: circle = next, cross = hide the window, triangle = menu, L1 = backlog, select = "Skip All", square =
"Skip Read Text" (both switch on and off; seen in `text_marks`). In battle the hexagons go right = skill, right right = item, left = team attack, right down = escape.

## Addresses

- Party record +0x30 karma (s32), +0x109 eight skills. Items: 27 x {s16 id, s16 count} at 0x13090d0; key items 15 bytes
  at 0x13091c0; money s32 0x13091d0; party order 12 x s16 at 0x130e820.
- Map points: 0x1309340, 0x2c bytes each, type at +0x24 (1 = event, 3 = 吃吃 shop, 4 = Stonehenge, 5 and 6 = other
  shops); current point u16 0x130c4c0.
- Battle state u16 0x130c6f0; `BtlResultProc2` returning 2 or 3 opens the level-up window. Story sub-menu state u16
  0x342f5c (2 backlog, 3 hidden, 6 menu, 7 options). Key table 0x416d40, 20 bytes each.
- Emotion choice: opcode 0x1e4 (`STCM2_res_system`), picked with the face buttons; script 102 label `sure2` shows it.

## Not covered

- Game over has no screen of its own (**verified**: a lost fight prints 全滅した！ in the battle window and returns to
  the title); `battle_result` without the stat poke reaches it some runs.
- Party records: 12 x 0x14c bytes at 0x1308140: HP +0xe, MP +0x10, stats +0x12..+0x18, max HP +0x28, max MP +0x2a
  (`StaPlayerDataRecover`). `--var GOD=1` sets the hero's to 999 (must be set before a fight starts).
- CONTINUE with a real save: `save_slots` shows the slot list; a save fixture can be taken from that run's card.
