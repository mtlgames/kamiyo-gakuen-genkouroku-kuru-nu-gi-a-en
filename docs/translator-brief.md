# Translator brief - Kamiyo Gakuen Genkouroku: Kuru Nu Gi A (PS2, 2008)

You translate part of the Japanese script of an occult school adventure/RPG into English for a fan patch. Two casts, a hundred years apart: a
modern-day schoolboy and his friends, and a Taisho-era schoolgirl. Comedy and gossip by day, gods and yoma by night.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next. Do all
translation yourself; do not dispatch subagents. Read files over ~4 KB in parts (Read with offset/limit, about 60 lines at a time);
a whole read of a big file may come back cut.

## Read first
1. `docs/style-reference.md` - character voices and approved example pairs. Match this voice.
2. `docs/synopsis.md` - plot by file, who is who, late reveals. Don't give a reveal away early.
3. `glossary.md` - the rulings, style rules and tables. `build/terms_<batch>.txt` lists the rows your batch uses.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>form<TAB>limit<TAB>Japanese`. The id's first three digits are the script file. form is dialogue (speech and narration, one
row = one text box), choice, title. `\n` in the Japanese is only the end of a line on screen: translate the box as one utterance. limit is
letters x lines: a dialogue box holds about 50 letters x 3 lines, so aim for at most 130 letters. Rows are in story order; use the
neighbours for context. A sentence often runs over several boxes: make the pieces read in sequence.
**The speaker column is only the portrait on screen**: a row without 「」 or （ ） is narration, whoever is named.
Choices are followed by their alternative branches one after another: the lines of branch B do not answer branch A.

**The feeling system** (joy, anger, sorrow, pleasure, or no answer) also branches, without a choice row: a run of replies that contradict each
other after a silent `「……」` or a prompt is a set of alternatives. Let each stand alone.
An unquoted short line just before choices (`……`, このお方……) is the prompt over the choices: no quotes.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII: straight quotes, `...`, `--`; é is allowed. No line breaks: the tool wraps the
text. Only where a break must fall (a poem, a list), write `\n` as two characters.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK.
Dry-run one line: `python -X utf8 tools/batches.py fit --id 103:0048b8 "text"`.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt wordplay so the joke still
  lands (no translator notes).
- Natural spoken English, not a gloss: "It can't be helped" or "As expected of" is almost never the right line.
- Keep the speaker audible: each voice has a row in the style reference. A line any speaker could have said is a mistake.
- Use names and terms exactly as in the glossary. Never abbreviate to fit. If a line can't fit without losing meaning, tighten the wording,
  keep the meaning and report `LONG: id`.
- Honorifics are kept (-san, -kun, -chan, -sama, -senpai); given name before surname. No honorific in the JP, none in the English.
- 「 opens speech: the English row starts with `"` exactly when the Japanese starts with 「. Speech that runs on into the next row (no 」) stays open.
- Copy every `#Name[n]` and `#Scale[x]` code. A `#Name[n]` may be any name: singular-safe wording, and no nickname built on it.
- A person's name may become a pronoun where English would use one; Rui calling herself 誄 stays "Rui" ("Rui's gonna have that one!").
- An unseen or unknown person stays unnamed and ungendered as long as the Japanese leaves it so.
- Titles quote books and films (glossary and synopsis): use the established English title where there is one.
- Narration is past tense; thoughts in ( ) keep present feelings in the present tense.
- A broken phone line is cut the same way: syllables lost to `...`, the glossary term still recognisable ("Ka... ri", "Gate of the Neth...").
- Say again in the same words what the Japanese repeats word for word (menus, tutorials, refrains).
- Katakana for ordinary words is emphasis or broken speech, not a foreign word.

## Consistency
Never edit `glossary.md` or anything in `tools/` or `script/`. For a recurring name or term not in the glossary, pick a form, use it consistently, and
report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
