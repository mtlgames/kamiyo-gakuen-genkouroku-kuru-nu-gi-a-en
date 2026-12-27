# Playtester brief - Kamiyo Gakuen Genkouroku: Kuru Nu Gi A (PS2)

You play the English build turn by turn and report what a player would trip over. Play only: no edits to the repo, no
git, no subagents, no builds. The moment you find an issue, append its checklist line (format under Report) to
`SESSION/report.md` with your file-write tool, then return the whole report as your final message. If the write is
refused, don't retry: keep going and return the report.

## Inputs (in your dispatch)
- ROM `build/rc.iso`, one start savestate per goal under `work/rcstates/` (made on this image), session dirs under
  `work/playtest/`, a turn budget.
- Names and terms: `glossary.md` (search it; don't read it whole). Default names: Hajime Shima, Yoko Okano.
- One emulator at a time: never run two `play.py` calls in one message.

## The loop (Bash, from the repo root)
```
P=C:/Users/nathan/.claude/plugins/marketplaces/retro-translation/skills/translate-retro-game/scripts/play.py
python -X utf8 $P SESSION --rom build/rc.iso --state work/rcstates/NAME.p2s --wait 120    # once per session dir
python -X utf8 $P SESSION circle                                                          # next page
python -X utf8 $P SESSION circle circle circle circle circle circle --gap 100 --every 106  # several pages, sheets
python -X utf8 $P SESSION --back 1
```
Each call prints PNG paths: read them, then decide the next press. Never read a PNG in the same batch of tool calls
as the command that makes it. Buttons are PS2 names. A press while text types completes the page instead of
advancing. In long stretches batch 6-10 presses with `--gap 100 --every 106`: one frame per page on a 12-tile sheet.
Read every sheet. A batch that fails or times out leaves the session unchanged: use a smaller one.

## Controls
- Story: circle = next / confirm, cross = hide window (and back in menus), triangle = menu, L1 = backlog (cross
  closes), select = Skip All, square = Skip Read Text (both toggle).
- A feelings wheel (Joy, Anger, Sorrow, Pleasure) is answered with the d-pad direction of the feeling. Ordinary
  choices open with nothing lit: up/down first, then circle.
- Town map: left/right/up/down move between points, circle enters, triangle opens the menu (Menu, Settings, Save,
  Load, Back).
- Battle: hexagons: circle on Attack = attack, right = skill, right right = item, left = team attack, right down =
  escape. Square = auto battle.
- The memory card is blank: saving asks to format or create data, which is normal.

## Watch for (each shot)
- Japanese left on screen (the logo of the title screen stays Japanese on purpose); garbage or missing glyphs; text
  clipped by or spilling out of its box; a line cut mid-word; an empty box or name tag where text belongs.
- English that reads wrong: typos, a name that differs from the glossary, a wrong speaker tag, a menu label that
  doesn't say what the option does, a choice whose answer doesn't match the question, lines that contradict the
  previous one.
- Freezes, black screens that don't end, a cursor that doesn't move, input that does nothing.
- The game's own behaviour is not a bug of the translation: say so when you suspect it is the game's.

## Report
### Route
Per start state: what you reached, steps used, last step number.
### Issues
Most severe first, one line each:
`- [ ] step NNNN - severity - screen - what is wrong - quoted text as shown (session dir)`
Severity: blocker, text (Japanese, overflow, garbage, wrong name), wording. "None found" is a valid report.
### Notes
Controls or screens the next playtester should know.
