"""tour.py: phase 8's screen tour of the built image: every text box, and every screen of tools/debug/tour.json.

    python -X utf8 tools/tour.py text [103 104 ...]     every box and choice of the script files, through viewer.lua
    python -X utf8 tools/tour.py states                 work/en: the built image's savestates, which `screens` starts from
    python -X utf8 tools/tour.py screens [NAME...] [--jp]   the screens of tour.json; --jp: the original disc, for pairs
    python -X utf8 tools/tour.py pictures [--jp]        every redrawn picture of BACK.UNI, through pictures.lua
    python -X utf8 tools/tour.py graphics               zoomed: the text of every redrawn row of docs/graphics.tsv
    python -X utf8 tools/tour.py fit              letters that `screens` runs show a window dropping at its edge
    python -X utf8 tools/tour.py cover                  build/strings.tsv and the logs textcover.py reads

Contact sheets go to work/qa/tour/ (--jp: work/qa/tour_jp/), raw runs to work/qa/run/. `text` compares what each box
printed with script/ byte by byte and fails on a difference or a box that never showed. Runs start from a cold boot
(savestates keep old text and code) and are skipped when their inputs have not changed. At most 4 emulators."""
import argparse
import functools
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import engine  # noqa: E402
import stcm2  # noqa: E402
import textboxes  # noqa: E402
import textio  # noqa: E402
import uni2  # noqa: E402
from skill import SKILL  # noqa: E402

sys.path.append(f"{SKILL}/scripts")
from pool import run_cmd, run_pool  # noqa: E402

JOBS = 4  # owner's limit for PCSX2 on this PC. Do not raise
QA = ROOT / "work/qa"
RUNS, TOUR, TOUR_JP, COVER = QA / "run", QA / "tour", QA / "tour_jp", QA / "cover"
PLAN = ROOT / "tools/debug/tour.json"
STRINGS = ROOT / "build/strings.tsv"
# Where viewer.lua gets hold of a file: a scene with a speaker or a choice. Else sure1
FIRST_LABEL = {125: "sure15", 126: "sure3_1", 127: "sure46", 128: "sure40", 129: "sure19"}
DEBUG_FILES = (101, 102, 124)  # script/keep_jp.txt
PIECE = 300  # boxes per run
BOX = (0, 262, 640, 462)  # name plate and dialogue window
NAMES = {"#Name[1]": "Shima", "#Name[2]": "Hajime", "#Name[3]": "Okano", "#Name[4]": "Yoko"}  # the game's defaults
NAME = re.compile(r"#Name\[[1-4]\]")
PREFIX = re.compile(rb"^(#(Speed|Effect|Scale)\[[\d.]+\]){0,3}")


