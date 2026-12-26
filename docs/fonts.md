# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/quattrocento/Quattrocento-Bold.ttf` | github.com/google/fonts, ofl/quattrocento | SIL OFL 1.1 | yes | default lettering of the redraws: menus, buttons, name entry, tutorial pictures; the endings' credits (the closest open match to the game's own letters) | none |
| `fonts/barlow-condensed/BarlowCondensed-SemiBold.ttf` | github.com/jpt/barlow | SIL OFL 1.1 | yes | feelings wheel, the shop's EQUIPPED / HELD, school plaque, burger shop window | none |
| `fonts/cinzel/Cinzel-wght.ttf` | github.com/NDISCOVER/Cinzel | SIL OFL 1.1 | yes | blue labels, attack cards, the opening's song card | none |
| `fonts/permanent-marker/PermanentMarker-Regular.ttf` | Google Fonts, Font Diner | Apache 2.0 | yes | hand-painted shop signs | none |
| none: the font in the game's executable | the original disc | the game's | the patch carries only the changes | text the engine draws at run time, never baked into a picture or movie | per-glyph widths; ‘ ’ “ ” — é # ` \ I drawn by `engine.new_glyphs` from the font's own shapes |
