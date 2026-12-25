"""ART2 images (8bpp indexed, layout in docs/re/graphics.md) to PNG and contact sheets.

usage: python -X utf8 tools/art2.py export OUTDIR FILE_OR_DIR...
       python -X utf8 tools/art2.py sheets OUTPREFIX FILE_OR_DIR...   # 16 labelled thumbnails per sheet
Needs Pillow.
"""
import glob
import os
import struct
import sys

from PIL import Image, ImageDraw

HEADER, PALETTE = 32, 1024


def decode(data):
    """(name, RGBA image)."""
    magic, _bpp, width, height, name = struct.unpack_from("<4s3I16s", data)
    if magic != b"ART2":
        raise ValueError("not ART2")
    # header, width * height indices, then the palette
    raw = data[HEADER + width * height:HEADER + width * height + PALETTE]
    colours = []
    for i in range(256):
        # GS CSM1 order: bits 3 and 4 of the index are swapped
        j = (i & ~0x18) | ((i & 0x08) << 1) | ((i & 0x10) >> 1)
        r, g, b, a = raw[j * 4:j * 4 + 4]
        colours += (r, g, b, min(a * 2, 255))
    img = Image.frombytes("P", (width, height), data[HEADER:HEADER + width * height])
    img.putpalette(bytes(colours), "RGBA")
    return name.split(b"\0")[0].decode("cp932", "replace"), img.convert("RGBA")


def files(paths):
    for path in paths:
        found = sorted(glob.glob(os.path.join(path, "*.bin"))) if os.path.isdir(path) else [path]
        for item in found:
            with open(item, "rb") as f:
                data = f.read()
            if data[:4] == b"ART2":
                yield item, data


def label(path):
    return f"{os.path.basename(os.path.dirname(path))}_{os.path.splitext(os.path.basename(path))[0]}"


def on_backdrop(img):
    back = Image.new("RGBA", img.size, (64, 96, 64, 255))
    back.alpha_composite(img)
    return back.convert("RGB")


def main(argv):
    command, out, paths = argv[0], argv[1], argv[2:]
    if command == "export":
        os.makedirs(out, exist_ok=True)
        for path, data in files(paths):
            decode(data)[1].save(os.path.join(out, label(path) + ".png"))
    elif command == "sheets":
        found = list(files(paths))
        for n in range(0, len(found), 16):
            sheet = Image.new("RGB", (4 * 516, 4 * 532), (0, 0, 0))
            draw = ImageDraw.Draw(sheet)
            for i, (path, data) in enumerate(found[n:n + 16]):
                x, y = i % 4 * 516, i // 4 * 532
                sheet.paste(on_backdrop(decode(data)[1]), (x, y + 16))
                draw.text((x + 2, y + 2), label(path), fill=(255, 255, 0))
            sheet.save(f"{out}{n // 16:02d}.png")
        print((len(found) + 15) // 16, "sheets")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
