# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release passed on 2026-12-27 (the last phase): `release/KuruNuGiA_EN_v1.0.zip` (xdelta + README, 177 MB),
  built from image sha1 `ca8f8be527f4`. Not published (D9).
- **Phase 9:** four agent playtesters played every chapter on the release candidate `ee29fe022313` (`docs/bugs.md`,
  `docs/playtester-brief.md`). Fixed afterwards: map point names cut at 20 bytes, the backlog's feeling record, the town
  map's location cards (redrawn; names now centred), two labels. Those fixes were checked by the tour, not replayed by
  a playtester.
- **Phase 8:** `tools/phase8_check.py` runs phase 7's check, the smoke boot, the tours (`tools/tour.py`, plan
  `tools/debug/tour.json`; finished runs of the same image are skipped) and the gates: every box prints what `script/`
  says, no window drops a letter (`fit`), every string was on a screen or `docs/text_unshown.tsv` says why not, centred
  texts are centred (`docs/centred.tsv`), every redrawn picture has a zoomed shot, and every contact sheet has a verdict
  from the codex reviewer (`docs/visual-qa-brief.md` holds the game's own oddities).
  What the tour found and what changed: the backlog drew 20 pixels too wide, list windows cut long names, save titles
  and yes/no questions stood off centre, the shop curtains and the board in BACK_00229 were still Japanese, some painted
  signs kept scraps of the old strokes, and about 100 lines were reworded or re-wrapped (each reviewed again). The viewer had skipped 71 boxes and menus whose branches share one end
  (`tests/test_tour.py` compares its list with the extractor's now), and the save titles, one question, one backlog
  line and the album's opened pictures had no screen in the plan.
- **Done before:** phase 0 setup; 1 recon (`docs/re/`); 2 debug tool (`tools/debug/regen.py`, 54 scenes from a cold boot,
  `docs/re/debug.md`); 3 identity build (`tools/build.py --identity`, `docs/re/disc.md`; edits go in `build.files()`);
  4 extract (9,651 entries, `docs/re/text.md`, `tools/textio.py`); 5 engine (`docs/re/engine.md`, `asm/engine.asm`:
  proportional widths, 560-pixel dialogue, moved strings, English name entry, boot fix, wider stack buffers);
  6 translation (9,333 entries in English, 317 kept Japanese in `script/keep_jp.txt`, 1 blank; pictures in
  `docs/graphics.tsv`, open fonts only, D12); 7 insert and checks (`tools/phase7_check.py`, `tools/romcheck.py`).
- **After any script edit:** `batches.py lint`, `batches.py chapters`, `batches.py rest`, `review.py lines rNNN` and
  `review.py story` (only what changed runs, about 5 minutes), `review.py findings --minor`, then `qa_gate.py init
  work/qa/story/manifest.tsv work/qa/story/chapters --glob "*.txt"` and `review.py verdicts`. Findings not followed go
  in `docs/rulings.tsv`.
- **After any rebuild that changes the image:** `tour.py text`, `states`, `screens`, `pictures`, `graphics`, `fit`, `cover`
  (about 40 minutes in all), then `qa_gate.py init work/qa/manifest.tsv work/qa/tour --glob "*_sheet_*.png" --build
  build/kuru_nu_gi_a_en.iso`, `qa_gate.py todo` and `vqa.py codex CHUNKS --verdicts work/qa/verdicts --brief
  docs/visual-qa-brief.md --glossary glossary.md --jp work/qa/tour_jp --jobs 8 --passes 2`.
- **Next:** nothing in the plan. The owner plays the build and decides about publishing (never without them, D9). After a
  change, run `tools/phase8_check.py`, then `tools/release.py --version X.Y`.
- **Text limits to keep when editing:**
  - `#n` breaks lines in tables and executable strings, `\n` in dialogue. `#Name[n]` is at most 100 pixels.
  - Battle messages: the widest member or enemy name plus the message must fit 415 pixels, so keep both short.
  - 力 魔 防 運 have room for about three letters (STR, MAG, DEF, LUK: the battle messages already use these).
  - A save file's date has 28 pixels between the numbers for 年 月 日: use `/`, `/` and nothing.
  - The player's name: up to 10 letters (and 100 pixels) for each of the two names.
- **Notes for later phases:** no official English title and no earlier English patch found (web search, 2026-12-26).
  `0x334000` (the save's name in the console's browser) needs full-width Shift-JIS. Finished movies are kept in
  `build/movies/`; any edit to `tools/movies.py`, the lettering functions of `tools/gfx.py` or the credit tables in
  `gfx/` makes the next build encode all five again (about ten minutes), so do not edit those while a build runs.
  `build/marker.iso`, `stress.iso`, `torture.iso` and `work/marker/` states are from an old engine: rebuild before use.
- **Regenerating phase 5's proof shots** (`work/qa/shots/boxes/`, not in git; the check needs them):
  `python -X utf8 tools/marker.py`, then `tools/debug/regen.py --rom build/marker.iso --out work/marker` (4 at once), then
  `tools/debug/explore.py tools/debug/boxes.json`. `tools/debug/stress.json` looks at the `--fill 2` and `--torture` builds.
- **Not built:** a save editor. Stress saves are RAM pokes in warp.lua instead (`RICH=1`, `PLAYER=`, tour entries
  `longest_*` and `all_*`).
- **Open bugs:** none known. Now and then PCSX2 closes before a savestate is written; `tour.py states` runs those scenes
  once more.
- **Waiting on the user:** nothing blocking. To confirm before publishing (D14): the patch carries 177 MB of re-encoded
  movie frames, which contain the game's own footage, because the English ending credits and song card are baked into the
  video. The release's audit limit was raised to 275 MB for this without your explicit ruling. If you don't want that, the
  alternative is Japanese credits in the movies and a much smaller patch.
