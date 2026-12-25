# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build (not started).
- **Done:** phase 0 setup; phase 1 recon (`docs/re/`); phase 3 identity build (2026-12-26): `tools/build.py` runs every
  archive through `uni2.pack` and `tools/disc.py` (ISO9660 and UDF; grown files move into the padding area), and with
  `--identity` gives the dump's SHA-1; the game reads ISO9660 (`docs/re/disc.md`). Edits go in `build.files()`.
  Phase 2 debug tool (2026-12-26): `tools/debug/regen.py`
  reaches 54 scenes (every chapter file, menus, shop, battle, result screen, album, ending movies) from cold boot with
  states and proof shots in `work/states/`; `docs/re/debug.md` covers the warp and the string viewer. Tools:
  `tools/uni2.py` (archives), `tools/art2.py` (images), `tools/font.py`, `tools/stcm2.py` (script walker),
  `tools/dwarf1.py` and `tools/fdis.py` (the executable has debug symbols). Unpacked data goes under `work/disc/` and
  `work/uni/` (gitignored; recreate with `iso9660.py x` or by reading the ISO, then `uni2.py unpack`).
  Phase 4 extract (2026-12-26): 9,868 entries (193,851 characters) in `script/` (`docs/re/text.md`);
  `tools/textio.py` extracts and inserts (STCM2 relocation in `stcm2.build`, tables, executable strings in their
  slots); `tools/extract.py --verify` proves round trip, relocation structure and coverage.
- **Next:** phase 5: wire `textio.insert` into `build.files()`, pick the font/line-width approach (the box takes
  lines under 46 bytes, `docs/re/debug.md`), marker build, `docs/boxes.tsv` with a shot per box group. Also: the name
  entry palette (`namepal` in `tools/exe_strings.tsv`) needs an English keyboard; executable strings longer than
  their slot need relocation (not written); `cmp` names must match between executable and tables (add to the lint).
- **Notes for later phases:** no official English title and no earlier English patch found (web search, 2026-12-26).
  Ending movies have Japanese credit rolls to redo (D3; scenes `movie_*`). Several SYSTEM textures look like
  leftovers of Will o' Wisp: prove on screen before redrawing. The dialogue box already draws ASCII (wide spacing);
  `STCM2_maintxt_print` rejects lines of 46 bytes or more (phase 5, `docs/re/debug.md`).
- **Not built yet:** a save editor (`tools/debug/save.py`); phase 8's stress saves need one, or RAM pokes in warp.lua.
  The string viewer covers dialogue lines only.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking.
