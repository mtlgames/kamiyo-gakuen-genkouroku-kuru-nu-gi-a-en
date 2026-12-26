# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/barlow-condensed/BarlowCondensed-SemiBold.ttf` | github.com/jpt/barlow | SIL OFL 1.1 | yes | menu labels, school plaque, burger shop window | none |
| `fonts/cinzel/Cinzel-wght.ttf` | github.com/NDISCOVER/Cinzel | SIL OFL 1.1 | yes | blue labels, attack cards, the opening's song card | none |
| `fonts/permanent-marker/PermanentMarker-Regular.ttf` | Google Fonts, Font Diner | Apache 2.0 | yes | hand-painted shop signs | none |
| none: the font in the game's executable | the original disc | the game's | the patch carries only the changes | all text drawn by the engine | per-glyph widths; ‘ ’ “ ” — é # ` \ I drawn by `engine.new_glyphs` from the font's own shapes |
