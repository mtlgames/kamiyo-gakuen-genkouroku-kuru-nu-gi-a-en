"""signs.py: the painted signs in the backgrounds, in English (part of gfx.py's RECIPES; ruling: docs/decisions.md D10).

One sign = clear(): find the strokes in an area, paint over them and return their colour; then write(): letters in that
colour, laid into the sign's own perspective. The night, dusk and burnt versions of a place share one list: the colour
comes from each picture. Corners are texture pixels: top left, top right, bottom right, bottom left of the sign as seen."""
import cv2
import numpy as np
from PIL import Image

import gfx

MARKER = "permanent-marker/PermanentMarker-Regular.ttf"
ZOOM = 4        # the flat drawing of a sign, before it is laid into the picture


def polygon(shape, corners):
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [np.round(corners).astype(np.int32)], 1)
    return mask.astype(bool)


def clear(img, corners, far=40, blur=61, by=2, only=None, even=False, plain=False, darker=False,
          sealed=False):
    """Paint over the strokes in the area; returns their colour for each picture row (HxRGB). far: how much a stroke differs
    from the board. only(rgb): further test for a stroke, where colours share a board; darker: than the board. even: one
    colour for all rows. plain: a light board of one colour, packed with dark strokes: repaint the whole area. sealed: the
    strokes touch the edge of the board, so nothing from beyond the area may bleed in."""
    a = np.asarray(img)
    rgb = a[..., :3].astype(np.int16)
    area = polygon(rgb.shape[:2], corners)
    ys, xs = np.where(area)
    box = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    part, inner = rgb[box], area[box]
    if plain:
        light = part[inner][part[inner].sum(axis=1) >= np.percentile(part[inner].sum(axis=1), 70)]
        board = np.broadcast_to(np.median(light, axis=0).astype(np.int16), part.shape)
    else:
        board = part.copy()
        board[~inner] = np.median(part[inner], axis=0)
        pad = blur // 2
        wide = cv2.copyMakeBorder(board.astype(np.uint8), pad, pad, pad, pad, cv2.BORDER_REFLECT)
        board = cv2.medianBlur(wide, blur)[pad:-pad, pad:-pad].astype(np.int16)
    apart = np.abs(part - board).max(axis=2)
    strokes = (apart > far) & inner
    if only:
        strokes &= only(part)
    if darker:
        strokes &= (board - part).min(axis=2) > 8
    core = strokes & (apart >= np.percentile(apart[strokes], 50))
    colours = np.zeros((img.height, 3))
    if even:
        colours[:] = np.median(part[core], axis=0)
    else:
        rows = np.where(core.any(axis=1))[0]
        middle = np.array([np.median(part[y][core[y]], axis=0) for y in rows])
        for k in range(3):
            smooth = np.convolve(np.pad(middle[:, k], 2, "edge"), np.ones(5) / 5, "valid")
            colours[:, k] = np.interp(np.arange(img.height), rows + ys.min(), smooth)
    if plain:
        flat = a.copy()
        flat[..., :3][area] = board[0, 0]
        img.paste(Image.fromarray(flat, "RGBA"))
    else:
        mask = np.zeros(rgb.shape[:2], bool)
        mask[box] = gfx.spread(strokes, by) & inner
        unknown = mask.copy()
        if sealed:
            near = cv2.dilate(area.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
            unknown |= near & ~area
        healed = cv2.inpaint(a[..., :3].copy(), unknown.astype(np.uint8), 3, cv2.INPAINT_TELEA)
        new = a.copy()
        new[..., :3][mask] = cv2.medianBlur(healed, 5)[mask]        # the median takes out OpenCV's stray dots
        new[..., 3][mask] = 255     # ETC_00201 has see-through pixels inside its black strokes
        img.paste(Image.fromarray(new, "RGBA"))
    return colours


def write(img, corners, text, colours, face=gfx.CINZEL, weight=None, turned=False, mirrored=False, fill=0.9, stretch=1.35,
          strength=0.95, behind=None):
    """Letters filling the area. turned: the line runs down the sign. stretch: how far the letters may be widened or
    narrowed to fill it. behind: HxW booleans of what stands in front of the sign."""
    tl, tr, br, bl = (np.float32(c) for c in corners)
    if turned:
        tl, tr, br, bl = tr, br, bl, tl
    if mirrored:
        tl, tr, br, bl = tr, tl, bl, br
    width = round(ZOOM * (np.linalg.norm(tr - tl) + np.linalg.norm(br - bl)) / 2)
    height = round(ZOOM * (np.linalg.norm(bl - tl) + np.linalg.norm(br - tr)) / 2)
    flat = np.zeros((height, width), np.uint8)
    lines = text.split("\n")
    drawn = [gfx.lettering(line, face, 24, weight) for line in lines]
    _, top, _, bottom = gfx.lettering("Hg" if any(c.islower() for c in text) else "H", face, 24, weight).getbbox()
    room = height * fill / len(lines)
    tall = room if len(lines) == 1 else room * 0.86
    for n, line in enumerate(drawn):
        line = line.crop((0, top, line.width, bottom))
        high = tall
        wide = line.width * high / line.height
        limit = width * fill
        if wide > limit * stretch:      # too long even when narrowed: smaller letters
            high *= limit * stretch / wide
            wide = limit
        else:
            wide = min(max(wide, min(limit, wide * stretch)), limit)
        line = np.asarray(line.resize((max(1, round(wide)), max(1, round(high))), Image.LANCZOS))
        x = (width - line.shape[1]) // 2
        y = round((height - room * len(lines)) / 2 + room * n + (room - high) / 2)
        flat[y:y + line.shape[0], x:x + line.shape[1]] = line[:height - y, :width - x]
    # laid out at ZOOM times the picture and reduced, so thin strokes stay smooth
    turn = cv2.getPerspectiveTransform(np.float32([(0, 0), (width, 0), (width, height), (0, height)]),
                                       np.float32([tl, tr, br, bl]) * ZOOM)
    laid = cv2.warpPerspective(flat, turn, (img.width * ZOOM, img.height * ZOOM), flags=cv2.INTER_LINEAR)
    alpha = cv2.resize(laid, img.size, interpolation=cv2.INTER_AREA).astype(np.float32) / 255 * strength
    if behind is not None:
        alpha[behind] = 0
    a = np.asarray(img).astype(np.float32)
    rgb = a[..., :3] * (1 - alpha[..., None]) + np.broadcast_to(colours[:, None], a[..., :3].shape) * alpha[..., None]
    img.paste(Image.fromarray(np.dstack([rgb, a[..., 3]]).round().astype(np.uint8), "RGBA"))


# tests for a stroke's colour (int16 RGB)
def red(rgb):
    return rgb[..., 0] - rgb[..., 2] > 45


def dark(rgb):
    return rgb.max(axis=2) < 100


def pale(rgb):
    """White paint on red cloth, in light or shadow."""
    return rgb[..., 1] > 0.55 * rgb[..., 0]


# --- the places -------------------------------------------------------------------------------------------------

def school_gate(img, dx=0, dy=0):
    def at(*corners):
        return [(x + dx, y + dy) for x, y in corners]
    ink = clear(img, at((423, 291), (512 - dx, 293), (512 - dx, 333), (423, 330)), far=26, even=True,
                darker=True)
    write(img, at((427, 290), (510 - dx, 292), (510 - dx, 334), (427, 330)), "KAMIYO\nACADEMY", ink * 0.7, weight=800)


def entrance_ceremony(img):
    school_gate(img, 7, -4)
    black = clear(img, [(338, 309), (373, 313), (354, 408), (326, 405)], far=45)
    write(img, [(338, 309), (358, 311), (342, 407), (326, 405)], "ENTRANCE CEREMONY", black, gfx.BARLOW, turned=True)
    write(img, [(358, 311), (372, 313), (355, 408), (342, 407)], "Kamiyo Academy", black, gfx.BARLOW, turned=True, fill=0.75)


def girls_school(img):
    ink = clear(img, [(287, 137), (305, 137), (306, 350), (287, 350)], far=45)
    write(img, [(287, 136), (306, 136), (306, 352), (287, 352)], "KAMIYO GIRLS' SCHOOL", ink, weight=700, turned=True,
          fill=0.92)


def wipe_pane(img, corners, keep=40):
    """Take pale lettering off a pane of glass whose shade only changes from top to bottom: each row gets the colour of its
    darker pixels (the keep-th percentile), smoothed over the rows."""
    a = np.asarray(img).copy()
    area = polygon(a.shape[:2], corners)
    rows = np.where(area.any(axis=1))[0]
    shade = np.array([np.percentile(a[y][area[y]][:, :3], keep, axis=0) for y in rows], np.float32)
    trend = np.stack([np.polyval(np.polyfit(rows, shade[:, k], 2), rows) for k in range(3)], axis=1)
    fill = np.zeros(a.shape[:2] + (3,), np.float32)
    fill[rows] = trend[:, None]
    soft = cv2.GaussianBlur(area.astype(np.float32), (3, 3), 0)[..., None] * area[..., None]
    a[..., :3] = (a[..., :3] * (1 - soft) + np.clip(fill, 0, 255) * soft).round()
    img.paste(Image.fromarray(a, "RGBA"))


def white_dye(rgb):
    """The crest on the blue shop curtain: as good as grey, by day and by night (at 0.62 the cloth at dusk counts too)."""
    return rgb[..., 0] > 0.70 * rgb[..., 2]


def tea_curtain(img, x, y, rx=13.5, ry=23, lean=0, far=8, dye=white_dye):
    """The tea shop's crest: the sign in the ring around x, y; rx, ry: the inside of the ring; lean: how far right its top is."""
    turn = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    ring = [(min(x + rx * np.cos(t) - lean * np.sin(t), 511), y + ry * np.sin(t)) for t in turn]
    ink = clear(img, ring, far=far, only=dye, by=1, even=True)
    # as wide as the ring lets it be; the part beyond the picture's edge is lost, as the crest's is
    wide = Image.new("RGBA", (img.width + 32, img.height))
    wide.paste(img)
    write(wide, [(x - 12, y - 12), (x + 12, y - 12), (x + 12, y + 12), (x - 12, y + 12)], "TEA", ink, MARKER, fill=1)
    img.paste(wide.crop((0, 0, *img.size)))


def telephone(corners, street=False):
    def recipe(img):
        ink = clear(img, corners, far=60, plain=True, even=True)
        write(img, corners, "TELEPHONE", ink, weight=800, fill=0.86, stretch=1.6)
        if street:      # the same words seen from behind, through the pane; and the shop across the street
            wipe_pane(img, [(238, 263), (265, 263), (265, 299), (238, 299)])
            board = [(459, 106), (511, 102), (511, 122), (459, 127)]
            write(img, board, "KAMIMORI", clear(img, board, far=18, darker=True, even=True), weight=800, fill=0.92)
            for x in (451.5, 509.5):
                tea_curtain(img, x, 187)
    return recipe


BOOTH = [(159, 69), (214, 55), (214, 78), (159, 90)]


def embrace(img):
    """Night at the phone booth, with the shops behind the man's shoulder: the board (おみやげ屋) and the tea shop's crest."""
    telephone([(145, 74), (191, 62), (191, 82), (145, 92)])(img)
    board = [(444, 106), (487, 100), (487, 113), (444, 119)]
    ink = clear(img, [(435, 107), (443, 107), (487, 98), (487, 113), (444, 119), (435, 119)], far=7, darker=True, even=True)
    write(img, board, "SOUVENIRS", ink, weight=800, fill=0.94)
    tea_curtain(img, 444.8, 175.4, 11, 19.6, lean=3, far=-1, dye=lambda rgb: rgb[..., 0] > 0.55 * rgb[..., 2])


def ramen_shop(sx=1.0, sy=1.0, dx=0.0, dy=0.0):
    """Kitsukitsu. sx, sy, dx, dy: where this picture shows the same scene."""
    def at(*corners):
        return [(x * sx + dx, y * sy + dy) for x, y in corners]

    def recipe(img):
        banner = at((0, 0), (92, 0), (92, 48), (0, 45))
        write(img, at((3, 6), (100, 12), (100, 46), (3, 40)), "RAMEN", clear(img, banner, far=45, blur=91), MARKER)
        banner = at((133, 0), (372, 0), (372, 71), (133, 59))
        ink = clear(img, banner, far=45, blur=121, by=3, only=pale)
        write(img, at((128, 4), (385, 20), (385, 70), (128, 53)), "KITSUKITSU", ink, MARKER)
        lunch = at((186, 112), (272, 112), (272, 145), (186, 145))
        write(img, at((187, 113), (272, 113), (272, 145), (187, 145)), "LUNCH\nSPECIAL", clear(img, lunch, far=20), MARKER)
        offers = at((186, 159), (274, 159), (274, 195), (186, 195))
        write(img, at((187, 160), (273, 160), (273, 194), (187, 194)), "FREE RICE &\nLARGE NOODLES!", clear(img, offers, far=35),
              MARKER, fill=0.94)
        curtain = at((303, 131), (497, 131), (497, 202), (303, 203))
        ink = clear(img, curtain, far=40, blur=121, by=3, only=pale)
        write(img, at((306, 132), (494, 132), (494, 202), (306, 202)), "RAMEN", ink, MARKER)
        open_plate(img, at)
        can = at((241, 237), (259, 237), (259, 277), (241, 277))
        write(img, can, "KITSUKITSU", clear(img, can, far=40, only=red), MARKER, turned=True)
        buns = at((49.6, 312), (137, 308), (137, 349), (49.6, 354))
        ink = clear(img, buns, far=30, only=red, by=3, sealed=True)
        write(img, at((54, 317), (135, 311), (135, 344), (54, 350)), "TASTY", ink, MARKER)
        buns = at((49.6, 350), (137, 347), (137, 382), (49.6, 390))
        ink = clear(img, buns, far=60, only=dark, by=3, even=True, sealed=True)
        write(img, at((54, 352), (135, 347), (135, 381), (54, 386)), "MEAT BUNS", ink, MARKER)
        take_out(img, at)
        stand = at((0, 291), (29, 291), (29, 312), (0, 312))
        write(img, at((1, 292), (29, 292), (29, 311), (1, 311)), "RAMEN", clear(img, stand, far=40, only=red), MARKER)
        stand = at((0, 317), (30, 317), (30, 419), (0, 419))
        ink = clear(img, stand, far=60, by=3, sealed=True)
        write(img, at((2, 318), (28, 318), (28, 418), (2, 418)), "KITSUKITSU", ink, MARKER, turned=True)
    return recipe


def open_plate(img, at):
    plate = at((272, 212), (293, 212), (293, 273), (272, 273))
    write(img, plate, "OPEN", clear(img, plate, far=50), MARKER, turned=True)


def redder(rgb):
    """Faint red strokes: redder than most of their board, whatever light falls on it."""
    warm = rgb[..., 0] - rgb[..., 2]
    return warm > np.median(warm) + 9


def yellower(rgb):
    """Yellow strokes in a red glare."""
    tint = rgb[..., 1] - rgb[..., 2]
    return tint > np.median(tint) + 9


def take_out(img, at):
    clear(img, at((0, 146), (46, 147), (46, 160), (0, 160)), far=9, only=redder, by=1)     # the half in the shade
    ink = clear(img, at((0, 146), (47, 147), (47, 190), (0, 190)), far=35, only=red, even=True)
    write(img, at((1, 150), (47, 150), (47, 190), (1, 190)), "TAKE-\nOUT", ink, MARKER)


def burnt_ramen_shop(img):
    """Torn and half hidden in smoke: what is left of each sign."""
    def at(*corners):
        return list(corners)
    ink = clear(img, [(0, 10), (97, 10), (97, 58), (0, 58)], far=45, blur=91)
    clear(img, [(0, 1), (97, 1), (97, 58), (0, 52)], far=9, blur=91, only=yellower)
    write(img, [(3, 14), (96, 22), (96, 54), (3, 46)], "RAMEN", ink, MARKER)
    clear(img, [(134, 18), (152, 18), (152, 66), (134, 66)], far=30, only=pale)
    ink = clear(img, [(298, 28), (372, 28), (372, 93), (298, 93)], far=45, blur=91, by=3, only=pale, even=True)
    write(img, [(298, 40), (374, 34), (374, 86), (298, 92)], "TSU", ink, MARKER)

    def torn():
        return np.asarray(img)[..., :3].max(axis=2) < 100
    ink = clear(img, [(186, 112), (272, 118), (272, 143), (186, 143)], far=30, only=red, even=True)
    write(img, [(187, 118), (272, 118), (272, 144), (187, 144)], "LUNCH\nSPECIAL", ink, MARKER, behind=torn())
    ink = clear(img, [(186, 159), (274, 159), (274, 193), (186, 193)], far=35, only=dark, even=True)
    write(img, [(187, 160), (273, 160), (273, 192), (187, 192)], "FREE RICE &\nLARGE NOODLES!", ink, MARKER, fill=0.94,
          behind=torn())
    ink = clear(img, [(302, 138), (396, 150), (396, 212), (302, 218)], far=35, blur=121, by=3, only=pale)
    write(img, [(306, 150), (394, 156), (394, 208), (306, 206)], "RAM", ink, MARKER)
    open_plate(img, at)
    take_out(img, at)
    ink = clear(img, [(0, 293), (31, 293), (31, 319), (0, 319)], far=35, only=red, even=True)
    write(img, [(2, 297), (28, 297), (28, 316), (2, 316)], "RAMEN", ink, MARKER)
    ink = clear(img, [(0, 321), (31, 321), (31, 364), (0, 364)], far=35, even=True)
    write(img, [(3, 322), (26, 322), (26, 364), (3, 364)], "KITSU", ink, MARKER, turned=True)
    ink = clear(img, [(60, 345), (141, 350), (135, 389), (60, 381)], far=25, only=red, by=3, even=True)
    write(img, [(70, 349), (139, 356), (135, 384), (68, 376)], "TASTY", ink, MARKER)
    ink = clear(img, [(59, 379), (134, 387), (128, 421), (59, 414)], far=35, by=3, even=True,
                only=lambda rgb: rgb.max(axis=2) < 120)
    write(img, [(66, 384), (133, 392), (128, 418), (63, 410)], "MEAT BUNS", ink, MARKER)


def noodle_fight(img):
    """The twins eating, with the owner behind them: the signs only show between the figures."""
    lunch = [(50, 49), (134, 49), (134, 80), (50, 79)]
    write(img, [(54, 50), (134, 50), (134, 79), (54, 79)], "LUNCH\nSPECIAL", clear(img, lunch, far=35, only=red), MARKER)
    flag = [(431, 49), (447, 49), (447, 101), (431, 101)]
    ink = clear(img, flag, far=60)
    clear(img, [(434, 95), (448, 95), (448, 109), (434, 109)], far=25, by=1,     # the last stroke, down to the hair
          only=lambda rgb: (rgb[..., 0] > 190) & (rgb[..., 2] > 125))
    write(img, [(430, 50), (448, 50), (448, 101), (430, 101)], "RAMEN", ink, MARKER, turned=True)
    clear(img, [(56, 92), (133, 92), (133, 107), (112, 101), (90, 97), (56, 97)], far=45)
    # the curtain: strokes left and right of the owner, but not the puffs of steam, whose outlines are black
    shape = (img.height, img.width)
    clear(img, [(146, 49), (170, 49), (170, 66), (164, 92), (146, 92)], far=40, blur=91, by=3, only=pale)
    clear(img, [(193, 66), (204, 70), (222, 84), (218, 97), (193, 97)], far=40, blur=91, by=3, only=pale)
    clear(img, [(193, 72), (200, 72), (208, 76), (222, 76), (222, 97), (193, 97)], far=40, blur=91, by=3, only=pale)
    ink = clear(img, [(278, 49), (412, 49), (412, 97), (264, 97), (264, 84), (278, 72)], far=30, blur=121, by=3, only=pale)
    rgb = np.asarray(img)[..., :3].astype(np.int16)
    cloth = (rgb[..., 0] > 1.6 * rgb[..., 1]) & (rgb[..., 0] > 1.25 * rgb[..., 2])
    owner = polygon(shape, [(163, 49), (193, 49), (193, 97), (163, 97)]) | polygon(shape, [(221, 52), (262, 52), (262, 98), (221, 98)])
    behind = gfx.spread(~cloth, 1) | owner
    write(img, [(146, 48), (412, 48), (412, 96), (146, 96)], "RAMEN", ink, MARKER, behind=behind)


def sweet_shop(img):
    banner = [(15, 52), (37, 66), (37, 128), (15, 121)]
    ink = clear(img, banner, far=35)
    write(img, [(15, 46), (25, 53), (25, 128), (15, 124)], "Sweets Parlor", ink, turned=True, weight=700)
    write(img, [(25, 53), (38, 62), (38, 134), (25, 128)], "MARUZEN", ink, turned=True, weight=700)
    plate = [(224, 77), (283, 77), (283, 99), (224, 99)]
    ink = clear(img, plate, far=24)
    write(img, [(224, 76), (283, 76), (283, 84), (224, 84)], "SWEETS PARLOR", ink, weight=800)
    write(img, [(224, 84), (283, 84), (283, 99), (224, 99)], "MARUZEN", ink, weight=800)
    ice = [(465, 230), (489, 230), (489, 249), (480, 251), (479, 255), (473, 255), (472, 251), (465, 251)]
    ink = clear(img, ice, far=40, blur=41, only=lambda rgb: rgb[..., 2] < rgb[..., 0] + 12)     # not the blue waves
    write(img, [(465, 232), (490, 232), (490, 251), (465, 251)], "ICE", ink, MARKER)


def department_store(img):
    plate = [(232, 242), (276, 242), (276, 260), (232, 260)]
    ink = clear(img, plate, far=24)
    write(img, [(212, 241), (296, 241), (296, 260), (212, 260)], "KOSHIMITSU", ink, weight=800)


def upstairs(img):
    """Lettering on the window, read from inside. The view behind it is a blur: each column runs from what is above the
    letters to what is below, bent at the left to meet the rest."""
    x, top, bottom = 193, 61, 192
    a = np.asarray(img).astype(np.float32).copy()
    white = np.median(a[100:120, 205:215, :3].reshape(-1, 3), axis=0)
    above, below = (cv2.GaussianBlur(a[y - 2:y + 3, x:, :3].mean(axis=0)[None], (0, 0), 5)[0] for y in (top - 3, bottom + 2))
    t = np.linspace(0, 1, bottom - top)[:, None, None]
    t = t * t * (3 - 2 * t)
    fill = above[None] * (1 - t) + below[None] * t
    edge = cv2.GaussianBlur(a[top:bottom, x - 4:x - 1, :3].mean(axis=1)[:, None], (0, 0), 3)
    fill += (edge - fill[:, :1]) * np.exp(-np.arange(fill.shape[1]) / 45)[None, :, None]
    noise = np.random.default_rng(1).normal(0, 2.5, fill.shape[:2])[..., None]     # keeps the 256 colours from banding
    a[top:bottom, x:, :3] = np.clip(fill + noise, 0, 255)
    img.paste(Image.fromarray(a.round().astype(np.uint8), "RGBA"))
    line = np.repeat([[70.0, 70.0, 62.0]], img.height, axis=0)
    corners = [(200, 68), (506, 68), (506, 186), (200, 186)]
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        write(img, [(cx + dx, cy + dy) for cx, cy in corners], "2F: 80 SEATS", line, gfx.BARLOW, mirrored=True, strength=0.6)
    write(img, corners, "2F: 80 SEATS", np.repeat([white.astype(float)], img.height, axis=0), gfx.BARLOW, mirrored=True)


# The town map's location cards: ETC_00113 (today), 00114 (Taisho) and 00119 (ruined) hold 128x88 cells, each a
# smaller copy of a background. Cell (row, column): the background, the size it was shrunk to and where the cell starts
# in that (found by matching the pictures).
CARD_CELLS = {
    "ETC_00113": {(0, 1): ("BACK_00007", 128, 97, 0, 0), (1, 1): ("ETC_00201", 128, 88, 0, 0)},
    "ETC_00114": {(0, 1): ("BACK_00036", 128, 97, 0, 0), (0, 3): ("BACK_00051", 128, 97, 0, 0),
                  (1, 0): ("BACK_00064", 128, 97, 0, 0), (1, 2): ("BACK_00066", 128, 97, 0, 0)},
    "ETC_00119": {(0, 1): ("BACK_00025", 128, 97, 0, 0), (1, 1): ("BACK_00059", 134, 102, 3, 1)},
}


def map_cards(cells):
    """Each cell takes over what the redraw of its background changed."""
    def draw(img):
        for (row, col), (source, w, h, x, y) in cells.items():
            before = gfx.picture(gfx.original(source))
            after = before.copy()
            RECIPES[source](after)
            old, new = (np.asarray(p.resize((w, h), Image.LANCZOS).crop((x, y, x + 128, y + 88))).astype(np.int16)
                        for p in (before, after))
            changed = (np.abs(new - old)[..., :3].max(axis=2) > 12).astype(np.uint8)
            mask = Image.fromarray(cv2.dilate(changed, np.ones((3, 3), np.uint8)) * 255, "L")
            img.paste(Image.fromarray(new.astype(np.uint8), "RGBA"), (128 * col, 88 * row), mask)
    return draw


RECIPES = {
    **{name: map_cards(cells) for name, cells in CARD_CELLS.items()},
    "BACK_00007": school_gate, "BACK_00008": school_gate, "BACK_00009": school_gate, "BACK_00025": school_gate,
    "BACK_00010": entrance_ceremony,
    "BACK_00036": girls_school, "BACK_00037": girls_school, "BACK_00038": girls_school,
    **{name: telephone(BOOTH, street=True) for name in ("BACK_00051", "BACK_00052", "BACK_00053")},
    "BACK_00229": embrace,
    "BACK_00057": ramen_shop(), "BACK_00058": ramen_shop(), "BACK_00059": burnt_ramen_shop,
    "ETC_00201": ramen_shop(1.0, 8 / 7, 1.7, 0), "BACK_00203": noodle_fight,
    "BACK_00064": sweet_shop, "BACK_00065": sweet_shop,
    "BACK_00066": department_store, "BACK_00067": department_store, "BACK_00084": upstairs,
}
