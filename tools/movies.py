"""movies.py: English credits in the ending movies and the song card of the opening (/PSS/*.PSS).

    python -X utf8 tools/movies.py [NAME...]          build/movies/NAME.PSS, only what is out of date (all five: minutes)
    python -X utf8 tools/movies.py shots NAME F...    build/movies/NAME.png: those frames, original | English

Each changed frame: find the Japanese strokes, heal them away, draw the English from gfx/credits.tsv in the same place
with the same scroll or fade. Then ffmpeg encodes the changed groups of pictures again, at the size they had: every
packet of the PSS stays where it was and the sound is not touched. Layout: docs/re/graphics.md, Movies.
Needs ffmpeg, numpy, opencv-python, Pillow."""
import bisect
import concurrent.futures
import functools
import hashlib
import inspect
import os
import pickle
import subprocess
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import gfx  # noqa: E402

OUT = ROOT / "build/movies"
WIDTH, HEIGHT = 640, 448
FRAME = WIDTH * HEIGHT * 3 // 2
RATE = "30000/1001"
TICK = 3003         # 90 kHz clock per picture
STEADY = 4000000 / 8 * 1001 / 30000     # the movies run at 4 Mbit/s: bytes per picture
# One encode of the whole movie per quantiser, and splice() picks per group: with a bit rate and its cap, ffmpeg ran dry in
# the crossfades (28 dB; this way 38) although the size was the same.
QUANTISERS = (3, 4, 5, 6, 7, 8, 10, 13, 18, 28)
# the original's matrix for predicted blocks, row by row
MATRIX = ("16,17,18,19,20,21,22,23,17,18,19,20,21,22,23,24,18,19,20,21,22,23,24,25,19,20,21,22,23,24,26,27,"
          "20,21,22,23,25,26,27,28,21,22,23,24,26,27,28,30,22,23,24,26,27,28,30,31,23,24,25,27,28,30,31,33")

# --- what each movie shows --------------------------------------------------------------------------------------

# scrolling credits: column of y in credits.tsv, first and last changed frame, and roll y = speed * frame + start + screen y
ROLLS = {"ED_G_S": ("y_short", 220, 3000, 1.51252, -302.536), "ED_G_L": ("y_long", 380, 6330, 0.91254, -319.535)}
# still credits: the stretches with one background
SCENES = {"ED_T_L": ((20, 1480), (1580, 5280)), "ED_T_S": ((140, 3820),)}
FADE = 90           # frames before and after a card in which it may fade
SECOND = 214        # from the roles to the actors' names

# the words typed out on black after ED_G_S: first and last frame of the typing, x, y
TYPED = (
    (3064, 3240, 3210, (("“God sends men meat,", 3068, 3114, 104, 176), ("and the Devil sends cooks.”", 3118, 3190, 104, 234))),
    (3244, 3480, 3448, (("“Then let us, Masak Mavdil, become a", 3253, 3340, 72, 186),
                        ("deeper darkness, one that devours the dark.”", 3343, 3424, 72, 240))),
    (3484, 3700, 3658, (("“When darkness runs rampant, we shall", 3491, 3532, 72, 182),
                        ("become a blacker darkness still: the Abyss.”", 3535, 3620, 72, 232))),
)

# the song card of the opening: first and last frame, (box of the Japanese, English)
SONG = (1976, 2150, (((64, 60, 104, 44), "Theme Song"), ((64, 118, 125, 44), "Sokyu Koro"), ((64, 176, 62, 44), "Vocals:")))


def table(name):
    lines = (ROOT / "gfx" / name).read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, line.split("\t"), strict=True)) for line in lines[1:]]


# --- pictures ---------------------------------------------------------------------------------------------------

def frames(path):
    return np.memmap(path, np.uint8, "r").reshape(-1, FRAME)


def luma(raw):
    return np.array(raw[:WIDTH * HEIGHT]).reshape(HEIGHT, WIDTH)


