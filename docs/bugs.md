# Bugs

Tick `- [x] (fixed in <build>)` once re-checked from the cited state; `- [x] (ruled: reason)` for a report that stays.

## 2026-12-27 playtest - rc.iso sha1 ee29fe022313 (four agent playtesters)
Evidence: `work/playtest/p1_*` .. `p4_*` (shots, states, presses in `log.tsv`; not in git).

- [x] (fixed: `textio` writes a name of 20 bytes or more as `#T[n]`; full name seen on the rebuilt image) town map banner and card - names cut at 20 bytes: "Civiliza", "Public Te", "Kamiyo Ac", "Shadowsti"
- [x] (fixed: `RES_SelectTxtSet`'s window is 300 wide; seen on the rebuilt image) backlog after a feelings wheel - "Choose an e"
- [x] (fixed: `signs.map_cards` redraws the cells of ETC_00113, 00114 and 00119) town map location cards - Japanese signs in the small pictures
- [x] (fixed: "Element" set smaller) Status screen - the element orb covered half of the last letter
- [x] (fixed: "Go with this party?") events_130 party confirm - double question
- [x] (ruled: the game's own control flow; `tools/romcheck.py` finds every script's code and jump targets the same as the dump's, so the translation cannot loop a scene. Each start was a warp past the story's flags) ch_8_3 Tokyo Tower, events_130 party select and system scenario 123 repeat a scene
- [x] (ruled: the game's own, as its tutorial line says "directional button"; the playtest brief said face buttons and is corrected) feelings wheel is answered with the d-pad
- [x] (ruled: the game's own; the banner's text is the original's place name, blank at junctions) town map name banner stays empty after "No" and at junctions
- [x] (ruled: the game's own window setting, the same on every start state made from a warp; dialogue shows its window from a normal start, ch_1_1) story and map-event dialogue with no message window behind it
- [x] (ruled: only with the `GOD=1` cheat) level-up screen draws stray symbols past 999

## 2026-12-27 visual QA of the location cards - image sha1 f7b6d597ced4 (codex reviewer)
- [x] (fixed: `MapPointSelectWinMake` centres by the drawn width, `asm/engine.asm` 0x1a1d30; seen on eight cards,
  `tools/tour.py screens card_*`) location card - most English place names off the card's centre, "Kamiyo Academy" past
  its right edge
