"""The font embedded in the executable (layout in docs/re/font.md).

usage: python -X utf8 tools/font.py ELF OUT.png [TEXT]    # render TEXT (default: all of ASCII) as the game stores it
Needs Pillow.
"""
import struct
import sys

from PIL import Image

FONT_VA, BASE, FILE_OFFSET = 0x229EF0, 0x100000, 0x80


class Font:
    def __init__(self, elf):
        self.data = elf
        self.pos = FONT_VA - BASE + FILE_OFFSET
        if elf[self.pos:self.pos + 2] != b"FF":
            raise ValueError("no font at the expected address")
        self.count, self.bpp = struct.unpack_from("<HB", elf, self.pos + 4)
        ranges, self.info, self.bitmaps = struct.unpack_from("<III", elf, self.pos + 0x14)
        self.ranges = [struct.unpack_from("<3H", elf, self.pos + ranges + i * 8) for i in range(self.count)]

    def index(self, code):
        for start, end, first in self.ranges:
            if start <= code <= end:
                return first + code - start
        return None

    def glyph(self, index):
        """(advance, height, bitmap bytes)."""
        width, height, size, offset = struct.unpack_from("<BBHI", self.data, self.pos + self.info + index * 8)
        start = self.pos + self.bitmaps + offset
        return width, height, self.data[start:start + size]

    def image(self, index):
        width, height, bitmap = self.glyph(index)
        row = len(bitmap) // height
        img = Image.new("L", (row * 8 // self.bpp, height))
        per_byte = 8 // self.bpp
        top = (1 << self.bpp) - 1
        for y in range(height):
            for x in range(img.width):
                byte = bitmap[y * row + x // per_byte]
                value = (byte >> (8 - self.bpp * (x % per_byte + 1))) & top
                img.putpixel((x, y), value * 255 // top)
        return width, img


def codes(text):
    for ch in text:
        raw = ch.encode("cp932")
        yield int.from_bytes(raw, "big")


def main(argv):
    with open(argv[0], "rb") as f:
        font = Font(f.read())
    text = argv[2] if len(argv) > 2 else "".join(map(chr, range(0x20, 0x7F)))
    lines = [text[i:i + 32] for i in range(0, len(text), 32)]
    sheet = Image.new("L", (32 * 24, 28 * len(lines)), 64)
    for row, line in enumerate(lines):
        x = 0
        for code in codes(line):
            index = font.index(code)
            if index is None:
                continue
            width, img = font.image(index)
            sheet.paste(img.crop((0, 0, max(width, 1), img.height)), (x, row * 28))
            x += width + 1
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(argv[1])
    print(f"{font.count} ranges, {font.bpp}bpp")


if __name__ == "__main__":
    main(sys.argv[1:])