def emu(rom, out, frames, variables, scripts, state=None, shots=()):
    cmd = [sys.executable, "-X", "utf8", f"{SKILL}/scripts/emu.py", str(rom), "--out", str(out),
           "--frames", str(frames), "--timeout", str(max(300, frames // 15))]
    for s in scripts:
        cmd += ["--script", str(ROOT / "tools/debug" / s)]
    for v in variables:
        cmd += ["--var", v]
    if state:
        cmd += ["--state-in", str(state)]
    if shots:
        cmd += ["--shots", ",".join(map(str, sorted(shots)))]
    return cmd


def digest(*parts):
    h = hashlib.sha1()
    for p in parts:
        h.update(p.read_bytes() if isinstance(p, Path) else p if isinstance(p, bytes) else str(p).encode())
    return h.hexdigest()


def sheets(tiles, folder, stem, cols, rows, gap=4):
    """Write pages of cols x rows tiles; return [(sheet name, [labels])]."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"{stem}_sheet_*.png"):
        old.unlink()
    out = []
    for start in range(0, len(tiles), cols * rows):
        page = tiles[start:start + cols * rows]
        w, h = page[0][1].size
        img = Image.new("RGB", (cols * (w + gap) - gap, -(-len(page) // cols) * (h + gap) - gap), (64, 0, 64))
        for i, (_label, tile) in enumerate(page):
            img.paste(tile, (i % cols * (w + gap), i // cols * (h + gap)))
        name = f"{stem}_sheet_{start // (cols * rows) + 1:02d}"
        img.save(folder / f"{name}.png")
        out.append((name, [label for label, _ in page]))
    return out


# --- the script files ---------------------------------------------------------------------------------------------

def items_of(data):
    """The items viewer.lua makes of a script file: [(kind, [instruction offsets that hold text], speaker or "")]."""
    _, insns = stcm2.parse(data)
    out, i = [], 0

    def text(x):
        return not x[1] and x[4]
    while i < len(insns):
        x = insns[i]
        if text(x) and x[2] == stcm2.DIALOGUE:
            who = insns[i - 1]
            name = who[4][0][1].split(b"\0")[0] if text(who) and who[2] == 0xd4 else b""
            at = []
            while text(insns[i]) and insns[i][2] == stcm2.DIALOGUE:
                at.append(insns[i][0])
                i += 1
            out.append(("box", at, name))
            continue  # not on to the end of the box: branches share one, and the others' text stands before it
        elif text(x) and x[2] == 0xe7:
            at = []
            while insns[i][2] == 0xe7:
                at.append(insns[i][0])
                i += 1
            out.append(("choice", at, b""))
        i += 1
    return out


def script_files(image):
    items = dict(uni2.unpack(disc.read(image, "/UNION/SCRIPT.UNI")))
    return {n: data for n, data in items.items() if n > 100 and n not in DEBUG_FILES and textio.is_stcm2(data)}


def text_tour(wanted):
    original, built = script_files(build.ORIGINAL), script_files(build.OUTPUT)
    elf = disc.read(build.OUTPUT, build.EXECUTABLE)
    numbers = sorted(n for n in built if not wanted or n in wanted)
    entries = {e["id"]: e for n in numbers
               for e in json.loads((ROOT / f"script/scenario/{n:03d}.json").read_text(encoding="utf-8"))}
    pieces = []
    for n in numbers:
        items = items_of(built[n])
        assert len(items) == len(items_of(original[n])), n
        pieces += [(n, start, min(PIECE, len(items) - start + 1)) for start in range(1, len(items) + 1, PIECE)]

    def folder(p):
        return RUNS / f"text_{p[0]}_{p[1]:04d}"

    def run(p):
        n, start, count = p
        out = folder(p)
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        cmd = emu(build.OUTPUT, out, 6000 + count * 60, [f"SCENE='{n}:{FIRST_LABEL.get(n, 'sure1')}'", f"FROM={start}",
                  f"COUNT={count}", "TEXTLOG=1"], ["warp.lua", "viewer.lua"])
        code = run_cmd(cmd, out / "emu.log", 900)
        log = (out / "log.txt").read_text(encoding="utf-8", errors="replace") if (out / "log.txt").is_file() else ""
        for shot in out.glob("b*.png"):  # a whole frame only where the menu needs it
            if f"SHOWN {int(shot.stem[1:])} " in log and not re.search(rf"^ITEM {int(shot.stem[1:])} choice", log, re.M):
                with Image.open(shot) as im:
                    im.convert("RGB").crop(BOX).save(shot)
        return code or int(f"DONE {count} " not in log)
    # warp.lua only starts the file: what a box shows comes from the image and viewer.lua
    viewer = ROOT / "tools/debug/viewer.lua"
    results = run_pool(pieces, run, workers=JOBS, key=lambda p: digest(p, built[p[0]], elf, viewer),
                       marker=lambda p: folder(p) / "done")
    bad = [f"{p}: the run failed" for p, result in results.items() if result.startswith("FAIL")]

    index = []
    for n in numbers:
        old, new = items_of(original[n]), items_of(built[n])
        boxes, menus = [], []
        for p in [p for p in pieces if p[0] == n]:
            log = (folder(p) / "log.txt").read_text(encoding="utf-8", errors="replace")
            shown = {int(m[1]): m[2] for m in re.finditer(r"^SHOWN (\d+) frame \d+ text (\S*)", log, re.M)}
            for k in range(p[1], p[1] + p[2]):
                kind, at, _who = old[k - 1]
                ids = [f"{n:03d}:{a:06x}" for a in (at[:1] if kind == "box" else at)]
                known = [i for i in ids if i in entries]
                if k not in shown:
                    bad.append(f"{n} item {k} never showed {ids}")
                    continue
                if not known:
                    continue  # a blank line
                if kind == "box":
                    got = PREFIX.sub(b"", bytes.fromhex(shown[k])).removesuffix(b"#n")
                    want = b"#n".join(map(engine.encode, NAME.sub(lambda m: NAMES[m[0]], textio.english(
                        entries[ids[0]])).split("\n")))
                    if got != want:
                        bad.append(f"{ids[0]} printed {got!r}, script/ has {want!r}")
                with Image.open(folder(p) / f"b{k:04d}.png") as im:
                    (boxes if kind == "box" else menus).append((" ".join(ids), im.convert("RGB").copy()))
        assert len(old) == len(new)
        index += [(f"text/{name}", ids) for name, ids in
                  sheets(boxes, TOUR / "text", f"{n}", 2, 9) + sheets(menus, TOUR / "text", f"{n}_choice", 2, 3)]
    keep = {}
    path = TOUR / "text/index.json"
    if path.is_file():
        keep = json.loads(path.read_text(encoding="utf-8"))
        keep = {k: v for k, v in keep.items() if int(k.split("/")[1][:3]) not in numbers}
    path.write_text(json.dumps(keep | dict(index), indent=0), encoding="utf-8", newline="\n")
    print(f"{len(pieces)} runs, {sum(len(ids) for _, ids in index)} items on {len(index)} sheets")
    return bad


# --- the other screens --------------------------------------------------------------------------------------------

def steps(s):
    """ "circle*200 -60 !": press 6 frames then wait 200; -60 only waits; ! shoots. {3 -60 !} is that three times."""
    out = []
    for t in re.sub(r"\{(\d+) ([^}]*)\}", lambda m: f"{m[2]} " * int(m[1]), s).split():
        if t == "!":
            out.append("0 !")
        elif t.startswith("-"):
            out.append(f"{t[1:]} -")
        else:
            button, _, wait = t.partition("*")
            out += [f"6 {button}", f"{wait or 60} -"]
    return ";".join(out)


def screen_tour(wanted, japanese):
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    names = [n for n in plan if (not wanted or n in wanted)
             and not (japanese and ("cycle" in plan[n] or "PLAYER=" in str(plan[n].get("vars"))))]
    unknown = set(wanted) - set(plan)
    if unknown:
        return [f"not in tour.json: {sorted(unknown)}"]
    rom, tour = (build.ORIGINAL, TOUR_JP) if japanese else (build.OUTPUT, TOUR)
    tag = "jp" if japanese else "en"
    image = "original" if japanese else build.sha1(rom)
    warp = ROOT / "tools/debug/warp.lua"
    states = ROOT / ("work/states" if japanese else "work/en")
    made_on = states / "image.sha1"
    if not japanese and (not made_on.is_file() or made_on.read_text(encoding="utf-8").strip() != image):
        return ["work/en holds the savestates of another build: run tools/tour.py states first"]

    def folder(name):
        return RUNS / f"{tag}_{name}"

    def run(name):
        r, out = plan[name], folder(name)
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        variables = ["TEXTLOG=1", *r.get("vars", [])]
        if "view" in r:  # [script file, first item, how many]: its boxes, through viewer.lua
            n, start, count = r["view"]
            variables += [f"SCENE='{n}:{FIRST_LABEL.get(n, 'sure1')}'", f"FROM={start}", f"COUNT={count}"]
            code = run_cmd(emu(rom, out, 6000 + count * 60, variables, ["warp.lua", "viewer.lua"]), out / "emu.log", 900)
            return code or int(len(list(out.glob("b0*.png"))) != count)
        variables.append("AUTOSTOP=1")
        if "scene" in r:
            variables.append(f"SCENE='{r['scene']}'")
        variables += [f"{k.upper()}='{steps(r[k])}'" for k in ("extra", "hunt") if r.get(k)]
        if "cycle" in r:
            (out / "cycle.tsv").write_text("".join(f"{i}\t{w}\t{raw.hex()}\n" for i, w, raw in cycle_lines(r["cycle"])),
                                           encoding="utf-8", newline="\n")
            variables.append(f"CYCLE='{(out / 'cycle.tsv').as_posix()}'")
        state = states / f"{r['state']}.p2s" if "state" in r else None  # "boot": the disc from power-on, no buttons
        code = run_cmd(emu(rom, out, 25000, variables, ["warp.lua", *r.get("also", [])], state=state), out / "emu.log", 900)
        return code or int(len(list(out.glob("[sc]0*.png"))) != expected(r) or bool(hidden(name)))

    def hidden(name):
        """Strings of a cycle that no window printed: the route missed the window they belong to."""
        log = (folder(name) / "log.txt").read_text(encoding="utf-8", errors="replace")
        return re.findall(r"^CYCLED (\S+) prints 0$", log, re.M)

    def expected(r):
        return len(cycle_lines(r["cycle"])) if "cycle" in r else steps(f"{r.get('extra', '')} {r.get('hunt', '')}").count("!")
    results = run_pool(names, run, workers=JOBS,
                       key=lambda n: digest(json.dumps(plan[n]), image, warp, cycle_lines(plan[n].get("cycle", [])),
                                            ROOT / "tools/debug/viewer.lua" if "view" in plan[n] else "",
                                            *[ROOT / "tools/debug" / s for s in plan[n].get("also", [])]),
                       marker=lambda n: folder(n) / "done")
    bad = [f"{n}: the run failed or stopped early" for n, result in results.items() if result.startswith("FAIL")]
    for old in (tour / "screens").glob("*_sheet_*.png"):
        if old.name.rsplit("_sheet_", 1)[0] not in plan:
            old.unlink()
    for name in names:
        r, tiles = plan[name], []
        for path in sorted(folder(name).glob("[scb]0*.png")):
            with Image.open(path) as im:
                tile = im.convert("RGB")
                x, y, w, h = r.get("crop", (0, 0, *tile.size))
                tiles.append((path.stem, tile.crop((x, y, x + w, y + h))))
        if tiles and "cycle" in r:
            w, h = tiles[0][1].size
            sheets(tiles, tour / "screens", name, max(1, 1300 // w), max(1, 1700 // h))
            missed = hidden(name)
            bad += [f"{name}: {len(missed)} did not show, their window is not up: {' '.join(missed[:4])}"] * bool(missed)
        elif tiles:
            sheets(tiles, tour / "screens", name, 2, 2)  # the same grid as its Japanese twin
    print(f"{len(names)} screens ({tag})")
    return bad


@functools.cache
def cycle_sources():
    """(the entries a cycle can show, the character widths)."""
    entries = [e for f in ("tables", "exe", "names") for e in
               json.loads((ROOT / f"script/{f}.json").read_text(encoding="utf-8")) if e.get("en")]
    entries += [e for f in sorted((ROOT / "script/scenario").glob("*.json"))
                for e in json.loads(f.read_text(encoding="utf-8")) if e["box"] == "title" and e.get("en")]
    return entries, engine.widths(disc.read(build.OUTPUT, build.EXECUTABLE))


def save_title(table, text):
    """A chapter title as mcsDrawFrameTitleWindow (asm/engine.asm) puts it in a save file's cell."""
    raw, width, i = engine.encode(text), 0, 0  # in half pixels, as DisplayLength counts
    while i < len(raw):
        double = 0x81 <= raw[i] < 0xA0 or raw[i] >= 0xE0
        width, i = width + (50 if double else int(table[raw[i]] * 2)), i + 1 + double
    return f"#Scale[0.76]#Pos[{167 - ((width >> 2) - (width >> 6))},0]{text}"


def cycle_lines(cycle):
    """[(id, window, bytes)]: every English string of the groups, %s filled with the widest names it can get."""
    if not cycle:
        return []
    entries, table = cycle_sources()
    by_group = {}
    for e in entries:
        by_group.setdefault(textboxes.group(e), []).append(e)
        by_group.setdefault(e["id"], []).append(e)

    def widest(group):
        return max((e["en"] for e in by_group[group]), key=lambda t: engine.text_px(table, engine.encode(t)))
    out = []
    for group, window in cycle:
        for e in by_group[group]:
            if group == "SCRIPT53_name" and e["id"].startswith("exe:"):
                continue  # BtlDataInit and BtlSetBg only compare these with the enemy's name (docs/re/text.md)
            if group == "title" and e["id"].startswith("exe:"):
                continue  # New File, NO DATA, Damaged File: each has its own place, and its own screen in the plan
            box = textboxes.group(e)
            names = textboxes.TWO_NAMES.get(e["id"]) or textboxes.NAMES_IN.get(box, ("SCRIPT50_given",)) * 2
            if box == "battle_log" and e["id"] not in textboxes.TWO_NAMES:
                names = ("SCRIPT53_name",) * 2
            names = iter(names)
            text = e["en"].replace("%s KB", "999 KB")
            text = re.sub(r"%s", lambda _m: widest(next(names)), text)
            text = re.sub(r"%-?0?(\d*)d", lambda m: "9" * int(m[1] or 3), text)
            if window == "check" and "#Scale" not in text:
                text = "#Scale[1]" + text  # else the scale of the question the window was opened with stays on
            if e["box"] == "title":
                text = save_title(table, text)
            out.append((e["id"], window, engine.encode(text)))
    return out


def redrawn_pictures():
    """Numbers in BACK.UNI of the redrawn pictures (docs/graphics.tsv)."""
    out = []
    for line in (ROOT / "docs/graphics.tsv").read_text(encoding="utf-8").splitlines():
        files, status = line.split("\t")[:2]
        m = re.fullmatch(r"BACK_(\d+)(?:-(\d+))?", files)
        if m and status == "redrawn":
            out += range(int(m[1]), int(m[2] or m[1]) + 1)
    return out


def picture_tour(japanese):
    """Every redrawn picture of BACK.UNI, shown by the story's own background command (pictures.lua)."""
    rom, tour, tag = (build.ORIGINAL, TOUR_JP, "jp") if japanese else (build.OUTPUT, TOUR, "en")
    numbers = redrawn_pictures()
    scripts = [ROOT / "tools/debug/pictures.lua", ROOT / "tools/debug/warp.lua"]
    data = disc.read(rom, "/UNION/BACK.UNI")

    def folder(p):
        return RUNS / f"{tag}_picture_{p:05d}"

    def run(p):
        if folder(p).exists():
            shutil.rmtree(folder(p))
        folder(p).mkdir(parents=True)
        cmd = emu(rom, folder(p), 9000, ["SCENE='106:sure1'", f"PIC={p}"], ["warp.lua", "pictures.lua"])
        return run_cmd(cmd, folder(p) / "emu.log", 400) or int(not (folder(p) / f"p{p:05d}.png").is_file())
    results = run_pool(numbers, run, workers=JOBS, key=lambda p: digest(p, data, *scripts),
                       marker=lambda p: folder(p) / "done")
    tiles = []
    for path in sorted(f for p in numbers for f in folder(p).glob("p*.png")):
        with Image.open(path) as im:
            tiles.append((path.stem, im.convert("RGB")))
    if tiles:
        sheets(tiles, tour / "pictures", "back", 2, 2)
    print(f"{len(tiles)} of {len(numbers)} pictures ({tag})")
    return [f"pictures {p}: the run failed or stopped early" for p, r in results.items() if r.startswith("FAIL")]


def changed_places(english, japanese):
    """Boxes (x, y, w, h) of what differs between two shots; changes closer than 24 pixels share a box."""
    a, b = (np.asarray(i.convert("RGB"), np.int16) for i in (english, japanese))
    mask = (np.abs(a - b).max(axis=2) > 40).astype(np.uint8)
    count, labels = cv2.connectedComponents(cv2.dilate(mask, np.ones((25, 25), np.uint8)))
    out = []
    for n in range(1, count):
        ys, xs = np.nonzero((labels == n) & (mask > 0))
        if len(xs) >= 30:  # fewer: noise of the drawing
            # room around it: the ends of dark letters on a dark board differ too little to count
            x, y = max(0, int(xs.min()) - 20), max(0, int(ys.min()) - 16)
            out.append((x, y, min(a.shape[1], int(xs.max()) + 21) - x, min(a.shape[0], int(ys.max()) + 17) - y))
    return sorted(out, key=lambda r: (r[1], r[0]))


def graphics():
    """A zoomed shot of every redrawn row of docs/graphics.tsv, and the same place of the original for its twin sheet.
    The signs of a picture are found by comparing the two; tools/debug/graphics_shots.tsv lists the other rows' places."""
    rows = [line.split("\t")[:2] for line in (ROOT / "docs/graphics.tsv").read_text(encoding="utf-8").splitlines()]
    rows = [files for files, status in rows if status == "redrawn"]
    listed = [line.split("\t") for line in (ROOT / "tools/debug/graphics_shots.tsv").read_text(encoding="utf-8").splitlines()
              if line and not line.startswith("#")]
    bad = [f"graphics_shots.tsv: {row} is no redrawn row of graphics.tsv" for row, *_ in listed if row not in rows]
    tiles, twins, index = [], [], []

    def shot(tag, name):
        path = RUNS / f"{tag}_{name}"
        if not (path.parent / "done").is_file() or not path.is_file():
            raise FileNotFoundError(f"{path.relative_to(ROOT)}: no such shot of a finished run")
        with Image.open(path) as im:
            return im.convert("RGB")

    def zoomed(image, box):
        x, y, w, h = box
        scale = min(636 / w, 476 / h, 4)
        tile = Image.new("RGB", (640, 480), (64, 0, 64))
        tile.paste(image.crop((x, y, x + w, y + h)).resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS))
        return tile

    for row in rows:
        m = re.fullmatch(r"BACK_(\d+)(?:-(\d+))?", row)
        names = [f"picture_{p:05d}/p{p:05d}.png" for p in range(int(m[1]), int(m[2] or m[1]) + 1)] if m else []
        places = [(name, None) for name in names] or [
            (name, [tuple(map(int, box.split(",")))]) for r, name, box in listed if r == row]
        if not places:
            bad.append(f"{row}: no shot listed in tools/debug/graphics_shots.tsv")
        for name, boxes in places:
            try:
                english, original = shot("en", name), shot("jp", name)
            except FileNotFoundError as e:
                bad.append(f"{row}: {e}")
                continue
            boxes = boxes or changed_places(english, original)
            if not boxes:
                bad.append(f"{row}: {name} looks like the original's")
            for box in boxes:
                if english.crop((box[0], box[1], box[0] + box[2], box[1] + box[3])).tobytes() == original.crop(
                        (box[0], box[1], box[0] + box[2], box[1] + box[3])).tobytes():
                    bad.append(f"{row}: {name} {box} looks like the original's")
                tiles.append((row, zoomed(english, box)))
                twins.append((row, zoomed(original, box)))
                index.append(f"{row}\t{name}\t{','.join(map(str, box))}")
    if tiles:
        pages = sheets(tiles, TOUR / "graphics", "graphics", 2, 2)
        sheets(twins, TOUR_JP / "graphics", "graphics", 2, 2)
        where = [f"{page}\t{i + 1}" for page, labels in pages for i in range(len(labels))]
        (TOUR / "graphics/index.tsv").write_text(
            "".join(f"{w}\t{line}\n" for w, line in zip(where, index, strict=True)), encoding="utf-8", newline="\n")
    print(f"{len(tiles)} zoomed places of {len(rows)} redrawn rows")
    return bad


def make_states():
    """work/en: a savestate of every scene of scenes.tsv, from a cold boot of the built image. Skipped when they are its."""
    made_on, image = ROOT / "work/en/image.sha1", build.sha1(build.OUTPUT)
    if made_on.is_file() and made_on.read_text(encoding="utf-8").strip() == image:
        print("work/en is up to date")
        return []
    made_on.unlink(missing_ok=True)  # a run that stops half way leaves states of two images
    def regen(scenes):
        """The names scene_states.py missed."""
        done = subprocess.run([sys.executable, "-X", "utf8", f"{SKILL}/scripts/scene_states.py", "regen", str(scenes),
                               "--rom", str(build.OUTPUT), "--warp", "tools/debug/warp.lua", "--out", "work/en",
                               "--jobs", str(JOBS)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        print(done.stdout[-1500:])
        missed = re.findall(r"^MISS (\w+)", done.stdout, re.M)
        return missed or ["?"] * bool(done.returncode)
    scenes, again = ROOT / "tools/debug/scenes.tsv", ROOT / "work/en/again.tsv"
    code = missed = regen(scenes)
    if missed and "?" not in missed:  # now and then the emulator closes before a savestate is written out: once more
        again.write_text("".join(line for line in scenes.read_text(encoding="utf-8").splitlines(keepends=True)
                                 if line.split("\t")[0] in missed), encoding="utf-8", newline="\n")
        code = regen(again)
    if not code:
        made_on.write_text(image, encoding="utf-8")
    return [f"no savestate of {name}" for name in code]


# --- letters a window drops ---------------------------------------------------------------------------------------

def dropped(table, text, room, scale):
    """The lines of a printed text whose last letter starts past the window's room: the game doesn't draw it."""
    out, x = [], 0
    for line in text.split(b"#n"):
        x = 0
        for part in re.split(rb"(#Pos\[[^\]]*\])", line):
            if part.startswith(b"#Pos["):
                x = float(part[5:-1].split(b",")[0])
                continue
            ink = re.sub(rb"( |#[A-Z][a-z]+\[[^\]]*\])+$", b"", part)
            if not ink:
                continue
            last = 2 if len(ink) > 1 and (0x81 <= ink[-2] < 0xA0 or ink[-2] >= 0xE0) else 1
            if x + engine.text_px(table, ink[:-last], scale) > room:
                out.append(line)
            x += engine.text_px(table, part, scale)
        found = re.findall(rb"#Scale\[([\d.]+)\]", line)
        scale = float(found[-1]) if found else scale
    return out


def screen_runs():
    """The finished run folders of the plan as it is now: a renamed entry leaves its old folder behind."""
    return [RUNS / f"en_{n}" for n in json.loads(PLAN.read_text(encoding="utf-8")) if (RUNS / f"en_{n}/done").is_file()]


def fit():
    """Every text the runs printed, against the size of the window it was printed in (textlog.tsv)."""
    table, bad, seen = engine.widths(disc.read(build.ORIGINAL, build.EXECUTABLE)), {}, 0
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    for path in [f / "textlog.tsv" for f in screen_runs()]:
        entry = plan[path.parent.name[3:]]
        framed = any(v.startswith("FRAME=") for v in entry.get("vars", []))  # another question's frame: only its own count
        own = {t.strip() for _i, _w, t in cycle_lines(entry["cycle"])} if framed else None
        for line in path.read_text(encoding="ascii").splitlines():
            c = line.split("\t")
            if len(c) == 10 and int(c[4]) > 0:  # the memory card windows have no width of their own
                if framed and c[1] == "check" and bytes.fromhex(c[9]).strip() not in own:
                    continue
                seen += 1
                for text in dropped(table, bytes.fromhex(c[9]), int(c[4]) - int(c[6]), float(c[8])):
                    bad.setdefault((c[1], text), f"{path.parent.name}: {c[1]} drops the end of {text!r}")
    print(f"{seen} texts compared with their windows")
    return sorted(bad.values()) or ([] if seen else ["no textlog.tsv: run tools/tour.py screens first"])


# --- text coverage ------------------------------------------------------------------------------------------------

def number(ident):
    return zlib.crc32(ident.encode())


def pattern(text):
    """A printed text that holds this string: codes dropped, %s and %d filled in."""
    plain = re.sub(rb"#(Scale|Speed|Color|Pos|Effect)\[[^\]]*\]", b"", engine.encode(text)).strip()
    parts = re.split(rb"%[-0-9.]*[a-z]|#Name\[\d\]", plain)
    return re.compile(rb".{0,80}?".join(map(re.escape, parts)), re.S)


def cover():
    """build/strings.tsv for textcover.py, and one log per run directory with the ids its windows printed."""
    entries = [e for f in sorted((ROOT / "script").rglob("*.json")) for e in json.loads(f.read_text(encoding="utf-8"))
               if e.get("en")]
    ids = {number(e["id"]): e["id"] for e in entries}
    assert len(ids) == len(entries), "two ids share a number"
    STRINGS.write_text("".join(f"{i}\t{n:x}\n" for n, i in sorted(ids.items(), key=lambda x: x[1])), encoding="utf-8",
                       newline="\n")
    others = [(number(e["id"]), pattern(e["en"])) for e in entries
              if e["box"] not in ("dialogue", "choice") and engine.encode(e["en"]).strip()]
    if COVER.exists():
        shutil.rmtree(COVER)
    index = TOUR / "text/index.json"
    seen = json.loads(index.read_text(encoding="utf-8")) if index.is_file() else {}
    logs = {"text_boxes": {number(i) for labels in seen.values() for label in labels for i in label.split()}}
    for path in [f / "textlog.tsv" for f in screen_runs() + sorted(RUNS.glob("text_*")) if (f / "done").is_file()]:
        printed = set()
        for line in path.read_text(encoding="ascii").splitlines():
            c = line.split("\t")
            if len(c) == 10:
                printed.add(re.sub(rb"#(Scale|Speed|Color|Pos|Effect)\[[^\]]*\]", b"", bytes.fromhex(c[9])))
        blob = b"\0".join(sorted(printed))
        logs[path.parent.name] = {n for n, p in others if p.search(blob)}
    for path in [f / "log.txt" for f in screen_runs()]:  # strings put in their window by warp.lua's CYCLE
        shown = re.findall(r"^CYCLED (\S+) prints [1-9]", path.read_text(encoding="utf-8", errors="replace"), re.M)
        logs.setdefault(path.parent.name, set()).update(map(number, shown))
    for name, found in logs.items():
        (COVER / name).mkdir(parents=True)
        (COVER / name / "log.txt").write_text("".join(f"TEXT {n:x}\n" for n in sorted(found)), encoding="utf-8",
                                              newline="\n")
    print(f"{len(entries)} strings, {len(set().union(*logs.values()))} shown in {len(logs)} runs")
    return []


def main():
    global JOBS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("states", "text", "screens", "pictures", "graphics", "fit", "cover"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jp", action="store_true", help="screens: tour the original disc")
    ap.add_argument("--jobs", type=int, default=JOBS, help=f"at most {JOBS}")
    a = ap.parse_args()
    JOBS = min(JOBS, a.jobs)
    subprocess.run([sys.executable, "--version"], stdin=subprocess.DEVNULL, capture_output=True, check=True)
    if a.what == "text":
        bad = text_tour({int(n) for n in a.names})
    elif a.what == "states":
        bad = make_states()
    elif a.what == "screens":
        bad = screen_tour(a.names, a.jp)
    elif a.what == "pictures":
        bad = picture_tour(a.jp)
    elif a.what == "graphics":
        bad = graphics()
    elif a.what == "fit":
        bad = fit()
    else:
        bad = cover()
    print("\n".join(bad))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
