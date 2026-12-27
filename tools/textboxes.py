"""textboxes.py: which measured box each script entry is drawn in, and the width gate (docs/boxes.tsv).

    python -X utf8 tools/textboxes.py            exit 0 only if every entry has a group with a measured box and a proof
                                                 shot, and every text fits its box (the check of phase 5)
    python -X utf8 tools/textboxes.py --list     groups with their widest Japanese and English line
    python -X utf8 tools/textboxes.py --overflow every line wider than its box

docs/boxes.tsv columns: group, wrap (always px here), pixels per line, shot, note. The note holds lines= (most lines),
bytes= (longest line the code takes), over= (how many Japanese strings are wider than the box in the original),
scale= (what the windows of the group draw a string without its own #Scale at; a list when they differ).

Widths are screen pixels as the game's pen moves: every character is scaled and rounded on its own (engine.text_px), and
a box of P pixels drawn at scale s has P * s of them."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import engine  # noqa: E402

BOXES = ROOT / "docs/boxes.tsv"
TEXT = ROOT / "work/boxes_text.tsv"
COLUMNS = re.compile(r"\u3000+|#Pos\[[^\]]*\]")  # layout inside one string: columns the English sets again

# Executable strings by address: (first, last, group). The first match wins, before the function table below.
BY_ADDRESS = (
    (0x226ef0, 0x226f70, "map_menu"), (0x227640, 0x227720, "stat_label"), (0x227960, 0x227960, "SCRIPT54_name"),
    (0x32a5c0, 0x32a5f0, "option_info"), (0x32a660, 0x32a660, "prompt_reset"),
    (0x332e60, 0x332e60, "prompt_title"), (0x332e90, 0x332e90, "prompt_names"), (0x333db0, 0x333db0, "prompt_story"),
    (0x32a6e8, 0x32a6e8, "option_label"), (0x32a728, 0x32a728, "option_label"), (0x32a750, 0x32a750, "option_label"),
    (0x32a6f0, 0x32a6f0, "option_slider"), (0x32a7b0, 0x32a7b0, "option_slider"),
    (0x32a7d8, 0x32a7f8, "option_label"), (0x32a818, 0x32a820, "option_info"), (0x32a870, 0x32a870, "option_label"),
    (0x32a868, 0x32a878, "option_info"),
    (0x32a6d0, 0x32a6d0, "option_label"), (0x32a7a0, 0x32a7a0, "option_wide"), (0x32a848, 0x32a858, "option_wide"),
    (0x32a888, 0x32a888, "option_mode"), (0x32a8c0, 0x32a8c0, "option_label"), (0x32a900, 0x32a900, "option_label"),
    (0x32a940, 0x32a940, "option_wide"), (0x32a990, 0x32a990, "option_wide"),
    (0x32a9d8, 0x32a9d8, "option_label"), (0x32aa20, 0x32aa20, "option_label"), (0x32aa68, 0x32aa68, "option_label"),
    (0x32aa10, 0x32aa18, "option_mark"), (0x32aa58, 0x32aa60, "option_mark"),
    (0x32aac8, 0x32aad8, "option_menu"), (0x32ab10, 0x32ab10, "option_menu"), (0x32ab48, 0x32ab48, "option_label"),
    (0x32ab70, 0x32ab70, "option_cancel"), (0x32a600, 0x32abe0, "option_info"),
    (0x32c0f0, 0x32c0f0, "map_prompt"), (0x32c1a0, 0x32c1a0, "battle_prompt"), (0x32c1b0, 0x32c1b8, "battle_yesno"),
    (0x32c760, 0x32c760, "key_item_desc"), (0x32c7b0, 0x32c7b0, "key_item_desc"),
    (0x32c800, 0x32c800, "key_item_desc"), (0x32c840, 0x32c840, "key_item_desc"),
    (0x32c890, 0x32c890, "key_item_desc"), (0x32c920, 0x32c920, "key_item_desc"),
    (0x32c970, 0x32c970, "key_item_desc"), (0x32c9c0, 0x32c9c0, "key_item_desc"),
    (0x32ca10, 0x32ca10, "key_item_desc"), (0x32c748, 0x32ca10, "key_item_name"),
    (0x32cd90, 0x32ce30, "item_none"),
    (0x32d230, 0x32d230, "place"), (0x32d278, 0x32d278, "place"), (0x32d250, 0x32d290, "place_split"),
    (0x32d3a0, 0x32d3a0, "map_prompt"), (0x32d598, 0x32d690, "backlog"),
    (0x32d700, 0x32d700, "shop_menu"), (0x32d730, 0x32d730, "shop_kind"), (0x32d830, 0x32d8c0, "shop_header"),
    (0x32de00, 0x32de00, "SCRIPT54_desc"), (0x32e0e0, 0x32e0e0, "SCRIPT54_desc"),
    (0x32e4c0, 0x32ff20, "affinity_text"), (0x32ffa0, 0x330a98, "weapon"), (0x330ae0, 0x330b20, "map_prompt"),
    (0x330ca0, 0x330dd8, "SCRIPT54_name"), (0x330e80, 0x330e80, "status_type"),
    (0x331070, 0x331070, "stone_title"), (0x3310e0, 0x331180, "stone_prompt"), (0x3313e0, 0x331418, "stone_info"),
    (0x3339a0, 0x333ac0, "option_menu"), (0x333ad0, 0x333c00, "option_info"),
    (0x334040, 0x336040, "card_message"), (0x336140, 0x336180, "title"), (0x3361e0, 0x336220, "card_date"),
)
BY_FUNCTION = {
    "BtlEnemyAction": "battle_log", "BtlModeProc": "battle_log", "BtlPlayerAction": "battle_log",
    "BtlSelectProc": "battle_log", "BtlStatusCheck": "battle_log", "ItemActionProc": "battle_log",
    "SkillActionProc": "battle_log", "UniActionProc": "battle_log",
    "BtlDataInit": "SCRIPT53_name", "BtlSetBg": "SCRIPT53_name", "BtlResultExMake": "bonus",
    "AD_AdvSelectWinMake": "choice", "AD_AdvSubProc": "prompt",
    "AD_CheckWinMake": "prompt_yesno",
    # Never seen on screen: a default value, a flag name, the save's name in the console's browser.
    "AD_GameInit": "unseen", "Mode_ResultInit": "unseen", "McWriteIconSysFile": "unseen",
    "STCM2_cglib_movie_set": "unseen",
}


# The names a %s of the group can be: the widest one counts as part of the line.
NAMES_IN = {"battle_log": ("SCRIPT50_given", "SCRIPT53_name"), "stone_prompt": ("SCRIPT51_name",),
            "option_info": ("option_wide",)}
# Messages with two names: an enemy attacks or beats a member, a member uses an item.
TWO_NAMES = {"exe:32ba20": ("SCRIPT53_name", "SCRIPT50_given"), "exe:32ba40": ("SCRIPT53_name", "SCRIPT50_given"),
             "exe:32cc40": ("SCRIPT50_given", "SCRIPT52_name"),
             # option help lines put together from two other strings
             "exe:32a800": ("exe:32a818", "exe:32a868"), "exe:32a830": ("exe:32a878", "exe:32a868")}


def group(entry):
    """The box group of a script entry, a key of docs/boxes.tsv. KeyError: no box measured for it."""
    if not entry["box"].startswith("exe_"):
        return entry["box"]
    va = int(entry["id"][4:], 16)
    for first, last, name in BY_ADDRESS:
        if first <= va <= last:
            return name
    return BY_FUNCTION[entry["box"][4:]]


def load(path=BOXES):
    """{group: {"px", "lines", "bytes", "over", "shot"}}"""
    out = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, _wrap, px, shot, note = line.split("\t")
            num = {k: int(v) for k, v in re.findall(r"\b(lines|bytes|over)=(\d+)", note)}
            scales = re.search(r"\bscale=([\d.,]+)", note)
            out[name] = {"px": int(px), "lines": num.get("lines", 1), "bytes": num.get("bytes"),
                         "over": num.get("over", 0), "shot": shot,
                         "scales": [float(s) for s in scales[1].split(",")] if scales else [1.0]}
    return out


def lines_of(text):
    """The drawn lines of a text; columns set apart by full-width spaces or #Pos count on their own."""
    return [part for line in text.replace("#n", "\n").rstrip("\n").split("\n") for part in COLUMNS.split(line)]


