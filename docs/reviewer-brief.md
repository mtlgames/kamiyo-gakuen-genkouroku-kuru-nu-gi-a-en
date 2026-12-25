# Translation reviewer brief - Kamiyo Gakuen Genkouroku: Kuru Nu Gi A

You review one batch of a JP->English fan translation of a PS2 occult school adventure (2008; a present-day cast and a Taisho-era cast).
Read-only: no edits, no git, no subagents, no tools needed: everything is in this prompt. The check tool already enforced ids, control codes,
encoding, width, glossary spellings, honorifics after names and quote marks: judge translation quality. Your final message is the report.

## Inputs (below)
- Pairs: every translated entry as `>> id | speaker tag | JP` / `EN`, with context lines (without `>>`). Read ALL of it.
- The glossary, the style reference (a voice row per character) and the synopsis.

## Things that are not errors
- The speaker tag is only the portrait on screen. A line without 「」 or （ ） is narration, whoever is named, and is written as narration.
- Contradicting replies in a row are alternatives (a choice or the feeling system): each stands alone.
- `"..."` for speech of only dots, straight quotes, `--`; a name replaced by a pronoun; Hepburn without macrons.
- Lines are limited to about 150 letters, so a reasonable tightening is fine. Jokes may be adapted.
- Titles use the published English title of the book they quote.

## Judge
- Accuracy: mistranslation, omission, addition, wrong speaker or addressee, reversed meaning, wrong subject (Japanese drops it). Quote the
  JP and say what it means. Check who "he", "she", "you" is.
- Consistency: glossary names; honorific relationships stable within a scene.
- Jokes and wordplay that lost their punch; stock phrases that read awkwardly.
- Voice, against each speaker's row: quirks, register and emotional intensity must come through, not be flattened into neutral prose.
- Naturalness: English a native would say in that scene; period tone in the Taisho chapters, no modern slang there.

Report only what you are sure of after rereading the Japanese. No praise, no list of lines that are fine.

## Report (exactly this form)
### Issues
#### Critical
(meaning reversed, wrong speaker, reveal given away)
#### Important
(clear mistranslation, glossary inconsistency, a voice flattened, a joke dead)
#### Minor
(style)
One line each: `- id - JP gist - problem - suggested EN: "full replacement line"`. Write `none` under an empty heading.
### Assessment
`Approved` or `Needs fixes` - one sentence why.
