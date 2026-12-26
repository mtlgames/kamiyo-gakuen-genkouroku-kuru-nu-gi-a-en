"""docs/graphics.tsv against the code that redraws: no row says "redrawn" without a recipe, and the other way round."""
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


def test_cast_credit_keeps_full_names():
    row = movies.table("credits.tsv")[10]
    assert row["en"] == "Kakeru Yozora / Nobuhiko Sakamoto"
    alpha = movies.credit_layer([(row, 58, 60)], 200).sheet[..., 3]
    assert (alpha[50:70, 58:200] > 0.5).any() and (alpha[74:92, 58:200] > 0.5).any()     # two lines
    assert not (alpha[72:96, 262:] > 0.5).any()      # the actor's name stays beside the first


def test_redrawn_rows_match_the_recipes():
    listed = {n for files, status, *_ in rows() if status == "redrawn" for n in names(files)}
    assert listed == set(gfx.recipes()) | {f"/PSS/{name}.PSS" for name in movies.SCREENS}
