# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon (not started). No build yet.
- **Done:** phase 0, setup: repo wiring, emulator, BIOS, guard hook, boot route (2026-12-26). The headless emulator
  boots the original disc to the title, and Start reaches the game there. Keyboard input in the windowed PCSX2
  (`tools/pcsx2/`) was not tried: the session was unattended.
- **Next:** recon. It is a PS2 DVD (not PSP): read `references/platform-ps2.md`. From the disc listing only, nothing
  opened yet: `/SLPM_550.65` is the executable; `/UNION/*.UNI` (SCRIPT, SYSTEM, SUB, ETC, CHARA, BACK) look like the
  data archives, `SCRIPT.UNI` (4.9 MB) the likely script; `/PSS/*.PSS` and `/LOGO/*.PSS` are movies (opening, four
  endings, logos); `*.VBG` voice, BGM and sound effects. The title menu is already English; the memory card notice at
  boot is Japanese text in a box; the title logo is vertical Japanese art.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking.
