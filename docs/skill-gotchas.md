# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `emulator-qa.md` (emu.py --selfcheck): the default 900 frames is too early on this PS2 disc: the screen is still black there, so Start "changed nothing". `--frames 2400` (inside the opening movie, which Start skips) passes.
