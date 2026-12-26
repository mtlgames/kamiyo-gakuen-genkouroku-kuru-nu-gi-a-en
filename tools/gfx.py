"""gfx.py: redraw the Japanese lettering inside textures in English, from the original data (no artwork in the repo).

    python -X utf8 tools/gfx.py preview OUTDIR [NAME...]   PNG of each redrawn image (NAME: ETC_00105)
    python -X utf8 tools/gfx.py sheet OUT.png NAME...      original | English pairs on a green backdrop

build.py calls redraw_all(): recipes() (RECIPES here and signs.py's) clears each Japanese label and draws the English one, then the changed pixels
get the nearest colour of the image's own palette, so size and palette never change.
Needs Pillow, numpy and opencv-python. Fonts: docs/fonts.md."""
import concurrent.futures
import functools
import struct
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import font as gamefont  # noqa: E402

BARLOW = "barlow-condensed/BarlowCondensed-SemiBold.ttf"
CINZEL = "cinzel/Cinzel-wght.ttf"
GAME = "game"       # the English letters of the game's own font
SCALE = 8           # text is drawn this much larger, then reduced
WHITE, BLACK = (255, 255, 255), (0, 0, 0)


# --- texture container ------------------------------------------------------------------------------------------

def layout(data):
    """(offset of the indices, width, height) of an ART2 or 8-bit TIM2 image; its palette follows the indices."""
    if data[:4] == b"ART2":
        width, height = struct.unpack_from("<2I", data, 8)
        return 32, width, height
    if data[:4] == b"TIM2" and data[16 + 19] == 5:
        header = struct.unpack_from("<H", data, 16 + 12)[0]
        width, height = struct.unpack_from("<2H", data, 16 + 20)
        return 16 + header, width, height
    raise ValueError("neither ART2 nor 8-bit TIM2")


def decode(data):
    """(indices HxW, palette 256x4 with alpha 0-255) as numpy arrays."""
    start, width, height = layout(data)
    count = width * height
    indices = np.frombuffer(data, np.uint8, count, start).reshape(height, width)
    raw = np.frombuffer(data, np.uint8, 1024, start + count).reshape(256, 4)
    order = [(i & ~0x18) | ((i & 8) << 1) | ((i & 0x10) >> 1) for i in range(256)]     # GS CSM1 order
    palette = raw[order].astype(np.int32)
    palette[:, 3] = np.minimum(palette[:, 3] * 2, 255)
    return indices, palette


def picture(data):
    indices, palette = decode(data)
    return Image.fromarray(palette[indices].astype(np.uint8), "RGBA")


