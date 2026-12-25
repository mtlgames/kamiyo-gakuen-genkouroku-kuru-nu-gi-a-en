"""marker.py: the marker build: every translatable string shows its id, filled up to a test width.

    python -X utf8 tools/marker.py [--fill 1.0] [--only REGEX] [--set ID=TEXT ...] [--out build/marker.iso]

--fill    target width as a multiple of the group's budget in docs/boxes.tsv (default 1.0; 2 is a stress build)
--only    mark only ids that match; the rest stays Japanese (to bisect a hang)
--set     put TEXT on one id (\\n for a line break), over the marker
--torture every printable character, double spaces and a full line in the first boxes of chapter 1-2 (scene ch_1_2)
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
import textboxes  # noqa: E402
import textio  # noqa: E402

# Every printable character, runs of spaces, a full-width line and the longest speaker name: the first boxes of ch_1_2.
TORTURE = {
    "104:004958": "!\"#$%&'()*+,-./0123456789:;<=>\\n?@ABCDEFGHIJKLMNOPQRS\\nTUVWXYZ[\\]^_`abcdefghijk",
    "104:004ac0": "lmnopqrstuvwxyz{|}~ 100% #1, room #2, 50 %d\\n"
                  "Two  spaces,   three; \u201cquoted\u201d \u2018it\u2019s\u2019 caf\u00e9 <=;:>\\n"
                  "wait\u2014what: this line ends at the 560 pixel edge...|",
    "103:005c14": "Wwwwwwwwwwwwwwwwwwwwwww",
}
FILLER = "The quick brown fox jumps over the lazy dog while seven wizards vex a jolly king. "
OUT = ROOT / "build/marker.iso"
CODE = re.compile(r"(#n|#\w+\[[^\]]*\]|%-?\d*[a-z]|[\x00-\x7f]+|\u3000+)")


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
    limit = limits[textboxes.group(entry)]
    px, lines, max_bytes = limit["px"] * factor, limit["lines"], limit["bytes"] or 95
    if box.startswith("exe_") and textio.fixed_size(int(entry["id"][4:], 16)):
        code = re.match(r"(#\w+\[[^\]]*\])?", jp).group()
        return code + fill(ident[-4:], limits[textboxes.group(entry)]["px"] * factor, table, entry["max"] - len(code))
    if box.startswith("exe_"):  # keep codes, formats and layout spaces; swap each Japanese run
        first = True
        parts = [part for part in CODE.split(jp) if part]
        alone = sum(not CODE.fullmatch(part) for part in parts) == 1  # else columns: keep the Japanese widths

        names = [limits[g]["px"] for g in textboxes.NAMES_IN.get(textboxes.group(entry), ())]
        room = limit["px"] - jp.count("%s") * max(names, default=0)

        def swap(run):
            nonlocal first
            width = (max(room, 100) if alone else min(25 * len(run), limit["px"])) * factor
            prefix, first = (ident + " " if first else ""), False
            around = max(len(line.encode("cp932")) for line in jp.split("#n")) - len(run.encode("cp932"))
            return fill(prefix, max(width, 25), table, max_bytes - around) or run[0]
        return "".join(part if CODE.fullmatch(part) else swap(part) for part in parts)
    if box == "dialogue":
        return "\n".join([fill(f"[{ident}] ", px, table, max_bytes)] + [fill("", px, table, max_bytes)] * (lines - 1))
    if box.endswith("_desc"):
        return "#n".join([fill(ident + " ", px, table, 90)] + [fill("", px, table, 90)] * (lines - 1))
    max_bytes = min(max_bytes, entry.get("max", max_bytes))
    return fill(ident + (" " if max_bytes > 12 else ""), px, table, max_bytes)


def marked(docs, table, factor=1.0, only="", overrides=None):
    limits = textboxes.load()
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
    ap.add_argument("--torture", action="store_true")
    a = ap.parse_args()
    table = engine.widths(disc.read(build.ORIGINAL, build.EXECUTABLE))
    overrides = {**(TORTURE if a.torture else {}), **dict(s.split("=", 1) for s in a.set)}
    docs = marked(build.read_script(), table, a.fill, a.only, overrides)
    out = build.build(a.out.resolve(), docs=docs)
    print(f"{out} sha1 {build.sha1(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
