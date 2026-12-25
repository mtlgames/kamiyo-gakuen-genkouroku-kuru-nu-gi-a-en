# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool (not started). No build yet.
- **Done:** phase 0 setup; phase 1 recon (2026-12-26): `docs/re/` (disc, text, font, graphics). Tools: `tools/uni2.py`
  (archives), `tools/art2.py` (images), `tools/font.py`, `tools/dwarf1.py` and `tools/fdis.py` (the executable has
  debug symbols). Unpacked data goes under `work/disc/` and `work/uni/` (gitignored; recreate with `iso9660.py x` or
  by reading the ISO, then `uni2.py unpack`).
- **Next:** phase 2. Lead: `SCRIPT.UNI` id 101 is a leftover debug menu (システムデバック: start scenario, choose chapter);
  find how to enter it (export names, the ELF's script loader, `DebugSkip*` functions) and warp with Lua.
- **Notes for later phases:** no official English title and no earlier English patch found (web search, 2026-12-26).
  Ending movies have Japanese credit rolls to redo (D3). Several SYSTEM textures look like leftovers of Will o' Wisp:
  prove on screen before redrawing.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking.
