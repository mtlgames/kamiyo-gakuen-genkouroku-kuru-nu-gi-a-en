# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `emulator-qa.md` (emu.py --selfcheck): the default 900 frames is too early on this PS2 disc: the screen is still black there, so Start "changed nothing". `--frames 2400` (inside the opening movie, which Start skips) passes.
- `emulator-qa.md` (PCSX2 fork Lua): runs are not frame-identical (random map encounters differ between runs of one route); hold them off with a RAM poke.
- `emulator-qa.md` (PCSX2 fork Lua): `on_exec` on ~2000 functions hits the run timeout; set them from the frame of interest only.
- `emulator-qa.md` (scene_states.py): it passes no `--route`, so a PS2 warp.lua queues its own input with `L.press`; SCENE_FLAG can be a function address read as "this code ran" (`L.on_exec`).
- `emulator-qa.md` (--var paths): the Lua script's cwd is not the repo; open repo files as `ROOT .. path`.
- `pipeline.md` (Identity / iso9660.py put): a PS2 DVD can be a UDF bridge, and `iso9660.py put` updates only ISO9660 (and appends past the UDF anchor); this repo's `tools/disc.py` updates both and reuses padding files.
- `platform-ps2` (none exists yet; PCSX2): GameIndex.yaml game patches are tied to the executable's CRC, so any edited executable loses them and can hang on black. Look the game up there first and put the fix into the build.
- `pipeline.md` (Marker): strings a compiler copies with fixed-size loads (`char buf[20] = "..."`) show garbage when longer or moved. Scan the code for loads from each string's own address (`textio.copied_strings`).
- `pipeline.md` (Extract): Python's `str.isprintable()` is False for U+3000, so a string scan built on it drops Japanese with full-width spaces.
- `pipeline.md` (guard hook): a command that pipes any `--help` of emu.py through `head` is blocked like a smoke run; print it on its own.
- `pipeline.md` (Marker): menu text is often built with sprintf/strcat in stack buffers sized for Japanese; a full list of long names then kills the game, while short lists look fine. List every sprintf/strcat destination on the stack, open full lists on an over-filled marker build, and widen the frames in the build (`tools/frames.py`).
- `graphics.md` (movies, PS2 PSS/MPEG-2): ffmpeg with a bit rate and `-bufsize` starved whole crossfades (28 dB, blocks). Encode at several fixed quantisers with closed groups and pick, per picture group, the finest that fits the old group's size and buffer lead (`tools/movies.py`, 36 dB or better on the same clip).
- `graphics.md` (movies): `-force_key_frames` times land one frame late by rounding; give each time half a frame early. `-qmax` above 28 needs checking when non-linear quantisers are on.
- `graphics.md` (movies): text erased over a fading scene leaves tinted patches if the clean plate is pasted as it is; fit the plate's level to the pixels around the text first. Look at frames inside the fades, not only at the full cards.
- `graphics.md` (§Parallel redraws): a list that says "redrawn" proves nothing; one recipe file was never wired into the build. Test the list against the recipes the build uses (`tests/test_graphics.py`).
- `translation.md` (story pass): the reviewer finds new Important points each round; scope later rounds to the chapters that had some, and stop when a round's points are local wording.
- `translation.md` (story pass): a verdict counts only for the wording the reviewer saw. Hand-written "fixed" verdicts after late edits hid 310 unreviewed lines and failed the phase; keep a copy of each reviewed text and compare it in the phase check (`tools/review.py check`). Minor fixes re-open a chapter too: apply them together, before the last round, and file what the last round finds in `docs/polish.md`.
- `translation.md` (Review): batches made from the story files leave out menus, tables and name tags. Compare the reviewed ids with every translated id (`batches.py rest`); here 1,006 lines had no review, and 19 of them had Important mistakes.
- `graphics.md` (§Edit and re-import): one label in a texture may be drawn with different crops on different screens (the shop's sell list takes only the right half of 装備 / 所持). Look at every screen that uses the texture, and find the crop's x and width as constants in the drawing function.
- `graphics.md` (§Edit and re-import): glyphs read out of the game's executable and drawn into a new picture or movie are baked game art, not engine text; letter redraws with an open font (`tests/test_graphics.py` checks it against `docs/fonts.md`).
- `translation.md` (story pass, qa_gate.py): the gate dates a verdict from when it first saw that wording (`.mtimes`), so a re-review worded like the last one reads as "no verdict" after the chapter changed. Delete the cache when new verdicts are written (`tools/review.py verdicts`).
- `pipeline.md` (Checks, Windows): a harness may start a check without a valid stdin handle; `subprocess.run(capture_output=True)` then dies with WinError 6. Give the first `subprocess` call of every phase check `stdin=subprocess.DEVNULL` (its children then get a valid handle).
- `translation.md` (Review): `review_agent.py` deletes the old report only after it has found the agent, so a missing agent leaves last run's report in place. A runner must delete the report itself before the launch and count a review only on exit 0 with a complete report (`tests/test_review.py`).
- `pipeline.md` (Width gate): measure as the renderer advances, rounding each glyph at the draw scale; summing fractional widths passed 223 rows that ran past their box.
- `pipeline.md` (Width gate): a limit read off a screenshot can be too wide: four list windows silently dropped the last
  letters of names that "fitted" (`docs/boxes.tsv` said 225 to 250 pixels, the windows had 195 to 205). Log each printed
  string with its window's own size and compare the two (`tools/tour.py fit`).
- `pipeline.md` (Width gate): the same string can show in a second, narrower window. The backlog had 20 pixels less than
  the story window, and 935 lines ran out of its frame; gate dialogue against the backlog as well.
- `emulator-qa.md` (Text coverage): an entry whose route fails quietly still gives clean sheets. Look at what the first
  sheet of each planned screen shows, and prove "no screen can show this" from the code before waiving a string.
- `emulator-qa.md` (Text coverage): a string viewer and its checker that share one parser agree on what they both skip.
  Branches that leave a text box open and share one end-of-box op hid 71 boxes and menus from the tour, and its own
  "every box shown" test passed. Compare the viewer's list with the extractor's ids (`tests/test_tour.py`).
- `emulator-qa.md` (Visual QA): a question box made for full-width text looks off-centre with shorter English although
  nothing overflows. Compute both margins of each centred line in its own frame and add leading spaces.
- `emulator-qa.md` (Debug tool): `scene_states.py` has no retry. Now and then PCSX2 closes before a savestate is written
  out (a `NAME.p2s.<hex>` file is left), which fails the whole pass: run the missed scenes once more.
- `emulator-qa.md` (Text coverage): a viewer that writes strings into the window skips the game's own copies. Map point
  names passed every width and tour gate and were cut to 20 bytes in play; see each kind of text printed once by the
  game's own path.
- `pipeline.md` (Checks): code that centres a string from its byte length (a table per length) is right for Japanese and
  wrong for English: look for `strlen` results used in a position, and view every such window with a short and a long name.
- `pipeline.md` (Width gate): test two player-entered names at their maximum in every window that prints a full name, not the default party names.
- `pipeline.md` (Checks): an image checker that allows ranges and asks "is it different" passes reverted files; compare every resource with a fresh build (movies with a recorded output hash), and add one negative test per resource kind.
- `graphics.md` (§Survey): a sign that appears in one picture usually appears again, darker, in another (event pictures behind the characters): after the survey, look at every picture brightened for each sign already found. A dim shop board and crest passed four reviews.
- `emulator-qa.md` (Debug tool): a tour route that fights a random enemy ends differently after every rebuild; pin the outcome (`tools/debug/lose.lua`) and stop the route before control returns to the debug menu.
- `graphics.md` (§Edit and re-import): English that wraps where the Japanese did not needs the rows below it moved; test whole cards for letters that share pixels, not one row alone (`tests/test_graphics.py`).
