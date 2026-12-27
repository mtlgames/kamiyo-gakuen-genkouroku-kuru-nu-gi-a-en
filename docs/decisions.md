# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D8 come from the owner's standing answers for unattended runs.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-26 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first). |
| D2 | 2026-12-26 | Romanization source for names | official, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons. |
| D3 | 2026-12-26 | Credits | stay Japanese, translate | English. |
| D4 | 2026-12-26 | Abbreviations | engine work first (default), abbreviate | Skill default: full names and terms; not asked separately. |
| D5 | 2026-12-26 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards). Keep the original Japanese logo only if the game has no official English version. |
| D6 | 2026-12-26 | Specs and plans | need approval, pre-approved | Pre-approved; go through every checkpoint without asking. |
| D7 | 2026-12-26 | Existing saves | - | None provided; build the debug tool as usual. |
| D8 | 2026-12-26 | Review agent | claude, codex, opencode, antigravity | `antigravity:gemini-4-neon-high`, run through the skill's `review_agent.py`; the harness's setting wins over this line. |
| D9 | 2026-12-26 | Release and visibility | - | Never run `gh release create` or change the repo's visibility; stop at a built and verified zip. |
| D10 | 2026-12-26 | Painted signs in the backgrounds | leave as scenery, translate | Translate every legible one (D5): the phase-1 survey left it open, and the owner asked for all text drawn as graphics. |
| D11 | 2026-12-26 | Review agent from phase 6's story pass on (chapters 16-22) | - | `codex` with its own default model: the harness now names it, which replaces D8. |
| D12 | 2026-12-26 | Lettering baked into redrawn pictures and movies | the game's own glyphs, an open font | Open fonts only (`docs/fonts.md`), from the phase 6 review: the default is Quattrocento Bold, the closest match to the game's letters. The engine still draws its own text with the game's font. |
| D13 | 2026-12-26 | What counts as reviewed | verdicts written by hand after late edits, a check of the wording | Only the wording the reviewer saw (`tools/review.py check`, part of `tools/phase6_check.py`). A finding that is not followed gets its reason in `docs/rulings.tsv`. |
| D14 | 2026-12-27 | The patch carries re-encoded movie frames (177 MB), over `patchaudit.py`'s 16 MB | carry them (`--max-carry`), keep the ending movies Japanese | Carry them, limit 275 MB (the other 94.5 MB the audit counts is the disc's '0' padding). D3 and D5 ask for English credits, and the movies can only be re-encoded. The owner confirmed it on 2026-12-27, before publishing, knowing the frames contain the game's own footage. |
| D15 | 2026-12-27 | Publish v1.0 | publish as is, Japanese movies first, not yet | The owner asked to publish: repo public and release v1.0 under `mtlgames`. This lifts D9 for v1.0 only; ask again for a later release. |
| D16 | 2026-12-27 | Clean-up after the release | keep the playable ISO, delete everything rebuildable | Delete what `tools/clean.py` lists, but keep `build/kuru_nu_gi_a_en.iso`. |
