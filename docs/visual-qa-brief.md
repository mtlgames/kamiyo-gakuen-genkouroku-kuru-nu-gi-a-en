# Visual-QA reviewer brief - Kamiyo Gakuen Genkouroku: Kuru Nu Gi A (PS2)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 $SKILL/scripts/sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that. Keep every file you write in
  your chunk's own folder: parallel reviewers overwrote each other's helper scripts in a shared one.
- When something looks wrong, open the same id from `tour_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box, menu row and speech bubble: a few pixels of misalignment don't show
  at sheet scale. To measure one: `python -X utf8 $SKILL/scripts/inkbox.py SHOT.png x,y,w,h`.

## Judge
An `issue` is any of:
- Japanese still visible;
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout a player reported after release, every one passed by sheet reviewers: a cursor or icon covering a letter;
  two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the
  previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge;
  Japanese pixels left beside English;
- a list whose entries open a detail view (mail, quest, item or card description, log page) with no opened entry
  on the sheet: the tour never showed that box, so nobody has checked it (`issue`: "detail view not toured");
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok` (the controller adds the game's own below):
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet.
- sheets `text/NNN_sheet_*`: a viewer shows every dialogue box of a script file in file order over one fixed picture, so
  the background and the character never match the speaker, and lines of different branches follow each other. Judge the
  name plate and the window: letters, line breaks, fit, spelling, sense of the single line. A box without a name plate is
  narration or a thought. Title cards ("The Next Day") are padded with spaces to stand near the middle;
- `text/NNN_choice_sheet_*`: the choice menu over the same fixed picture. A row of "..." is a silent answer. Choices are
  left-aligned at a fixed indent in the original too, whatever the width of their frame: never "off-centre". One or two
  rows may be green (the row chosen before and the cursor's);
- a sentence that runs on into the next box, with a comma, a dash, "..." or no mark at all ("what awaits you is" / "an
  abyss"): the original breaks its boxes there, and voices and timing are tied to them;
- "Mephisto" for Mephistopheles, "Kamiyo High School" (神代高等学校, written so once), "Masak headquarters" (マサク本部)
  and "seven base points" (not the "Seven Points"): so in the original. The narration may call the hero by name between two "I" sentences;
- sheets `screens/all_*`: one window, with every string it can hold taking its turn. The rest of the screen (icon, count,
  price, description, the other rows of a list) belongs to another entry and does not match. Names in battle messages are
  the widest there are, and numbers are 999. Judge the string that changes from tile to tile;
- sheets `screens/longest_*`: the player's names are "WWWWe WWWWe", the widest the name entry screen takes. They may be
  drawn smaller than other names, but every letter must be there. In `longest_box_*` the picture is fixed, as in `text/`;
- sheets `screens/movie_*`: one shot every few seconds of a movie, so a line may be fading in or out;
- small print the controller has read at 3x zoom: "EQUIPPED / HELD" between ITEM and PRICE in the shop, "Max" at the end of
  a slider, JOY, ANGER, SORROW and PLEASURE on the emotion wheel, the small boards and strips of the ramen shop. Only flag
  them for what you can see to be wrong, not for their size. An unreadable shop board far off in a movie is scenery;
- 日の使者 is the Messenger of the Sun and 月の使者 the Messenger of the Moon: two speakers, one after the other;
- a window opened over another covers part of it (the "g" of "Game Settings"), and the skip arrow swings over its label;
- attack cards (`pictures/back_*`) set their titles large, often one word a line, and "Continue?" and a skill's name after
  "You learned" stand on a line of their own;
- battle messages come and go: an empty message window between two of them, or an enemy gone from the picture, is timing. So
  is an empty dialogue window before a choice opens, or a name plate still empty in Auto mode;
- `screens/field_menu*`: the debug tool adds party members after the menu is drawn, so their panels have no name or numbers;
- sheets `pictures/*`: one picture a tile, as the story shows it;
- sheets `graphics/*`: text drawn as pictures, each tile one place enlarged until it fills the tile, so soft edges and cut-off
  surroundings are the zoom's. Judge the redrawn words: English, whole, spelled right, no Japanese strokes left around them.
  Two scraps of lettering were painted out for good and leave a plain patch: the sign seen from behind through the phone
  booth's pane (its front says TELEPHONE), and a torn end of the burnt ramen shop's curtain;
- dialogue and lists left-aligned with free space on the right (the game never centres them);
- the town map's location cards (`screens/card_*` and their tiles in `graphics/*`) are 128x88 thumbnails of the
  backgrounds: the school's gate plaque, its vertical sign and a distant shop's small boards are a few pixels high and
  unreadable in the original too. Flag only Japanese strokes or a sign that differs in kind from the full picture;
- the field menu's Status, Equip, Items and Affinity: measured within 4 px of the centres of the original's labels;
- `screens/album_sheet_*` shows a new player's album, all locked; its pictures are opened in `screens/album_open_*`, where
  they fill the screen without any text (the grid may still show the last one behind it). The small "album" laid over the
  big ALBUM heading is the original's own art, as on the other headings (NAME, MENU);
- sheets `screens/all_titles_*`: every save title in the first file's cell, in turn, over the same picture and date;
- battle labels ATTACK, SKILL, ESCAPE, AUTO BATTLE, HP, MP, LV, the English place labels on the map and the Latin logo
  parts, which are the original's own art, and the Japanese title logo (kept: no official English title);
- debug warps: party members with odd levels or 9999 karma, items x9, places on the map without a name.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
