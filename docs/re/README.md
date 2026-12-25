# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| disc.md | disc layout, UNI2 archives, ISO9660 + UDF, executable symbols, room to grow | verified |
| text.md | Shift-JIS, STCM2 script format, tables, executable strings, pointers | verified |
| engine.md | English text engine: drawing, limits, windows, what an edited executable needs to boot | verified |
| debug.md | warps, scene list, debug menu, string viewer, addresses | verified |
| font.md | the 2bpp proportional font in the executable | verified |
| graphics.md | ART2 format, survey of text in images and movies | format verified; screen use unproven |