def japanese(text):
    return text.encode("cp932")


SCALE = re.compile(r"#Scale\[([\d.]+)\]")
SCALED = {"dialogue": 1.0, "place": 1.0, "weapon": 0.85, "stat_label": 0.85}  # groups whose English may set a #Scale of its own
PLAYER_NAME = re.compile(r"#Name\[\d\]")


def own_scale(text):
    """The first #Scale a string sets, or None."""
    m = SCALE.search(text)
    return float(m[1]) if m else None


def bases(entry, boxes):
    """The scales the windows draw this entry at when it sets none: its box's pixels are counted at these."""
    name = group(entry)
    own = SCALED.get(name) or own_scale(entry["jp"])
    return [own] if own else boxes[name]["scales"]


def name_widths(entries, table, lang="en"):
    """{group: {encoded name, ...}} for the groups a %s can stand for (NAMES_IN), English where there is any."""
    wanted = {g for groups in (*NAMES_IN.values(), *TWO_NAMES.values()) for g in groups}
    out = {}
    for e in entries:
        for name in {group(e), e["id"]} & wanted:
            text = e.get("en") if lang == "en" else ""
            encode = engine.encode if text else japanese
            out.setdefault(name, set()).update(encode(part) for part in lines_of(text or e["jp"]))
    return out


