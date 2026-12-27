# Kamiyo Gakuen Genkouroku: Kuru Nu Gi A (PS2) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: read the SKILL.md in the folder that `python tools/skill.py` prints). Read it before ROM, text or QA work.

## Commands (run from repo root, in a POSIX shell)
- Build:    `python -X utf8 tools/build.py`        -> build/kuru_nu_gi_a_en.iso (checks the dump against `rom.sha1` first; `--identity`: no-edit rebuild compared with the dump)
- Extract:  `python -X utf8 tools/extract.py` (dump -> `script/`; `--verify`: round trip and coverage)
- Check:    `python -X utf8 tools/check.py`  (tests + lint, then with the dump in `rom/` width gate, build and `romcheck.py`; the pre-commit hook runs this and takes minutes; `--slow` adds emulator runs)
- Smoke:    `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/kuru_nu_gi_a_en.iso --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- Debug:    `python -X utf8 tools/debug/regen.py` (every scene from a cold boot); one scene: `emu.py <iso> --script tools/debug/warp.lua --var "SCENE='shop'"` (`docs/re/debug.md`)
- Marker:   `python -X utf8 tools/marker.py` -> build/marker.iso (every string shows its id; `--fill 2` stress, `--torture` glyphs); look at screens in bulk: `python -X utf8 tools/debug/explore.py PLAN.json` (`docs/re/debug.md`)
- Text:     `python -X utf8 tools/batches.py lint` (after every script edit); graphics and movies: `docs/graphics.tsv`, `tools/gfx.py`, `tools/signs.py`, `tools/movies.py`; phase 6's check: `tools/phase6_check.py` (an edited line needs a new review: `tools/review.py --help`); phase 7's: `tools/phase7_check.py` (phase 6 + `check.py`); after a reviewed `asm/engine.asm` change: `tools/romcheck.py --sites`
- QA tour:  `python -X utf8 tools/tour.py states|screens|pictures|text|graphics|fit|cover` (plan `tools/debug/tour.json`, sheets `work/qa/tour/`; finished runs of the same image are skipped); phase 8's check: `tools/phase8_check.py`
- Widths:   `python -X utf8 tools/textboxes.py` (every string against its measured box in `docs/boxes.tsv`; `--overflow` lists them)
- Setup:    `python -X utf8 tools/doctor_check.py` (repo wiring, guard, and a smoke boot of the original dump)
- Release:  `python -X utf8 tools/release.py --version X.Y` (gates, `release/*.xdelta` + zip; never publish without the user)
- Clean:    `python -X utf8 tools/clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)
- Hooks:    `git config core.hooksPath tools/hooks` (once per clone)

## Paths
- Original ISO: `rom/Kamiyo Gakuen Genkouroku - Kuru Nu Gi A (Japan).iso` (PS2 DVD, SLPM-55065; gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`).
- Emulator: PCSX2 QA fork `qa-1` in `tools/pcsx2-headless/` (`fetch_emu.py pcsx2-headless`), windowed PCSX2 v2.8.2 for people in `tools/pcsx2/` (`fetch_emu.py pcsx2`), Japanese BIOS in `tools/bios/` (`fetch_emu.py ps2-bios`), xdelta3 v3.1.0 in `tools/xdelta3/`. All gitignored; each has its URL in `SOURCE.txt`. `fetch_emu.py` is in the skill's `scripts/`.
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/` (JSON). Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`. Skill quirks: `docs/skill-gotchas.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- At most 4 PCSX2 at once, over everything you run in parallel (about 1.1 GB each; 10 exhausted the PC's memory). `explore.py` and `regen.py` enforce it each; do not run them side by side, and pass `--jobs 4` or less to the skill's scripts.
- Route buttons are PS2 names (`circle`, `cross`, `start`, ...). Start skips the opening movie; without it the title comes only after the whole movie.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
