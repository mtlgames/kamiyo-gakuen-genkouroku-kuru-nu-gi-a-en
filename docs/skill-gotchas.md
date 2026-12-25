# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `emulator-qa.md` (emu.py --selfcheck): the default 900 frames is too early on this PS2 disc: the screen is still black there, so Start "changed nothing". `--frames 2400` (inside the opening movie, which Start skips) passes.
- `emulator-qa.md` (PCSX2 fork Lua): runs are not frame-identical (random map encounters differ between runs of one route); hold them off with a RAM poke.
- `emulator-qa.md` (PCSX2 fork Lua): `on_exec` on ~2000 functions hits the run timeout; set them from the frame of interest only.
- `emulator-qa.md` (scene_states.py): it passes no `--route`, so a PS2 warp.lua queues its own input with `L.press`; SCENE_FLAG can be a function address read as "this code ran" (`L.on_exec`).
- `emulator-qa.md` (--var paths): the Lua script's cwd is not the repo; open repo files as `ROOT .. path`.
- `pipeline.md` (Identity / iso9660.py put): a PS2 DVD can be a UDF bridge, and `iso9660.py put` updates only ISO9660 (and appends past the UDF anchor); this repo's `tools/disc.py` updates both and reuses padding files.
- `pipeline.md` (guard hook): a command that pipes any `--help` of emu.py through `head` is blocked like a smoke run; print it on its own.
