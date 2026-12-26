# Kamiyo Gakuen Genkouroku: Kuru Nu Gi A English translation

Unofficial English fan translation of **Kamiyo Gakuen Genkouroku: Kuru Nu Gi A** (神代學園幻光録 クル・ヌ・ギ・ア; PlayStation 2,
Idea Factory, 2008): the source text and tools that build the patch.

**Work in progress: there is no patch to download yet.** This repository holds no game data you can play; you need your
own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue and story | Translated and reviewed; testing in the game comes next |
| Menus and system messages | Translated; testing in the game comes next |
| Graphics with text, credits | Redrawn; testing in the game comes next |

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+ with `numpy`, `opencv-python` and `Pillow` (`pytest` for the tests), ffmpeg on the PATH, and your own
dump of the Japanese game. The first build encodes the opening and the four endings again and is slow; later builds take
them from `build/movies/`.

```sh
git clone https://github.com/mtlgames/kamiyo-gakuen-genkouroku-kuru-nu-gi-a-en
cd kamiyo-gakuen-genkouroku-kuru-nu-gi-a-en
# copy your dump to: rom/Kamiyo Gakuen Genkouroku - Kuru Nu Gi A (Japan).iso
#   (1715372032 bytes, SHA-1 b8fd56cb5c5c3c0ec090e4e274a3f815d4f229d2; the build refuses any other dump, see rom.sha1)
python -X utf8 tools/build.py                          # -> build/kuru_nu_gi_a_en.iso
python -X utf8 tools/check.py                          # tests + text lint
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Idea Factory's and is included only so
the translation can be checked against it. Kamiyo Gakuen Genkouroku: Kuru Nu Gi A is (c) 2008 Idea Factory; this project is not affiliated with them.
Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
