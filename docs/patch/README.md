# Kamiyo Gakuen Genkouroku: Kuru Nu Gi A - English patch v{VERSION}

Unofficial English fan translation of 神代學園幻光録 クル・ヌ・ギ・ア (PlayStation 2, Idea Factory, 2008, SLPM-55065).
Dialogue, menus, names, pictures with text and the credits are in English; honorifics are kept and names are given name
first. The voices stay Japanese.

## What you need

Your own dump of the Japanese game, unmodified:

    {BASE}

After patching you should have:

    {PATCHED}

## Apply

The patch is an xdelta3 file. Either use a graphical patcher such as Delta Patcher (original file: your ISO; patch: the
`.xdelta` file), or run:

    xdelta3 -d -s "original.iso" KuruNuGiA_EN_v{VERSION}.xdelta "Kuru Nu Gi A (English).iso"

## Playing

- Tested in PCSX2 only, not on a real console.
- PCSX2's built-in fix for this game applies to the Japanese original only; the patch carries its own, so no setting is
  needed.
- Make an in-game save before you switch to a newer patch version: emulator savestates keep the old text.

## Report a bug

https://github.com/mtlgames/kamiyo-gakuen-genkouroku-kuru-nu-gi-a-en/issues

Do not share patched disc images. Kamiyo Gakuen Genkouroku: Kuru Nu Gi A is (c) 2008 Idea Factory; this project is not
affiliated with them. The translation was made with extensive AI assistance (Claude by Anthropic). Lettering fonts:
Quattrocento, Barlow Condensed and Cinzel (SIL OFL 1.1), Permanent Marker (Apache 2.0).