def name_px(names, table, groups, scale):
    """The widest name any of the groups can put in a %s, drawn at `scale`. A party member's given name may be the one
    the player typed."""
    found = [engine.text_px(table, raw, scale) for g in groups for raw in names.get(g, ())]
    found += [engine.name_px(table, scale) for g in groups if g == "SCRIPT50_given"]
    return max(found, default=0)


def inside_px(entry, names, table, scale):
    """Pixels each %s of the entry is drawn as, at `scale`."""
    if entry["id"] in TWO_NAMES:  # two different names: counted once per %s
        return sum(name_px(names, table, (g,), scale) for g in TWO_NAMES[entry["id"]]) / 2
    return name_px(names, table, NAMES_IN.get(group(entry), ()), scale)


def drawn(table, text, encode, scale, inside=0):
    """Pixels of the widest line, drawn from `scale` (or the string's first #Scale), with %d as three digits (%02d as
    two), %s as `inside` pixels and #Name[n] as the widest name the player can type."""
    scale = own_scale(text) or scale

    def one(part):
        text = re.sub(r"%-?0?(\d*)d", lambda m: "9" * int(m.group(1) or 3), part)
        rest = PLAYER_NAME.sub("", re.sub(r"%-?\d*[a-z]", "", text))
        return (engine.text_px(table, encode(rest), scale) + inside * len(re.findall(r"%s", text))
                + len(PLAYER_NAME.findall(text)) * engine.name_px(table, scale))
    return max(one(part) for part in lines_of(text))


def measure(entry, text, encode, boxes, table, names):
    """(fits, width in the box's own pixels) of one string of the entry, at the worst of its windows' scales."""
    out = []
    for base in bases(entry, boxes):
        px = drawn(table, text, encode, base, inside_px(entry, names, table, own_scale(text) or base))
        out.append((px <= boxes[group(entry)]["px"] * base + 1e-6, px / base))
    return all(fits for fits, _px in out), max(px for _fits, px in out)


