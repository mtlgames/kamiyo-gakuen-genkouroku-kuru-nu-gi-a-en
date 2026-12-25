"""marker.py: the marker build: every translatable string shows its id, filled up to a test width.

    python -X utf8 tools/marker.py [--fill 1.0] [--only REGEX] [--set ID=TEXT ...] [--out build/marker.iso]

--fill    target width as a multiple of the group's budget in docs/boxes.tsv (default 1.0; 2 is a stress build)
--only    mark only ids that match; the rest stays Japanese (to bisect a hang)
--set     put TEXT on one id (\\n for a line break), over the marker
Ids on screen: 103:00012a = script file and offset, t51n003 = table SCRIPT/51 name 3, x32a660 = executable address."""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import engine  # noqa: E402

FILLER = "The quick brown fox jumps over the lazy dog while seven wizards vex a jolly king. "
OUT = ROOT / "build/marker.iso"
CODE = re.compile(r"(#n|#\w+\[[^\]]*\]|%-?\d*[a-z]|[\x00-\x7f]+|\u3000+)")


def budgets():
    """{group: (pixels per line, lines)} from docs/boxes.tsv's note column ("px=560 lines=3 ...")."""
    out = {}
    path = ROOT / "docs/boxes.tsv"
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            group, _wrap, _max, _shot, note = (line.split("\t") + [""] * 5)[:5]
            px, lines = re.search(r"px=(\d+)", note), re.search(r"lines=(\d+)", note)
            out[group] = (int(px.group(1)) if px else None, int(lines.group(1)) if lines else 1)
    return out


def fill(prefix, px, table, max_bytes):
    """prefix, then filler text, as wide as fits px and max_bytes."""
    text, words = prefix, FILLER * 6
    for ch in words:
        if engine.text_px(table, engine.encode(text + ch)) > px or len(text) + 1 > max_bytes:
            break
        text += ch
    return text.rstrip()


def short_id(entry):
    ident = entry["id"]
    if ident.startswith("exe:"):
        return "x" + ident[4:]
    if "/" in ident:
        where, number, field = ident.split(":")
        return f"t{where.split('/')[1]}{field[0]}{number}"
    return ident


def mark(entry, table, limits, factor):
    ident, box, jp = short_id(entry), entry["box"], entry["jp"]
    px, lines = limits.get(box, (None, 1))
    if box.startswith("exe_"):  # keep codes, formats and layout spaces; swap each Japanese run
        first = True

        def swap(run):
            nonlocal first
            width = 25 * len(run) * factor
            prefix, first = (ident + " " if first else ""), False
            return fill(prefix, max(width, 25), table, 200) or run[0]
        return "".join(part if CODE.fullmatch(part) else swap(part) for part in CODE.split(jp) if part)
    jp_px = max(engine.text_px(table, line.encode("cp932")) for line in jp.replace("#n", "\n").split("\n"))
    px = (px or jp_px * 1.2) * factor
    if box == "dialogue":
        head = fill(f"[{ident}] ", px, table, 95)
        return "\n".join([head] + [fill("", px, table, 95)] * (max(lines, 1) - 1))
    if box.endswith("_desc"):
        rows = max(lines, jp.count("#n") + 1)
        return "#n".join([fill(ident + " ", px, table, 90)] + [fill("", px, table, 90)] * (rows - 1))
    limit = {"speaker": 23, "choice": 54, "place": 43, "default_name": 16}.get(box, entry.get("max", 60))
    return fill(ident + (" " if limit > 12 else ""), px, table, limit) if limit >= 6 else ident[-limit:]


def marked(docs, table, factor=1.0, only="", overrides=None):
    limits = budgets()
    names = {}  # Japanese table and place names, which the executable compares its own copies with
    for doc in docs.values():
        for e in doc:
            if e["box"] == "SCRIPT53_name" or e["box"] == "place":
                names.setdefault(e["jp"], mark(e, table, limits, factor))
    for doc in docs.values():
        for e in doc:
            if only and not re.search(only, e["id"]):
                continue
            same = names.get(e["jp"]) if (e.get("notes") or e["box"] in ("SCRIPT53_name", "place")) else None
            e["en"] = same or mark(e, table, limits, factor)
    for ident, text in (overrides or {}).items():
        hit = [e for doc in docs.values() for e in doc if e["id"] == ident]
        if not hit:
            raise SystemExit(f"marker.py: no entry {ident}")
        hit[0]["en"] = text.replace("\\n", "\n")
    return docs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fill", type=float, default=1.0)
    ap.add_argument("--only", default="")
    ap.add_argument("--set", action="append", default=[], metavar="ID=TEXT")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    table = engine.widths(disc.read(build.ORIGINAL, build.EXECUTABLE))
    docs = marked(build.read_script(), table, a.fill, a.only, dict(s.split("=", 1) for s in a.set))
    out = build.build(a.out.resolve(), docs=docs)
    print(f"{out} sha1 {build.sha1(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
