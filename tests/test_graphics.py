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


def test_redrawn_rows_match_the_recipes():
    listed = {n for files, status, *_ in rows() if status == "redrawn" for n in names(files)}
    assert listed == set(gfx.recipes()) | {f"/PSS/{name}.PSS" for name in movies.SCREENS}