def encode(data, new):
    """data with the pixels that differ in new (RGBA image) set to the nearest palette colour."""
    indices, palette = decode(data)
    before, after = palette[indices], np.asarray(new.convert("RGBA")).astype(np.int32)
    seen = (before[..., 3] > 0) | (after[..., 3] > 0)
    changed = seen & (before != after).any(axis=2)

    def weighted(rgba):
        """Colour as it shows: scaled by alpha, with alpha itself counting too."""
        rgba = rgba.astype(np.float32)
        return np.concatenate([rgba[..., :3] * rgba[..., 3:] / 255, rgba[..., 3:]], axis=-1)

    wanted, choices = weighted(after[changed]), weighted(palette)
    out = indices.copy()
    if len(wanted):
        colours, which = np.unique(wanted, axis=0, return_inverse=True)
        best = np.concatenate([((part[:, None] - choices[None]) ** 2).sum(axis=2).argmin(axis=1)
                               for part in np.array_split(colours, len(colours) // 4096 + 1)])
        out[changed] = best[which.ravel()]
    start = layout(data)[0]
    return data[:start] + out.tobytes() + data[start + out.size:]


# --- lettering --------------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def game_letters():
    import build
    import disc
    return gamefont.Font(disc.read(build.ORIGINAL, build.EXECUTABLE))


def without_specks(glyph):
    """The game's I has stray pixels beside it."""
    a = np.asarray(glyph).copy()
    count, labels, stats, _ = cv2.connectedComponentsWithStats((a > 0).astype(np.uint8), connectivity=8)
    for n in range(1, count):
        if stats[n, cv2.CC_STAT_AREA] < 4:
            a[labels == n] = 0
    return Image.fromarray(a)


def lettering(text, face, size, weight=None):
    """Coverage of one line of text as an L image, SCALE times its final size and cropped sideways to the ink. Every
    line of the same face and size has the same height, so labels side by side share a baseline."""
    if face == GAME:
        letters = game_letters()
        glyphs = [without_specks(letters.image(letters.index(code))[1]) for code in gamefont.codes(text)]
        line = Image.new("L", (sum(g.width + 8 for g in glyphs), max(g.height for g in glyphs)))
        x = 0
        for glyph in glyphs:        # the font's own cells are nearly monospaced: set the letters by their ink
            ink = glyph.getbbox()
            if ink:
                line.paste(glyph.crop((ink[0], 0, ink[2], glyph.height)), (x, 0))
                x += ink[2] - ink[0] + 2
            else:
                x += 6
        factor = size * SCALE / line.height
        line = line.resize((round(line.width * factor), round(line.height * factor)), Image.LANCZOS)
    else:
        ttf = ImageFont.truetype(str(ROOT / "fonts" / face), size * SCALE)
        if weight:
            ttf.set_variation_by_axes([weight])
        ascent, descent = ttf.getmetrics()
        line = Image.new("L", (int(ttf.getlength(text)) + 4 * SCALE, ascent + descent))
        ImageDraw.Draw(line).text((2 * SCALE, 0), text, font=ttf, fill=255)
    left, _, right, _ = line.getbbox()
    return line.crop((left, 0, right, line.height))


def grow(mask, radius):
    """mask spread by radius pixels of the enlarged drawing."""
    size = 2 * radius + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    return Image.fromarray(cv2.dilate(np.asarray(mask), kernel))


def gradient(size, colours):
    """Vertical blend through colours, as an RGB image."""
    width, height = size
    at = np.linspace(0, len(colours) - 1, height)
    rows = np.stack([np.interp(at, range(len(colours)), [c[k] for c in colours]) for k in range(3)], axis=1)
    return Image.fromarray(np.repeat(rows[:, None], width, axis=1).round().astype(np.uint8), "RGB")


def put(img, text, box, face=GAME, size=16, fill=WHITE, edge=None, edge_width=1.0, glow=None, glow_width=2.0,
        glow_strength=1.0, align="centre", weight=None, spacing=1.0, widen=1.0, angle=0, dy=0, inset=0):
    """Draw text into box (x, y, w, h) of an RGBA image. fill: a colour, or a list for a vertical blend. A line wider
    than the box is squeezed to fit it; \\n starts a new line, spacing is the line step in line heights."""
    x, y, w, h = box
    canvas = Image.new("L", (w * SCALE, h * SCALE))
    margin = 2 * edge_width * bool(edge) + 2 * inset        # inset: room for the glow of a line set to the left
    lines = [lettering(line, face, size, weight) for line in text.split("\n")]
    inked = Image.new("L", (1, max(m.height for m in lines)))
    # centred on the capitals, whatever hangs below the line
    _, top, _, bottom = lettering("H", face, size, weight).getbbox()
    step = round(inked.height * spacing)
    height = step * (len(lines) - 1) + bottom - top
    blend = Image.new("RGB", canvas.size, fill if isinstance(fill, tuple) else fill[-1])
    for n, mask in enumerate(lines):
        width = min(round(mask.width * widen), round((w - margin) * SCALE))
        mask = mask.resize((width, mask.height), Image.LANCZOS)
        left = {"left": round(margin / 2 * SCALE), "centre": (canvas.width - width) // 2,
                "right": canvas.width - width - round(margin / 2 * SCALE)}[align]
        line_top = (canvas.height - height) // 2 + n * step - top + round(dy * SCALE)
        canvas.paste(255, (left, line_top), mask)
        if not isinstance(fill, tuple):
            blend.paste(gradient((canvas.width, bottom - top), fill), (0, line_top + top))
    layers = []
    if glow:
        halo = grow(canvas, round(glow_width * SCALE / 2)).filter(ImageFilter.GaussianBlur(glow_width * SCALE / 2))
        layers.append((halo.point(lambda v: min(255, round(v * glow_strength))), Image.new("RGB", canvas.size, glow)))
    if edge:
        layers.append((grow(canvas, round(edge_width * SCALE)), Image.new("RGB", canvas.size, edge)))
    layers.append((canvas, blend))
    for mask, colour in layers:
        if angle:
            mask = mask.rotate(angle, Image.BICUBIC)
        over(img, colour.resize((w, h), Image.BOX), mask.resize((w, h), Image.BOX), (x, y))


def over(img, colour, mask, at):
    """Composite colour (RGB) through mask (L) onto the RGBA img, keeping its transparency right."""
    layer = Image.new("RGBA", img.size)
    layer.paste(colour, at)
    alpha = Image.new("L", img.size)
    alpha.paste(mask, at)
    layer.putalpha(alpha)
    img.alpha_composite(layer)


# --- clearing the Japanese --------------------------------------------------------------------------------------

def erase(img, *boxes):
    """Transparent again."""
    for x, y, w, h in boxes:
        img.paste((0, 0, 0, 0), (x, y, x + w, y + h))


def blend_across(img, *boxes):
    """Fill each row from the pixels just left and right of the box: striped plates."""
    a = np.asarray(img).astype(np.float32).copy()
    for x, y, w, h in boxes:
        t = np.linspace(0, 1, w + 2)[1:-1, None]
        left, right = a[y:y + h, x - 1][:, None], a[y:y + h, x + w][:, None]
        a[y:y + h, x:x + w] = left * (1 - t) + right * t
    img.paste(Image.fromarray(a.round().astype(np.uint8), "RGBA"))


def blend_down(img, *boxes):
    """Fill each column from the pixels just above and below the box: plates shaded from side to side."""
    a = np.asarray(img).astype(np.float32).copy()
    for x, y, w, h in boxes:
        t = np.linspace(0, 1, h + 2)[1:-1, None, None]
        above, below = a[y - 1, x:x + w][None], a[y + h, x:x + w][None]
        a[y:y + h, x:x + w] = above * (1 - t) + below * t
    img.paste(Image.fromarray(a.round().astype(np.uint8), "RGBA"))


def heal(img, mask, radius=3):
    """Paint over the masked pixels (HxW booleans) from what surrounds them."""
    a = np.asarray(img)
    rgb = cv2.inpaint(a[..., :3].copy(), mask.astype(np.uint8) * 255, radius, cv2.INPAINT_TELEA)
    img.paste(Image.fromarray(np.dstack([rgb, a[..., 3]]), "RGBA"))


def spread(mask, by):
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * by + 1, 2 * by + 1))
    return cv2.dilate(mask.astype(np.uint8), kernel).astype(bool)


def inside(img, box):
    """Mask of a box."""
    x, y, w, h = box
    mask = np.zeros((img.height, img.width), bool)
    mask[y:y + h, x:x + w] = True
    return mask


# --- the images -------------------------------------------------------------------------------------------------

BLUE_LABEL = dict(face=CINZEL, weight=800, size=12, fill=(150, 240, 255), edge=(20, 100, 235), edge_width=0.9)


def field_menu(img):
    """ETC_00105: the tabs of the field menu and of the item menu."""
    erase(img, (0, 0, 290, 32))
    for text, box in (("Status", (2, 0, 96, 16)), ("Equip", (99, 0, 42, 16)), ("Items", (144, 0, 73, 16)),
                      ("Affinity", (220, 0, 63, 16)), ("Use", (2, 16, 38, 16)), ("Sort", (44, 16, 41, 16)),
                      ("Discard", (89, 16, 54, 16)), ("Key Items", (150, 16, 55, 16))):
        put(img, text, box, size=17)


def shop_heads(img):
    """ETC_00112: column heads and price heads of the shop, beside the game's own English ones."""
    erase(img, (64, 48, 144, 16), (0, 64, 160, 16))
    for text, box in (("ITEM", (64, 48, 64, 16)), ("USED / HELD", (129, 48, 78, 16)), ("PRICE", (0, 64, 80, 16)),
                      ("SALE PRICE", (80, 64, 80, 16))):
        put(img, text, box, **BLUE_LABEL)


def name_buttons(img):
    """ETC_00115: buttons of the name entry screen, lit and unlit."""
    lit = dict(size=19, edge=(40, 140, 235), edge_width=0.8)
    unlit = dict(size=19, fill=(165, 165, 165), edge=(70, 80, 90), edge_width=0.8)
    for text, y in (("Delete", 105), ("Reset", 153), ("Back", 201)):
        for x, style in ((5, lit), (69, unlit)):
            blend_down(img, (x + 2, y + 3, 51, 23))
            put(img, text, (x + 2, y, 50, 28), **style)
    for y, style in ((9, lit), (57, unlit)):
        blend_down(img, (160, y + 3, 52, 23))
        put(img, "OK", (150, y, 72, 28), **style)


def system_bar(img):
    """ETC_00117: the story menu bar, bright and grey."""
    for y, fill in ((104, WHITE), (152, (165, 165, 165))):
        erase(img, (0, y, 230, 32), (285, y, 155, 32))
        for text, box in (("Save", (0, y, 65, 32)), ("Load", (65, y, 65, 32)), ("Options", (130, y, 92, 32)),
                          ("Title", (292, y, 95, 32)), ("Back", (392, y, 48, 32))):
            put(img, text, box, size=20, fill=fill, glow=(20, 20, 20), glow_width=1.6)


def skip_marks(img):
    """ETC_00120: auto and skip plates, and the backlog's voice button."""
    for text, y, dark in (("Auto", 0, (10, 30, 70)), ("Skip All", 24, (70, 20, 10)), ("Skip Read Text", 48, (60, 5, 60))):
        blend_across(img, (14, y, 104, 21))
        put(img, text, (8, y, 112, 21), size=18, glow=dark, glow_width=1.6)
    erase(img, (126, 32, 70, 25))
    put(img, "Play Voice", (127, 31, 66, 20), size=17, edge=(235, 20, 60), edge_width=1.1, glow=(235, 20, 60))


def feelings(img):
    """ETC_00107: the four feelings of the dialogue wheel, unlit and lit."""
    spots = ("JOY", 0, 0), ("JOY", 2, 0), ("ANGER", 1, 0), ("ANGER", 3, 0), ("SORROW", 0, 1), ("SORROW", 2, 1), \
        ("PLEASURE", 1, 1), ("PLEASURE", 3, 1)
    disc_words(img, [(text, col * 56 + 28, row * 56 + 28) for text, col, row in spots], 18, 42)


def disc_words(img, discs, radius, width, narrow=1.0):
    """Words in place of the kanji on round plates: (word, centre x, centre y). radius: of the coloured part, up and
    down; narrow: how much less it is sideways."""
    a = np.asarray(img).copy()
    kanji = spread(a[..., :3].min(axis=2) > 150, 1)
    y, x = np.mgrid[:img.height, :img.width]
    for _, cx, cy in discs:         # the plate under a stroke: the usual colour at that distance from the centre
        away = np.hypot((x - cx + 0.5) / narrow, y - cy + 0.5)
        for ring in range(radius - 1):
            here = (away >= ring) & (away < ring + 1)
            clear = (np.abs(away - ring - 0.5) < 2.5) & ~kanji & (away < radius)
            if clear.any():
                a[here & kanji, :3] = np.median(a[clear][:, :3], axis=0)
    img.paste(Image.fromarray(a, "RGBA"))
    for text, cx, cy in discs:
        size = round({3: 21, 5: 18}.get(len(text), 15) * width / 42)
        put(img, text, (cx - width // 2, cy - 12, width, 24), face=BARLOW, size=size, edge=(10, 20, 60), edge_width=1.0)


# BACK_003NN, the picture of the union skill SCRIPT/56:NNN: name, box of the Japanese (left, top, right, bottom), its
# colour at the top and at the bottom, its outline (None: only a halo), and the halo of the English
CARDS = {
    0: ("SEX APPEAL\nATTACK!", (80, 282, 441, 366), (225, 120, 200), (250, 165, 215), (130, 30, 120), (255, 235, 250)),
    1: ("THE GREAT\nABYSS", (54, 270, 451, 357), (15, 10, 150), (0, 0, 40), None, (235, 240, 255)),
    2: ("STELLAR\nOCCULTATION", (68, 276, 449, 369), (255, 150, 20), (255, 205, 80), (110, 10, 0), (90, 0, 0)),
    3: ("TWIN MOONS", (176, 274, 318, 364), (110, 60, 110), (40, 30, 200), None, (250, 245, 235)),
    4: ("ROCK OF FIRE", (36, 298, 484, 366), (240, 90, 70), (255, 190, 70), (120, 15, 0), (0, 0, 0)),
    5: ("FRIENDSHIP\nPOWER", (78, 270, 456, 370), (80, 140, 110), (210, 220, 20), (110, 50, 45), (250, 245, 235)),
    6: ("TRUE FRIENDSHIP\nPOWER", (24, 270, 491, 368), (230, 190, 215), (240, 120, 170), (140, 20, 120), (255, 240, 250)),
    7: ("EMPEROR\nDRAGON", (114, 274, 424, 361), (250, 90, 30), (255, 230, 0), (150, 40, 15), (190, 40, 20)),
    8: ("RUSHING RAY\nOF LIGHT", (68, 288, 456, 372), (110, 180, 170), (225, 240, 120), (20, 20, 110), (90, 240, 120)),
    9: ("CAPTIVATING\nMURDER", (64, 270, 464, 368), (195, 110, 170), (250, 130, 190), (110, 20, 50), (255, 205, 235)),
    10: ("MOON'S\nHONOR GUARD", (84, 272, 422, 370), (240, 220, 205), (125, 125, 245), (30, 30, 50), (20, 20, 40)),
    11: ("MOON OF\nSLAUGHTER", (98, 275, 392, 364), (225, 15, 60), (160, 100, 205), (85, 0, 50), (250, 215, 235)),
    12: ("ROAD TO\nYOMA HUNTER!", (18, 283, 490, 370), (95, 75, 175), (90, 20, 90), None, (240, 190, 215)),
    13: ("FULL MOON\nREAPER", (96, 272, 414, 370), (190, 170, 110), (245, 225, 155), (90, 0, 70), (110, 0, 80)),
    14: ("UNCLEAN\nAZURE", (88, 270, 422, 363), (30, 75, 120), (5, 20, 60), None, (225, 250, 255)),
    15: ("TRIFLING\nVERMILION", (86, 268, 436, 380), (235, 35, 35), (200, 20, 20), None, (255, 215, 185)),
    16: ("END OF THE\nTWIN BLACKS", (79, 266, 443, 361), (90, 20, 50), (60, 0, 0), None, (225, 190, 235)),
    17: ("PRISON OF\nDENSE MIST", (93, 268, 432, 368), (200, 180, 30), (235, 225, 50), (60, 0, 40), (50, 0, 35)),
    18: ("UNERRING\nCURSE", (96, 266, 424, 360), (50, 120, 235), (80, 220, 170), None, (70, 5, 25)),
    19: ("CRIMSON\nSACRIFICE", (86, 266, 424, 365), (220, 10, 60), (235, 115, 155), (80, 0, 30), (70, 0, 25)),
    20: ("CICADA SHELL'S\nVERDICT", (60, 270, 452, 366), (150, 30, 25), (20, 90, 150), None, (255, 250, 230)),
    21: ("DRIFTING\nCLOUDS", (134, 268, 386, 372), (255, 170, 100), (255, 50, 30), (10, 0, 60), (10, 0, 60)),
}


def attack_card(number):
    """BACK_00300-00321: the lettering is painted over the art, so it is healed away and covered by the English."""
    text, (left, top, right, bottom), high, low, edge, halo = CARDS[number]

    def draw(img):
        a = np.asarray(img).astype(np.float32)[..., :3]
        at = ((np.arange(img.height) - top) / (bottom - top)).clip(0, 1)[:, None, None]
        fill = np.array(high) * (1 - at) + np.array(low) * at
        if number == 20:        # this one is shaded from side to side
            at = ((np.arange(img.width) - left) / (right - left)).clip(0, 1)[None, :, None]
            fill = np.array(high) * (1 - at) + np.array(low) * at
        found = np.linalg.norm(a - fill, axis=2) < 60
        if edge:
            found |= np.linalg.norm(a - np.array(edge), axis=2) < 50
        else:
            found |= np.linalg.norm(a - np.array(halo), axis=2) < 40
        found &= inside(img, (left, top, right - left, bottom - top))
        heal(img, spread(found, 4), 5)
        put(img, text, (14, 262, 484, 126), face=CINZEL, weight=850, size=52, spacing=0.8, widen=0.86, fill=[high, low],
            edge=edge or halo, edge_width=2.2, glow=halo, glow_width=7)
    return draw


def sealed_icon(img):
    """ETC_00109: the status icon of sealed skills."""
    # 16 pixels are too few for a word, and its neighbours are all pictures: a padlock
    img.paste((55, 45, 45, 255), (100, 52, 116, 68))
    lock = Image.new("L", (16 * SCALE, 16 * SCALE))
    draw = ImageDraw.Draw(lock)
    draw.arc((4 * SCALE, 1 * SCALE, 12 * SCALE, 12 * SCALE), 180, 360, fill=255, width=2 * SCALE)
    draw.rectangle((2.5 * SCALE, 7 * SCALE, 13.5 * SCALE, 14.5 * SCALE), fill=255)
    draw.rectangle((7.2 * SCALE, 9 * SCALE, 8.8 * SCALE, 12.5 * SCALE), fill=0)
    over(img, Image.new("RGB", (16, 16), (26, 149, 79)), grow(lock, SCALE).resize((16, 16), Image.BOX), (100, 52))
    over(img, gradient((16, 16), [(160, 240, 205), (245, 255, 250)]), lock.resize((16, 16), Image.BOX), (100, 52))


def card_screen(img):
    """ETC_00150: the memory card screen."""
    for text, y in (("Choose a file to load", 52), ("Choose a file to save", 83)):
        blend_down(img, (5, y + 3, 313, 21))
        put(img, text, (6, y, 308, 27), size=23)
    erase(img, (290, 322, 200, 28))
    put(img, "Yes", (290, 322, 60, 28), size=22)
    put(img, "No", (410, 322, 76, 28), size=22)


def tutorial_wheel(img):
    """BACK_00101 and 00102: the wheel of feelings."""
    disc_words(img, (("JOY", 256, 111), ("ANGER", 306, 174), ("SORROW", 207, 174), ("PLEASURE", 256, 237)), 17, 34, 0.8)


def tutorial_menu(*names):
    """BACK_00103-00106: pictures of the field menu, with three characters in the party."""
    def draw(img):
        for text, y in (("Status", 125), ("Equip", 149), ("Items", 172), ("Affinity", 196)):
            blend_across(img, (92, y - 8, 68, 16))
            put(img, text, (92, y - 8, 68, 16), size=13)
        for text, y in zip(names, (121, 196, 270)):
            blend_across(img, (240, y - 8, 80, 17))
            put(img, text, (242, y - 8, 120, 17), size=14, fill=[(150, 255, 110), (90, 225, 190)], align="left",
                glow=(25, 60, 95), glow_width=2)
    return draw


def name_screen(whose):
    return lambda img: name_background(img, whose)


def name_background(img, whose):
    """ETC_00205 and 00208: background of the name entry screen."""
    a = np.asarray(img).copy()
    y, x = np.mgrid[:img.height, :img.width]
    # the heading's part of the dark band; next to the character's hair only the white strokes
    heading = (y > 53 - x * 0.325) & (y < 82 - (x - 96) * 0.344) & (x > 66) & (x < 262)
    strokes = heading & spread(a[..., :3].min(axis=2) > 140, 1)
    a[np.where((y < 56) | (x > 100), heading, strokes), :3] = (48, 56, 68)
    img.paste(Image.fromarray(a, "RGBA"))
    slanted(img, "NAME", (82, -16, 170, 104), BLACK, 46)
    slanted(img, "name", (180, -22, 130, 80), (24, 28, 36), 28)
    slanted(img, "name", (165, -24, 130, 80), (140, 146, 152), 28)
    slanted(img, "NAME", (58, -16, 170, 104), WHITE, 46)
    blend_across(img, (236, 66, 252, 22))
    put(img, f"Enter the {whose} name", (236, 63, 252, 28), size=21)
    blend_across(img, (128, 124, 25, 23), (260, 124, 25, 23))
    put(img, "Last", (128, 122, 42, 26), size=20)
    put(img, "First", (260, 122, 40, 26), size=20)


def slanted(img, text, box, colour, size):
    """A word along the heading band. box may start above the image."""
    x, y, w, h = box
    big = Image.new("RGBA", (img.width, img.height + 100))
    big.paste(img, (0, 100))
    put(big, text, (x, y + 100, w, h), size=size, fill=colour, angle=18)
    img.paste(big.crop((0, 100, img.width, img.height + 100)))


RECIPES = {
    "ETC_00105": field_menu, "ETC_00107": feelings, "ETC_00109": sealed_icon, "ETC_00112": shop_heads,
    "ETC_00115": name_buttons, "ETC_00117": system_bar, "ETC_00120": skip_marks, "ETC_00150": card_screen,
    "ETC_00205": name_screen("hero's"), "ETC_00208": name_screen("heroine's"),
    "BACK_00101": tutorial_wheel, "BACK_00102": tutorial_wheel,
    "BACK_00103": tutorial_menu("Hajime Shima", "Madoka Hinomoto", "Atsushi Mido"),
    "BACK_00104": tutorial_menu("Hajime Shima", "Madoka Hinomoto", "Atsushi Mido"),
    "BACK_00105": tutorial_menu("Madoka Hinomoto", "Atsushi Mido", "Kyoko Mishima"),
    "BACK_00106": tutorial_menu("Hajime Shima", "Kyoko Mishima", "Atsushi Mido"),
    **{f"BACK_{300 + n:05d}": attack_card(n) for n in CARDS},
}


@functools.lru_cache(maxsize=None)
def recipes():
    """{image name: function that redraws it}: RECIPES and the painted signs."""
    import signs    # imports this module
    return {**RECIPES, **signs.RECIPES}


def redraw(name, data):
    """The image file `name` (ETC_00105) with its lettering in English."""
    img = picture(data)
    recipes()[name](img)
    return encode(data, img)


def redraw_all(find, names=None):
    """{name: new image file} for every recipe; find(name) gives the original file. Threads: the drawing is mostly
    inside Pillow and OpenCV."""
    names = list(names or recipes())
    game_letters()      # loaded once, before the threads want it
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        return dict(zip(names, pool.map(lambda name: redraw(name, find(name)), names)))


# --- command line -----------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def archive(name):
    import build
    import disc
    import uni2
    return dict(uni2.unpack(disc.read(build.ORIGINAL, f"/UNION/{name}.UNI")))


def original(name):
    where, ident = name.split("_")
    return archive(where)[int(ident)]


def on_green(img):
    back = Image.new("RGBA", img.size, (64, 96, 64, 255))
    back.alpha_composite(img)
    return back.convert("RGB")


def main(argv):
    if len(argv) < 2 or argv[0] not in ("preview", "sheet"):
        sys.exit(__doc__)
    names = argv[2:] or list(recipes())
    for name in names:
        original(name)      # reads each archive once, before the threads want it
    pairs = {name: (picture(original(name)), picture(data)) for name, data in redraw_all(original, names).items()}
    if argv[0] == "preview":
        out = Path(argv[1])
        out.mkdir(parents=True, exist_ok=True)
        for name, (_, new) in pairs.items():
            new.save(out / f"{name}.png")
        return
    width = max(a.width for a, _ in pairs.values())
    sheet = Image.new("RGB", (width * 2 + 4, sum(a.height + 4 for a, _ in pairs.values())))
    y = 0
    for a, b in pairs.values():
        sheet.paste(on_green(a), (0, y))
        sheet.paste(on_green(b), (width + 4, y))
        y += a.height + 4
    sheet.save(argv[1])


if __name__ == "__main__":
    main(sys.argv[1:])