def english_problems(entry, en, boxes, table, names):
    """What stops one English text from fitting its box: pixels, lines, bytes. names: name_widths()."""
    name = group(entry)
    box, out = boxes[name], []
    rows = en.replace("#n", "\n").rstrip("\n").split("\n")
    if len(rows) > box["lines"]:
        out.append(f"{len(rows)} lines, {name} shows {box['lines']}")
    fits, px = measure(entry, en, engine.encode, boxes, table, names)
    if not fits:
        out.append(f"{px:.1f} px, {name} takes {box['px']}")
    longest = max(len(engine.encode(row)) for row in rows)
    if box["bytes"] and longest > box["bytes"]:
        out.append(f"{longest} bytes, {name} takes {box['bytes']}")
    return out


def problems(entries, boxes, table):
    """(messages, {group: [widest jp, widest en, entries, Japanese strings wider than the box]})"""
    out, stats, grouped = [], {}, []
    for e in entries:
        try:
            name = group(e)
            boxes[name]
        except KeyError as err:
            out.append(f"{e['id']}: no measured box for {err}")
            continue
        grouped.append((e, name))

    names = {lang: name_widths([e for e, _name in grouped], table, lang) for lang in ("jp", "en")}
    for e, name in grouped:
        box = boxes[name]
        s = stats.setdefault(name, [0, 0, 0, []])
        s[2] += 1
        fits, jp = measure(e, e["jp"], japanese, boxes, table, names["jp"])
        s[0] = max(s[0], jp)
        if not fits:
            s[3].append((e["id"], jp))
        count = e["jp"].replace("#n", "\n").rstrip("\n").count("\n") + 1
        if count > box["lines"]:
            out.append(f"{e['id']}: {count} lines, {name} shows {box['lines']}")
        if e.get("en"):
            s[1] = max(s[1], measure(e, e["en"], engine.encode, boxes, table, names["en"])[1])
            out += [f"{e['id']}: {p}" for p in english_problems(e, e["en"], boxes, table, names["en"])]
    # Names the code compares: the executable's copy must read the same as the table's or the map's.
    table_names = {e["jp"]: e for e in entries if e["box"] in ("SCRIPT53_name", "place")}
    for e in entries:
        other = table_names.get(e["jp"]) if e.get("notes", "").startswith("the code compares") else None
        if other and (e.get("en") or "") != (other.get("en") or ""):
            out.append(f"{e['id']}: the code compares this name with {other['id']}: their English must be the same")
    for name, box in boxes.items():
        found = len(stats.get(name, [0, 0, 0, []])[3])
        if name not in stats:
            out.append(f"{name}: no entry uses this box")
        elif found != box["over"]:
            out.append(f"{name}: {found} Japanese strings are wider than {box['px']} px, the note says {box['over']}")
    return out, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--overflow", action="store_true")
    a = ap.parse_args()
    entries = [e for doc in build.read_script().values() for e in doc]
    boxes = load()
    bad, stats = problems(entries, boxes, engine.widths(disc.read(build.ORIGINAL, build.EXECUTABLE)))
    if a.list or a.overflow:
        for name, (jp, en, n, over) in sorted(stats.items()):
            print(f"{name}\t{n} entries\tbox {boxes[name]['px']}\tjp {jp:g}\ten {en:g}\tover {len(over)}")
            if a.overflow:
                print("".join(f"  {ident} {px:g}\n" for ident, px in over), end="")
    TEXT.parent.mkdir(exist_ok=True)
    flat = [(e["id"], group(e), e["jp"], e.get("en") or "") for e in entries if not bad]
    TEXT.write_text("".join("\t".join(c.replace("\n", "\\n").replace("\t", " ") for c in row) + "\n" for row in flat),
                    encoding="utf-8", newline="\n")
    for line in bad[:60]:
        print(line)
    print(f"{len(entries)} entries, {len(boxes)} boxes, {len(bad)} problems")
    if bad:
        return 1
    from skill import SKILL
    return subprocess.run([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/boxes.py"), str(TEXT), str(BOXES),
                           "--root", str(ROOT)]).returncode


if __name__ == "__main__":
    sys.exit(main())
