# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build (not started). No build yet.
- **Done:** phase 0 setup; phase 1 recon (`docs/re/`); phase 2 debug tool (2026-12-26): `tools/debug/regen.py`
  reaches 54 scenes (every chapter file, menus, shop, battle, result screen, album, ending movies) from cold boot with
  states and proof shots in `work/states/`; `docs/re/debug.md` covers the warp and the string viewer. Tools:
  `tools/uni2.py` (archives), `tools/art2.py` (images), `tools/font.py`, `tools/stcm2.py` (script walker),
  `tools/dwarf1.py` and `tools/fdis.py` (the executable has debug symbols). Unpacked data goes under `work/disc/` and
  `work/uni/` (gitignored; recreate with `iso9660.py x` or by reading the ISO, then `uni2.py unpack`).
- **Next:** phase 3, identity build: unpack and repack the disc with no edits, byte-identical, as a test. Open
  question from recon: whether the ELF reads ISO9660 or UDF (`docs/re/disc.md`).
- **Notes for later phases:** no official English title and no earlier English patch found (web search, 2026-12-26).
  Ending movies have Japanese credit rolls to redo (D3; scenes `movie_*`). Several SYSTEM textures look like
  leftovers of Will o' Wisp: prove on screen before redrawing. The dialogue box already draws ASCII (wide spacing);
  `STCM2_maintxt_print` rejects lines of 46 bytes or more (phase 5, `docs/re/debug.md`).
- **Not built yet:** a save editor (`tools/debug/save.py`); phase 8's stress saves need one, or RAM pokes in warp.lua.
  The string viewer covers dialogue lines only.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking.
