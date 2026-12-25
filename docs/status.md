# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate (not started). Phase 5 passed on 2026-12-26.
- **Done:** phase 0 setup; phase 1 recon (`docs/re/`); phase 3 identity build (2026-12-26): `tools/build.py` runs every
  archive through `uni2.pack` and `tools/disc.py` (ISO9660 and UDF; grown files move into the padding area), and with
  `--identity` gives the dump's SHA-1; the game reads ISO9660 (`docs/re/disc.md`). Edits go in `build.files()`.
  Phase 2 debug tool (2026-12-26): `tools/debug/regen.py`
  reaches 54 scenes (every chapter file, menus, shop, battle, result screen, album, ending movies) from cold boot with
  states and proof shots in `work/states/`; `docs/re/debug.md` covers the warp and the string viewer. Tools:
  `tools/uni2.py` (archives), `tools/art2.py` (images), `tools/font.py`, `tools/stcm2.py` (script walker),
  `tools/dwarf1.py` and `tools/fdis.py` (the executable has debug symbols). Unpacked data goes under `work/disc/` and
  `work/uni/` (gitignored; recreate with `iso9660.py x` or by reading the ISO, then `uni2.py unpack`).
  Phase 4 extract (2026-12-26): 9,651 entries (192,309 characters) in `script/` (`docs/re/text.md`);
  `tools/textio.py` extracts and inserts; `tools/extract.py --verify` proves round trip, relocation structure and
  coverage.
  Phase 5 engine (2026-12-26, `docs/re/engine.md`): the game's own font with proportional widths, dialogue lines up to
  560 pixels, executable strings moved to free space when they grow, long texts through `#T[n]`, an English name entry
  keyboard, the boot fix that an edited executable needs, and wider stack buffers for menu text (`tools/frames.py`: long
  English lists crashed the game). `tools/marker.py` shows every string's id; all 54 scenes boot on it.
  `docs/boxes.tsv` has 51 measured boxes; `tools/textboxes.py` is the width gate.
- **Next:** phase 6. Copy the skill's `batches.py` into `tools/`, make its lint call `textboxes.problems` (pixels, lines,
  bytes and the names the code compares), write the briefs and `glossary.md`, then translate; redraw the graphics text
  beside it (`docs/re/graphics.md`: the list of what was seen in Japanese on screen). For the translators:
  - `#n` breaks lines in tables and executable strings, `\n` in dialogue. `#Name[n]` is at most 100 pixels.
  - Battle messages: the widest member or enemy name plus the message must fit 415 pixels, so keep both short.
  - 力 魔 防 運 have room for about three letters (STR, MAG, DEF, LUK: the battle messages already use these).
  - A save file's date has 28 pixels between the numbers for 年 月 日: use `/`, `/` and nothing.
  - The player's name: up to 10 letters.
- **Notes for later phases:** no official English title and no earlier English patch found (web search, 2026-12-26).
  Ending movies have Japanese credit rolls to redo (D3; scenes `movie_*`). Several SYSTEM textures look like
  leftovers of Will o' Wisp: prove on screen before redrawing. `0x334000` (the save's name in the console's browser)
  needs full-width Shift-JIS.
- **Regenerating phase 5's proof shots** (`work/qa/shots/boxes/`, not in git; the check needs them):
  `python -X utf8 tools/marker.py`, then `tools/debug/regen.py --rom build/marker.iso --out work/marker --jobs 10`, then
  `tools/debug/explore.py tools/debug/boxes.json`. `tools/debug/stress.json` looks at the `--fill 2` and `--torture` builds.
- **Not built yet:** a save editor (`tools/debug/save.py`); phase 8's stress saves need one, or RAM pokes in warp.lua
  (`RICH=1` fills the party, items and skills). The string viewer covers dialogue lines only.
- **Open bugs:** none known. Seen once, not explained: on 2026-12-26 the emulator quit in `name_entry` on the marker
  build while many other jobs ran; the scene then passed 8 of 8 repeats and two regenerations. Look into it if it
  comes back.
- **Waiting on the user:** nothing blocking.
