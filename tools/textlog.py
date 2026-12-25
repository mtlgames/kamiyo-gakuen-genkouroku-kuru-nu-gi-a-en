"""What the game printed, from the textlog.tsv files warp.lua writes (TEXTLOG=1) on the marker build.

textlog.py DIR...            window table: each font window with its place, size, text origin and the ids seen in it
textlog.py --unseen DIR...   executable strings that no log shows, by group
textlog.py --japanese DIR... texts that still contain Japanese, with their window
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import textio  # noqa: E402

ROOT = HERE.parent
ID = re.compile(r"x([0-9a-f]{6})(?![0-9a-f])|t(\d\d+)([nsgd])(\d{3})(?!\d)|(\d{3}:[0-9a-f]{6})")
FIELD = {"n": "name", "d": "desc", "s": "surname", "g": "given"}


def rows(paths):
    """(window, x, y, w, h, text x, text y, scale, text) of every log under the paths."""
    for p in paths:
        p = Path(p)
        for f in sorted(p.rglob("textlog.tsv")) if p.is_dir() else [p]:
            for line in f.read_text(encoding="ascii").splitlines():
                c = line.split("\t")
                if len(c) == 10:
                    yield (c[1], *map(float, c[2:9]), bytes.fromhex(c[9]).decode("cp932", "replace"))


def ids(text):
    """Marker ids in a printed text: 'exe:32b670', 'SCRIPT51_name', 'script'."""
    out = set()
    for m in ID.finditer(text):
        if m[1]:
            out.add("exe:" + m[1])
        elif m[2]:
            out.add(f"t{m[2]}_{FIELD[m[3]]}")
        else:
            out.add("script")
    return out


def main(argv):
    mode = argv.pop(0) if argv and argv[0].startswith("--") else ""
    if not argv:
        sys.exit(__doc__)
    log = list(rows(argv))
    if mode == "--japanese":
        for name, text in sorted({(r[0], r[-1]) for r in log if textio.is_japanese(r[-1])}):
            print(f"{name}\t{text!r}")
        return
    seen = defaultdict(set)
    for r in log:
        for i in ids(r[-1]):
            seen[i].add(r[0])
    if mode == "--unseen":
        groups = defaultdict(list)
        for e in json.loads((ROOT / "script/exe.json").read_text(encoding="utf-8")):
            groups[e["box"]].append((e["id"], e["id"] in seen, e["jp"]))
        for box, es in sorted(groups.items()):
            miss = [f"{i[4:]} {jp[:24]!r}" for i, ok, jp in es if not ok]
            print(f"{box}\t{len(es) - len(miss)}/{len(es)} seen\t" + "; ".join(miss[:12]))
        return
    table = {}
    for r in log:
        t = table.setdefault(re.sub(r"\d+$", "#", r[0]), [r[1:8], set(), 0])
        t[1] |= {i[:7] if i.startswith("exe:") else i for i in ids(r[-1])}
        t[2] += 1
    for name, (geo, found, n) in sorted(table.items()):
        print(name, *(f"{v:g}" for v in geo), n, " ".join(sorted(found)), sep="\t")


if __name__ == "__main__":
    main(sys.argv[1:])
