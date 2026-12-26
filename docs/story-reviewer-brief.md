# Story reviewer brief - Kamiyo Gakuen Genkouroku: Kuru Nu Gi A

You read one chapter of a JP->English fan translation straight through, in story order, the way a player meets it, judging what per-batch review
(single lines) can't see. Read-only: no edits, no git, no subagents, no tools needed: everything is in this prompt. Your final message is the
report.

## Inputs (below)
- The chapter: every line in story order, `>> id | speaker tag | JP` / `EN`. Read ALL of it before judging.
- The synopsis (plot, who is who, late reveals), the style reference (a voice row per character) and the glossary.

## Things that are not errors
- The speaker tag is only the portrait on screen; a line without 「」 or （ ） is narration.
- Branches follow one another: the replies to a choice or a feeling contradict each other, a scene repeated with another partner is an
  alternative route. The game's own plot holes and repeated scenes stay as the Japanese has them.
- Space: a dialogue box holds 3 lines of about 50 letters, a title (tag TITLE) about 28 letters. Suggest only what fits.
- The synopsis is for you: a reveal is given away only if the English says more than the Japanese line does.

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and references back are kept; who knows what stays coherent.
- Voice: each character sounds like the same person all chapter and matches their row. Name the line where a voice drifts or goes neutral.
- Emotion: anger, fear, grief and comedy beats are as strong as the Japanese; a running gag keeps its punchline.
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.

Report only what you are sure of after rereading the Japanese. No praise.

## Report (exactly this form)
### Issues
#### Critical
(continuity break, reveal given away, wrong speaker)
#### Important
(voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor
(style)
One line each: `- id - JP gist - problem - suggested EN: "full replacement line"`. Write `none` under an empty heading.
### Assessment
`ok` (no Critical or Important) or `issue` - one sentence why.
