"""docs/graphics.tsv against the code that redraws: no row says "redrawn" without a recipe, and the other way round."""
import functools
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
pytest.importorskip("cv2")
import gfx  # noqa: E402
import movies  # noqa: E402


def rows():
    lines = (ROOT / "docs/graphics.tsv").read_text(encoding="utf-8").splitlines()
    return [line.split("\t") for line in lines[1:]]


def names(files):
    """BACK_00007-00010 -> four names; /PSS/OP.PSS -> itself."""
    span = re.fullmatch(r"([A-Z]+)_(\d{5})(?:-(\d{5}))?", files)
    if not span:
        return [files]
    return [f"{span[1]}_{n:05d}" for n in range(int(span[2]), int(span[3] or span[2]) + 1)]


def test_every_row_is_decided():
    assert all(len(row) == 4 and row[1] in ("redrawn", "kept") for row in rows())


def test_baked_lettering_uses_listed_fonts_only(monkeypatch):
    """Every font file is listed with its licence, and no lettering comes from anywhere else (the game's own glyphs)."""
    listed = {line.split("`")[1].removeprefix("fonts/") for line in (ROOT / "docs/fonts.md").read_text(encoding="utf-8")
              .splitlines() if line.startswith("| `fonts/")}
    assert listed == {p.relative_to(ROOT / "fonts").as_posix() for p in (ROOT / "fonts").rglob("*.ttf")}
    for face in listed:
        assert any(p.suffix == ".txt" for p in (ROOT / "fonts" / face).parent.iterdir()), f"{face}: no licence text"
    used = set()
    opened = gfx.ImageFont.truetype

    def truetype(path, size):
        used.add(Path(path).relative_to(ROOT / "fonts").as_posix())
        return opened(path, size)
    monkeypatch.setattr(gfx.ImageFont, "truetype", truetype)
    for name in ("ETC_00105", "ETC_00112", "ETC_00117"):
        gfx.recipes()[name](gfx.Image.new("RGBA", (512, 256)))
    movies.credit_layer([(movies.table("credits.tsv")[10], 58, 60)], 200)
    assert used and used <= listed


def test_shop_heading_splits_where_the_sell_list_cuts_it():
    """ShopMojiIconDraw draws 36 pixels from x = 172 (0xac) in the sell lists: HELD whole, nothing of EQUIPPED."""
    img = gfx.Image.new("RGBA", (256, 128))
    gfx.shop_heads(img)
    ink = (gfx.np.asarray(img)[48:64, :, 3] > 100).any(axis=0)
    assert ink[128:172].any() and ink[175:208].any()
    assert not ink[172:174].any() and not ink[208:].any()


def test_status_tab_shows_nothing_of_equip():
    """The game cuts the Status tab out up to column 99: the first strokes of Equip once showed as two dots in it."""
    img = gfx.Image.new("RGBA", (512, 256))
    gfx.field_menu(img)
    ink = (gfx.np.asarray(img)[0:16, :, 3] > 0).any(axis=0)
    assert ink[26:74].any() and ink[101:142].any() and not ink[90:101].any()


def test_cast_credit_keeps_full_names():
    row = movies.table("credits.tsv")[10]
    assert row["en"] == "Kakeru Yozora / Nobuhiko Sakamoto"
    alpha = movies.credit_layer([(row, 58, 60)], 200).sheet[..., 3]
    assert (alpha[50:70, 58:200] > 0.5).any() and (alpha[74:92, 58:200] > 0.5).any()     # two lines
    assert not (alpha[72:96, 262:] > 0.5).any()      # the actor's name stays beside the first


def credit_screens():
    """[(name, rows as credit_layer takes them, height)] of every whole card and both rolls."""
    texts = movies.table("credits.tsv")
    out = [(f"{c['movie']} {c['first']} x={c['x']}",
            [(texts[int(i)], int(c["x"]), int(y)) for i, y in zip(c["rows"].split(","), c["ys"].split(","), strict=True)],
            movies.HEIGHT) for c in movies.table("cards.tsv")]
    for name, (column, *_) in movies.ROLLS.items():
        rows = [(row, int(row["x"]), float(row[column])) for row in texts]
        out.append((name, rows, int(rows[-1][2]) + movies.HEIGHT))
    return out


def test_credit_lines_never_touch(monkeypatch):
    """Every line of a whole card or roll, drawn alone, shares no lettered pixel with another and stays on the sheet."""
    put, drawn = movies.Layer.put, []

    @functools.cache        # the cards and rolls share most lines
    def letters(text, x, width):
        alone = movies.Layer(80)
        put(alone, text, x, 40, width=width)
        return gfx.np.asarray(alone.img).min(axis=2) > 128      # the light letters: their dark outlines may meet

    def record(self, text, x, y, width=None):
        top, ink = round(y) - 40, letters(text, x, width)
        ys = gfx.np.where(ink.any(axis=1))[0]
        drawn.append((text, top + ys[0], top + ys[-1], top, ink))
    monkeypatch.setattr(movies.Layer, "put", record)
    monkeypatch.setattr(movies.Layer, "finish", lambda self: self)      # not needed, and slow for a whole roll
    for name, rows, height in credit_screens():
        drawn.clear()
        movies.credit_layer(rows, height)
        assert len(drawn) >= sum((r["en"] != "-") + (r["en2"] != "-") for r, _, _ in rows)
        for n, (text, y0, y1, top, ink) in enumerate(drawn):
            assert 0 <= y0 and y1 < height - 8, f"{name}: {text} leaves the picture"
            for other, *_, top2, ink2 in drawn[:n]:
                if abs(top - top2) < 80:
                    a, b = max(top, top2), min(top, top2) + 80
                    assert not (ink[a - top:b - top] & ink2[a - top2:b - top2]).any(), f"{name}: {other} / {text}"


def test_wrapped_roles_keep_the_actor_on_their_first_line():
    """The first card of both Taisho endings: two roles of two lines each, below each other."""
    cards = [(name, rows) for name, rows, _ in credit_screens() if name.startswith("ED_T") and rows[0][0]["en"] == "Cast"]
    assert len([rows for _, rows in cards if len(rows) == 3]) == 2
    for name, rows in cards:
        if len(rows) == 3:
            ink = movies.credit_layer(rows, movies.HEIGHT).sheet[..., 3] > 0.5
            roles, actors = ink[:, 337:478].any(axis=1), ink[:, 490:].any(axis=1)
            assert all(roles[y - 5:y + 6].any() for y in (245, 267, 299, 321)), name
            assert actors[240:251].any() and actors[294:305].any(), name
            assert not actors[262:286].any() and not actors[316:].any(), name


def test_redrawn_rows_match_the_recipes():
    listed = {n for files, status, *_ in rows() if status == "redrawn" for n in names(files)}
    assert listed == set(gfx.recipes()) | {f"/PSS/{name}.PSS" for name in movies.SCREENS}