def split(raw):
    """HxWx3 YUV with full-size colour planes."""
    quarter = WIDTH * HEIGHT // 4
    y = raw[:WIDTH * HEIGHT].reshape(HEIGHT, WIDTH)
    u, v = (raw[WIDTH * HEIGHT + k * quarter:][:quarter].reshape(HEIGHT // 2, WIDTH // 2) for k in (0, 1))
    return np.dstack([y] + [cv2.resize(np.array(p), (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR) for p in (u, v)])


def join(raw, yuv, changed):
    """raw with the changed pixels (HxW booleans) taken from yuv; colour samples no change touches stay as they were."""
    out = np.array(raw)
    y = out[:WIDTH * HEIGHT].reshape(HEIGHT, WIDTH)
    y[changed] = yuv[..., 0][changed]
    small = cv2.resize(changed.astype(np.uint8), (WIDTH // 2, HEIGHT // 2), interpolation=cv2.INTER_AREA) > 0
    small |= changed[::2, ::2] | changed[1::2, ::2] | changed[::2, 1::2] | changed[1::2, 1::2]
    quarter = WIDTH * HEIGHT // 4
    for k in (0, 1):
        plane = out[WIDTH * HEIGHT + k * quarter:][:quarter].reshape(HEIGHT // 2, WIDTH // 2)
        plane[small] = cv2.resize(yuv[..., 1 + k], (WIDTH // 2, HEIGHT // 2), interpolation=cv2.INTER_AREA)[small]
    return out


def sharp(y, radius=6):
    y = y.astype(np.float32)
    return y - cv2.GaussianBlur(y, (0, 0), radius)


def heal(yuv, mask, plate=None):
    """Paint over the mask. With a plate (the same scene without text): the scene may be dimmer or greyer than the plate, so
    the plate is first fitted to the pixels around the mask, and what still differs there is spread softly inwards."""
    if plate is None:
        return cv2.inpaint(yuv, mask.astype(np.uint8), 4, cv2.INPAINT_TELEA)
    ys, xs = np.where(mask)
    box = np.s_[max(0, ys.min() - 40):ys.max() + 41, max(0, xs.min() - 40):xs.max() + 41]
    now, empty, inside = yuv[box].astype(np.float32), plate[box].astype(np.float32), mask[box]
    around = ~inside & cv2.dilate(inside.astype(np.uint8), np.ones((41, 41), np.uint8)).astype(bool)
    fitted = np.empty_like(now)
    for k in range(3):
        x, y = empty[..., k][around], now[..., k][around]
        for _ in range(3):      # what moves in front of the scene falls out of the fit
            slope, level = np.polyfit(x, y, 1) if np.ptp(x) > 4 else (1.0, float(np.mean(y) - np.mean(x)))
            off = np.abs(y - slope * x - level)
            keep = off <= max(2.0, 2.5 * float(np.median(off)))
            x, y = x[keep], y[keep]
        fitted[..., k] = slope * empty[..., k] + level
    hole = inside.astype(np.uint8)

    def grown(picture):
        return np.dstack([cv2.inpaint(picture[..., k].copy(), hole, 4, cv2.INPAINT_TELEA) for k in range(3)])
    # where someone stands in front of the scene, the plate says nothing: there the picture itself is carried inwards
    known = 1 - hole.astype(np.float32)
    apart = np.abs(now - fitted).max(axis=2) * known
    apart = cv2.GaussianBlur(apart, (0, 0), 5) / np.maximum(cv2.GaussianBlur(known, (0, 0), 5), 1e-3)
    front = np.clip((apart - 12) / 16, 0, 1)[..., None]
    back = (fitted + grown(now - fitted)) * (1 - front) + grown(now) * front
    out = yuv.copy()
    out[box][inside] = np.clip(back, 16, 240).round().astype(np.uint8)[inside]
    return out


# --- the English, drawn once as a layer -------------------------------------------------------------------------

class Layer:
    """Lettering on a tall transparent sheet, kept as YUV times alpha, and alpha."""

    def __init__(self, height):
        self.img = Image.new("RGBA", (WIDTH, height))

    def put(self, text, x, y, size=18, width=None, **style):
        style = {"fill": (242, 242, 242), "edge": (18, 20, 40), "edge_width": 1.0, "glow": (18, 20, 40), "glow_width": 3} | style
        room = width or WIDTH - round(x) - 8
        gfx.put(self.img, text, (round(x) - 7, round(y) - 18, room + 14, 36), size=size, align="left", inset=6, **style)

    def finish(self):
        a = np.asarray(self.img).astype(np.float32)
        alpha = a[..., 3:] / 255
        r, g, b = (a[..., k] for k in range(3))
        y = 16 + (65.481 * r + 128.553 * g + 24.966 * b) / 255
        u = 128 + (-37.797 * r - 74.203 * g + 112 * b) / 255
        v = 128 + (112 * r - 93.786 * g - 18.214 * b) / 255
        self.sheet = np.dstack([np.dstack([y, u, v]) * alpha, alpha]).astype(np.float32)
        del self.img
        return self

    def window(self, top=0.0):
        """The part a screen high from row top on; top may be a fraction, or negative."""
        whole = int(np.floor(top))
        lo, hi = max(whole, 0), min(whole + HEIGHT + 1, len(self.sheet))
        part = np.zeros((HEIGHT + 1, WIDTH, 4), np.float32)
        if hi > lo:
            part[lo - whole:hi - whole] = self.sheet[lo:hi]
        t = top - whole
        return part[:-1] * (1 - t) + part[1:] * t if t else part[:-1]


def draw_over(yuv, layer, strength=1.0):
    alpha = layer[..., 3:] * strength
    return np.clip(yuv * (1 - alpha) + layer[..., :3] * strength, 0, 255).round().astype(np.uint8)


def credit_layer(rows, height):
    """rows: (table row, x, y), y as in the original; a row moves down when the one above needs its place."""
    layer = Layer(height)
    def width(text):
        return gfx.lettering(text, gfx.SERIF, 18).width / gfx.SCALE
    names = [width(row["en2"]) for row, _, _ in rows if row["en2"] != "-"]
    second = min(SECOND, WIDTH - 10 - rows[0][1] - max(names, default=0))      # nearer when the card stands far right
    last = -HEIGHT      # the line above
    for row, x, y in rows:
        if y < last + 19:       # the role above took a second line: rows are never set closer than 19.5
            y = last + 32
        two = row["en2"] != "-"
        room = round(second) - 12 if two else None
        role = [row["en"]] if row["en"] != "-" else []
        if two and " / " in row["en"] and width(row["en"]) > room * 1.05:     # too long to squeeze: two lines
            first, _, last = row["en"].partition(" / ")
            role = [first + " /", last]
        for n, part in enumerate(role):
            layer.put(part, x, y + n * 22, width=room)
        if two:
            layer.put(row["en2"], x + second, y)
        last = y + 22 * max(0, len(role) - 1)
    return layer.finish()


# --- one kind of screen each: prepare in every worker, then change one frame ------------------------------------

class Roll:
    """Credits scrolling over the art."""

    def __init__(self, name, movie):
        column, self.first, self.last, self.speed, self.start = ROLLS[name]
        rows = [(row, int(row["x"]), float(row[column])) for row in table("credits.tsv")]
        height = int(rows[-1][2]) + HEIGHT
        # the text is what stays bright at one place of the roll while the art behind it changes
        low = np.full((3, height, WIDTH), 255, np.uint8)
        seen = np.zeros(height, int)
        for f in range(self.first, self.last, 4):
            top = self.top(f)
            whole = int(np.floor(top))
            y = cv2.warpAffine(luma(movie[f]), np.float32([[1, 0, 0], [0, 1, top - whole]]), (WIDTH, HEIGHT))
            lo, hi = max(0, whole + 2), min(height, whole + HEIGHT - 2)
            if hi > lo:
                low[:, lo:hi] = np.sort(np.concatenate([low[:, lo:hi], y[None, lo - whole:hi - whole]]), axis=0)[:3]
                seen[lo:hi] += 1
        steady = low[2]
        ink = (steady > 85) & (sharp(steady) > 9) & (seen > 6)[:, None]
        boxes = np.zeros_like(ink)
        for row, _, y in rows:
            boxes[round(y) - 12:round(y) + 13, 46:410] = True
        self.mask = gfx.spread(ink & boxes, 7)
        self.layer = credit_layer(rows, height)

    def top(self, frame):
        return self.speed * frame + self.start

    def change(self, frame, raw):
        if not self.first <= frame <= self.last:
            return raw
        top = self.top(frame)
        whole = int(np.floor(top))
        mask = np.zeros((HEIGHT, WIDTH), bool)
        for shift in (0, 1):
            lo, hi = max(0, whole + shift), min(len(self.mask), whole + shift + HEIGHT)
            if hi > lo:
                mask[lo - whole - shift:hi - whole - shift] |= self.mask[lo:hi]
        words = self.layer.window(top)
        changed = mask | (words[..., 3] > 0.004)
        if not changed.any():
            return raw
        yuv = split(raw)
        if mask.any():
            yuv = heal(yuv, mask)
        return join(raw, draw_over(yuv, words), changed)


class Typed:
    """Words typed out on black."""

    def __init__(self, name, movie):
        self.cards = []
        for first, last, fade, lines in TYPED:
            style = dict(size=25, fill=(250, 246, 222), edge=(60, 56, 36), edge_width=0.8, glow=(110, 104, 70), glow_width=4)
            layers = []
            for text, start, end, x, y in lines:
                layer = Layer(HEIGHT)
                layer.put(text.replace("“", '"').replace("”", '"'), x, y, **style)
                sheet = layer.finish().window()
                ink = np.where((sheet[..., 3] > 0.5).any(axis=0))[0]
                layers.append((sheet, start, end, ink[0], ink[-1]))
            self.cards.append((first, last, fade, layers))

    def change(self, frame, raw):
        for first, last, fade, layers in self.cards:
            if first <= frame <= last:
                yuv = np.full((HEIGHT, WIDTH, 3), (16, 128, 128), np.uint8)
                strength = min(1.0, max(0.0, 1 - (frame - fade) / 22))
                for sheet, start, end, left, right in layers:
                    edge = left - 10 + (right - left + 30) * (frame - start) / (end - start)
                    shown = np.clip((edge - np.arange(WIDTH)) / 14, 0, 1)[None, :, None]
                    if frame >= start and strength:
                        yuv = draw_over(yuv, (sheet * shown).astype(np.float32), strength)
                return join(raw, yuv, np.ones((HEIGHT, WIDTH), bool))
        return raw


class Cards:
    """Still credits that fade in and out over one background."""

    def __init__(self, name, movie):
        texts = table("credits.tsv")
        self.cards = []
        for card in table("cards.tsv"):
            if card["movie"] != name:
                continue
            first, last, x = int(card["first"]), int(card["last"]), int(card["x"])
            rows = [(texts[int(i)], x, int(y)) for i, y in zip(card["rows"].split(","), card["ys"].split(","), strict=True)]
            shown = np.stack([luma(movie[f]) for f in range(first, last, max(1, (last - first) // 9))])
            usual = np.median(shown, axis=0)
            ink = (usual > 125) & (sharp(usual) > 14)
            boxes = np.zeros_like(ink)
            for row, _, y in rows:
                for text, left in ((row["jp"], x), (row["jp2"], x + 168)):
                    if text != "-":
                        wide = sum(9 if ch < "\x7f" else 16.5 for ch in text)
                        early = 25 if left > x else 5       # the names start a little further left on some cards
                        boxes[max(0, y - 13):y + 14, max(0, left - early):left + round(wide) + 14] = True
            ink &= boxes
            strokes = np.where(ink, sharp(usual), 0).astype(np.float32)
            weight = float((strokes ** 2).sum())
            span = range(max(0, first - FADE), min(len(movie), last + FADE))
            fade = np.array([float((sharp(luma(movie[f])) * strokes).sum()) / weight for f in span])
            fade = np.clip((np.convolve(fade, np.ones(3) / 3, "same") - 0.06) / 0.86, 0, 1)
            # one run around the fully shown part: what comes before and after belongs to other cards
            middle = (first + last) // 2 - span[0]
            low = np.where(fade <= 0.02)[0]
            begin = max(low[low < middle], default=0)
            end = min(low[low > middle], default=len(fade) - 1)
            fade[:begin + 1] = 0
            fade[end:] = 0
            fade[first - span[0]:last - span[0]] = 1
            shadow = np.roll(ink, (4, 4), (0, 1)) | np.roll(ink, (8, 8), (0, 1))    # it falls to the lower right
            self.cards.append(dict(first=first, start=span[0], fade=fade, mask=gfx.spread(ink | shadow, 5),
                                   layer=credit_layer(rows, HEIGHT).window()))
        # the empty background: the usual colour of each point over the frames in which no text lies on it
        for a, b in SCENES[name]:
            samples = []
            for f in range(a, b, (b - a) // 90):
                picture = split(movie[f]).astype(np.float32)
                for card, strength in self.shown(f):
                    picture[card["mask"]] = np.nan
                samples.append(picture)
            with np.errstate(all="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore")
                plate = np.nan_to_num(np.nanmedian(np.stack(samples), axis=0), nan=128).astype(np.int16)
            for card in self.cards:
                if a <= card["first"] <= b:
                    card["plate"] = plate

    def shown(self, frame):
        """[(card, strength)] of the cards on screen, two frames of doubt included."""
        out = []
        for card in self.cards:
            at = frame - card["start"]
            if 0 <= at < len(card["fade"]) and card["fade"][max(0, at - 2):at + 3].max() > 0:
                out.append((card, card["fade"][at]))
        return out

    def change(self, frame, raw):
        shown = self.shown(frame)
        if not shown:
            return raw
        yuv = split(raw)
        mask = np.logical_or.reduce([card["mask"] for card, _ in shown])
        yuv = heal(yuv, mask, shown[0][0]["plate"])
        changed = mask
        for card, strength in shown:
            yuv = draw_over(yuv, card["layer"], strength)
            changed = changed | (card["layer"][..., 3] > 0.004)
        return join(raw, yuv, changed)


class SongCard:
    """The theme song's name in the opening: the Latin half of the card stays."""

    def __init__(self, name, movie):
        self.first, self.last, words = SONG
        usual = np.median(np.stack([split(movie[f]) for f in range(2016, 2100, 6)]), axis=0)
        # brown letters with a cream rim: both differ from the blue art
        warm = (usual[..., 1] < 122) & (usual[..., 2] > 124)
        boxes = np.zeros((HEIGHT, WIDTH), bool)
        layer = Layer(HEIGHT)
        for (x, y, w, h), text in words:
            boxes[y:y + h, x:x + w] = True
            layer.put(text, x + 5, y + h / 2, size=23, width=w - 6, face=gfx.CINZEL, weight=900, fill=(100, 72, 42),
                      edge=(250, 240, 214), edge_width=1.8, glow=(250, 240, 214), glow_width=3)
        self.mask = gfx.spread(warm & boxes, 3) & boxes
        self.layer = layer.finish().window()
        strokes = np.where(self.mask, sharp(usual[..., 1]), 0).astype(np.float32)
        weight = float((strokes ** 2).sum())
        self.fade = {}
        for f in range(self.first, self.last + 1):
            blue = split(movie[f])[..., 1]
            self.fade[f] = float(np.clip((sharp(blue) * strokes).sum() / weight * 1.1 - 0.05, 0, 1))

    def change(self, frame, raw):
        strength = self.fade.get(frame, 0)
        if strength <= 0:
            return raw
        yuv = heal(split(raw), self.mask)
        return join(raw, draw_over(yuv, self.layer, strength), self.mask | (self.layer[..., 3] > 0.004))


SCREENS = {"ED_G_S": (Roll, Typed), "ED_G_L": (Roll,), "ED_T_L": (Cards,), "ED_T_S": (Cards,), "OP": (SongCard,)}


@functools.lru_cache(maxsize=1)
def screens(name, source):
    """The movie and its prepared screens. The preparation reads the whole movie: prepare() leaves it for the workers."""
    ready = source.with_suffix(".pickle")       # only ever our own file: prepare() writes it anew for each run
    if ready.exists():
        return frames(source), pickle.loads(ready.read_bytes())
    movie = frames(source)
    return movie, [kind(name, movie) for kind in SCREENS[name]]


def prepare(name, source):
    ready = source.with_suffix(".pickle")
    ready.unlink(missing_ok=True)
    ready.write_bytes(pickle.dumps(screens(name, source)[1]))
    screens.cache_clear()       # lets go of the movie: Windows deletes no file that is still mapped
    return ready


def changed_frame(name, source, frame):
    movie, kinds = screens(name, source)
    raw = movie[frame]
    for kind in kinds:
        raw = kind.change(frame, raw)
    return raw


def change_block(name, source, target, first, last):
    """Write frames first..last-1 of the English movie; the numbers that really changed."""
    cv2.setNumThreads(1)
    changed = []
    with open(target, "r+b") as f:
        f.seek(first * FRAME)
        for frame in range(first, last):
            new = changed_frame(name, source, frame)
            if not np.array_equal(new, frames(source)[frame]):
                changed.append(frame)
            f.write(np.asarray(new).tobytes())
    return changed


# --- the PSS container ------------------------------------------------------------------------------------------

def packets(data):
    """(offset of the packet, offset of its video bytes, end) of every video packet."""
    out, p = [], 0
    while p + 4 <= len(data) and data[p:p + 3] == b"\0\0\1":
        kind = data[p + 3]
        if kind == 0xBA:
            p += 14 + (data[p + 13] & 7)
        elif kind == 0xB9:
            break
        else:
            end = p + 6 + int.from_bytes(data[p + 4:p + 6], "big")
            if kind == 0xE0:
                out.append((p, p + 9 + data[p + 8], end))
            p = end
    return out


def pictures(video):
    """[(offset of the picture's first start code, group, place in the group, type)] in stored order, and the groups'
    [(offset, first picture shown)]."""
    pics, groups = [], []
    header = None
    p = video.find(b"\0\0\1")
    while p >= 0:
        code = video[p + 3]
        if code in (0xB3, 0xB8) and header is None:
            header = p
        if code == 0xB8:
            groups.append((header, len(pics)))
        if code == 0:
            pics.append((p, len(groups) - 1, video[p + 4] << 2 | video[p + 5] >> 6, video[p + 5] >> 3 & 7))
            header = None
        p = video.find(b"\0\0\1", p + 3)
    return pics, groups


def stamp(lead, ticks):
    return bytes([lead << 4 | (ticks >> 30 & 7) << 1 | 1, ticks >> 22 & 255, (ticks >> 15 & 127) << 1 | 1,
                  ticks >> 7 & 255, (ticks & 127) << 1 | 1])


def refill(data, video):
    """The PSS with `video` in place of its video stream (same length), and the time stamps that go with it."""
    out = bytearray(data)
    spans = packets(data)
    pics, groups = pictures(video)
    starts = [p[0] for p in pics]
    first = spans[0][0]
    raw = data[first + 9:first + 19]
    base = [(raw[k] >> 1 & 7) << 30 | raw[k + 1] << 22 | raw[k + 2] >> 1 << 15 | raw[k + 3] << 7 | raw[k + 4] >> 1
            for k in (0, 5)]
    at = 0
    for start, body, end in spans:
        size = end - body
        out[body:end] = video[at:at + size]
        n = bisect.bisect_left(starts, at)
        if start != first:
            head = b"\xff" * (body - start - 9)
            out[start + 7] = 0
            if n < len(starts) and starts[n] < at + size:
                _, group, place, kind = pics[n]
                shown = base[0] + TICK * (groups[group][1] + place)
                if kind == 3:
                    head = stamp(2, shown) + head[5:]
                    out[start + 7] = 0x80
                else:
                    head = stamp(3, shown) + stamp(1, base[1] + TICK * n) + head[10:]
                    out[start + 7] = 0xC0
            out[start + 9:body] = head
        at += size
    if at != len(video):
        raise ValueError(f"{len(video)} bytes of video for {at} bytes of room")
    return bytes(out)


# --- encoding ---------------------------------------------------------------------------------------------------

def ffmpeg(*args, **kw):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True, **kw)


def encode(raw, first, last, keys, quantiser, out):
    """MPEG-2 of frames first..last-1 of the raw movie at one quantiser, a closed group at each key: [group bytes]."""
    ffmpeg("-f", "rawvideo", "-skip_initial_bytes", first * FRAME, "-pix_fmt", "yuv420p", "-s", f"{WIDTH}x{HEIGHT}",
           "-r", RATE, "-i", raw, "-frames:v", last - first, "-c:v", "mpeg2video", "-aspect", "4:3", "-bf", 2, "-g", 600,
           "-flags", "+cgop", "-sc_threshold", 1000000000, "-q:v", quantiser, "-qmin", 1, "-qmax", 28, "-dc", 8,
           "-intra_vlc", 1, "-non_linear_quant", 1, "-inter_matrix", MATRIX, "-trellis", 1, "-mbd", "rd",
           "-force_key_frames", ",".join(f"{max(0, k - first - 0.5) * 1001 / 30000:.5f}" for k in keys),
           "-colorspace", "smpte170m", "-color_primaries", "smpte170m", "-color_trc", "smpte170m", "-f", "mpeg2video", out)
    new = out.read_bytes()
    new = new[:-4] if new.endswith(b"\0\0\1\xb7") else new
    _, groups = pictures(new)
    if [g[1] + first for g in groups] != list(keys):
        raise ValueError(f"quantiser {quantiser}: the new groups do not start where the old ones do")
    ends = [g[0] for g in groups[1:]] + [len(new)]
    return [new[g[0]:end] for g, end in zip(groups, ends)]


def lead(pics, end):
    """How far the pictures run ahead of a steady stream at worst, in bytes: what the player must have buffered."""
    return max(e - n * STEADY for n, e in enumerate([p[0] for p in pics[1:]] + [end]))


def splice(video, rungs, first, groups, pics, changed):
    """video with the changed groups replaced, from group `first` on. rungs: encode() results, finest first; each group
    takes the finest that ends before the next old group starts and asks no more buffer of the player than the original
    does. A group without a changed frame keeps its old bytes."""
    allowed = lead(pics, len(video))
    ends = [g[0] for g in groups[1:]] + [len(video) - 4]      # the end code stays
    out = bytearray(video[:groups[first][0]])
    used = []
    for n in range(len(rungs[0])):
        start, shown = groups[first + n]
        end = ends[first + n]
        if not any(shown <= f < shown + size_of(groups, first + n, pics) for f in changed):
            out += video[start:end]
            continue
        for k, rung in enumerate(rungs):
            new = rung[n]
            if new[:8] != video[start:start + 8] or (new[11] ^ video[start + 11]) & 3:     # size, shape, which matrices
                raise ValueError("the sequence header differs from the original's")
            new = video[start:start + 12] + new[12:]        # the original's rate and buffer size
            own, _ = pictures(new)
            fits = len(new) <= end - start
            if fits and lead(own, len(new)) + start - shown * STEADY <= allowed:
                break
        else:
            raise ValueError(f"group {first + n}: {len(new)} bytes at the coarsest quantiser, room for {end - start}")
        used.append(k)
        out += new + b"\0" * (end - start - len(new))
    print(f"  {len(used)} groups encoded again, quantisers " + ", ".join(
        f"{QUANTISERS[k]}: {used.count(k)}" for k in sorted(set(used))))
    return bytes(out) + video[len(out):]


def size_of(groups, n, pics):
    return (groups[n + 1][1] if n + 1 < len(groups) else len(pics)) - groups[n][1]


def digest(name, data):
    """Of all a movie is made from; of gfx.py only the lettering, so an edit to a menu picture encodes no movie again."""
    h = hashlib.sha1(data)
    for path in ("tools/movies.py", "gfx/credits.tsv", "gfx/cards.tsv", f"fonts/{gfx.SERIF}", f"fonts/{gfx.CINZEL}"):
        h.update((ROOT / path).read_bytes())
    for part in (gfx.lettering, gfx.grow, gfx.gradient, gfx.put, gfx.over, gfx.spread):
        h.update(inspect.getsource(part).encode())
    h.update(repr((gfx.SERIF, gfx.CINZEL, gfx.SCALE)).encode())
    return h.hexdigest()


def decode(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    source = OUT / f"{name}.src.yuv"
    if not source.exists():
        pss = OUT / f"{name}.src.pss"
        pss.write_bytes(data)
        ffmpeg("-i", pss, "-map", "0:v", "-f", "rawvideo", "-pix_fmt", "yuv420p", source)
        pss.unlink()
    return source


def make(name, data, jobs=6):
    """The English movie (bytes), from the original one; kept in build/movies until something it depends on changes.
    NAME.sha1 records a successful encode, "inputs output": a movie that no longer matches it is encoded again."""
    done, mark = OUT / f"{name}.PSS", OUT / f"{name}.sha1"
    want = digest(name, data)
    if done.exists() and mark.exists():
        kept = done.read_bytes()
        if mark.read_text() == f"{want} {hashlib.sha1(kept).hexdigest()}":
            return kept
    mark.unlink(missing_ok=True)
    print(f"movie {name}: drawing the English credits")
    source, target = decode(name, data), OUT / f"{name}.new.yuv"
    count = len(frames(source))
    ready = prepare(name, source)
    with open(target, "wb") as f:
        f.truncate(count * FRAME)
    step = -(-count // jobs)
    with concurrent.futures.ProcessPoolExecutor(jobs) as pool:
        parts = [pool.submit(change_block, name, source, target, a, min(a + step, count)) for a in range(0, count, step)]
        changed = [f for part in parts for f in part.result()]
    video = b"".join(data[body:end] for _, body, end in packets(data))
    if refill(data, video) != data:
        raise ValueError(f"{name}: the container is not understood")
    pics, groups = pictures(video)
    firsts = [g[1] for g in groups] + [count]
    a = bisect.bisect_right(firsts, changed[0]) - 1
    b = bisect.bisect_right(firsts, changed[-1])
    print(f"  {len(changed)} of {count} frames changed; encoding")
    with concurrent.futures.ThreadPoolExecutor(5) as pool:      # ffmpeg does the work
        rungs = list(pool.map(lambda q: encode(target, firsts[a], firsts[b], firsts[a:b], q, OUT / f"{name}.q{q}.m2v"),
                              QUANTISERS))
    out = refill(data, splice(video, rungs, a, groups, pics, changed))
    done.write_bytes(out)
    mark.write_text(f"{want} {hashlib.sha1(out).hexdigest()}")
    for path in (source, target, ready, *OUT.glob(f"{name}.q*.m2v")):
        path.unlink()
    return out


def movies():
    """{disc path: bytes} of the changed movies."""
    import build
    import disc
    return {f"/PSS/{name}.PSS": make(name, disc.read(build.ORIGINAL, f"/PSS/{name}.PSS")) for name in SCREENS}


def shots(name, numbers):
    import build
    import disc
    source = decode(name, disc.read(build.ORIGINAL, f"/PSS/{name}.PSS"))
    pairs = []
    for n in numbers:
        both = [np.array(frames(source)[n]), np.asarray(changed_frame(name, source, n))]
        pairs.append(np.hstack([cv2.cvtColor(p.reshape(HEIGHT * 3 // 2, WIDTH), cv2.COLOR_YUV2BGR_I420) for p in both]))
    cv2.imwrite(str(OUT / f"{name}.png"), np.vstack(pairs))


def main(argv):
    if argv and argv[0] == "shots":
        return shots(argv[1], [int(a) for a in argv[2:]])
    import build
    import disc
    for name in argv or SCREENS:
        make(name, disc.read(build.ORIGINAL, f"/PSS/{name}.PSS"))


if __name__ == "__main__":
    main(sys.argv[1:])
