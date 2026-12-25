# Font

Embedded in the executable at VA 0x229ef0 (`tools/font.py` renders it). **Verified**: the glyphs we add to it show on
screen.

Header: `"FF"`, u16, u16 range count (93) at +4, u8 bits per pixel (2) at +6; u32 offsets (from the header) to the range
table (+0x14), glyph table (+0x18) and bitmaps (+0x1c). Range: u16 first code, u16 last code, u16 first glyph, u16 0.
Glyph: u8 width, u8 height (23), u16 byte size, u32 bitmap offset. Rows are whole bytes, most significant pixel first.

It has proportional ASCII 0x20-0x7E and half-width kana 0xA1-0xDF. English uses these glyphs, with `MkFontPrint` patched
to advance by the glyph's width (`engine.md`). We replace the kana 0xA1-0xA7 with ‘ ’ “ ” — é #, and draw `\` and the
grave accent. The level-2 kanji bitmaps (0x2b4040-0x326300) are free space for the build: no text uses them.
Glyphs are cached into VRAM by `FW_MakeFontFrame` (0x1e6fb0) / `FW_EntryFont1` (0x1e7830).
