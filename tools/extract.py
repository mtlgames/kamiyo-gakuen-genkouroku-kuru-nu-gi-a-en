"""extract.py: the game's text into script/*.json, and the proof that nothing is lost (docs/re/text.md).

    python -X utf8 tools/extract.py             write script files that are missing; entries already there keep their en
    python -X utf8 tools/extract.py --verify    exit 0 only if script/ matches the dump, round-trips byte for byte,
                                                survives longer strings, and no Japanese is left uncovered

Both read the original disc image in rom/."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import check_rom  # noqa: E402
import stcm2  # noqa: E402
import textio  # noqa: E402
import uni2  # noqa: E402

SCRIPT = ROOT / "script"
CLASSES = ROOT / "tools/exe_strings.tsv"
# Archives with no text to extract: images, sound.
OTHER_ARCHIVES = ("BACK", "CHARA", "ETC", "MEMORY", "SOUND", "SYSTEM")


def read_script():
    return {p.relative_to(SCRIPT).as_posix(): json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(SCRIPT.rglob("*.json"))}


def write(name, entries):
    path = SCRIPT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def merge(new, old):
    """The extracted entries with the translation fields of the ones already on disk."""
    by_id = {e["id"]: e for e in old}
    for e in new:
        had = by_id.get(e["id"])
        if had:
            if had["jp"] != e["jp"] and had.get("en"):
                raise ValueError(f"{e['id']}: the Japanese changed under a translation")
            e.update({k: v for k, v in had.items() if k not in e or k == "en"})
    return new


def extract(files):
    docs = textio.extract(files, textio.read_classes(CLASSES))
    old = read_script()
    for name, entries in docs.items():
        write(name, merge(entries, old.get(name, [])))
    print(f"{len(docs)} files, {sum(map(len, docs.values()))} entries, "
          f"{sum(len(e['jp']) for d in docs.values() for e in d)} characters")


def strings_in(files):
    """Japanese runs in the archive entries that are not images, as (file, offset, text)."""
    for key, data in files.items():
        if key == "ELF" or textio.is_stcm2(data) or data[:4] == b"ART2":
            continue
        for m in textio.RUN.finditer(data):
            try:
                text = m.group()[:-1].decode("cp932")
            except UnicodeDecodeError:
                continue
            kana = sum(1 for c in text if "ぁ" <= c <= "ヺ")
            if (kana >= 2 and not any("｡" <= c <= "ﾟ" for c in text)
                    and all(c.isprintable() or c in "\n\r\t\u3000" for c in text)):
                yield key, m.start(), text


def check_coverage(files, problems):
    """Every Japanese string is extracted, or is classed as one that is not."""
    for key, data in files.items():
        if not textio.is_stcm2(data):
            continue
        _, insns = stcm2.parse(data)
        for off, is_call, op, _params, blocks in insns:
            for _, raw in blocks:
                s = raw.split(b"\0")[0]
                if len(raw) != (len(s) // 4 + 1) * 4:
                    continue
                text = s.decode("cp932", "replace")
                if textio.is_japanese(text) and "�" not in text and (is_call or op not in (*textio.BOX_OF, *textio.NOT_SHOWN)):
                    problems.append(f"{key} {off:06x}: op {op:x} holds Japanese that is not extracted: {text}")
    fields = {key: [off for _i, _b, off, _w in textio.table_fields(key, files[key])]
              for key in (*textio.TABLES, *textio.UNUSED_TABLES)}
    for key, at, text in strings_in(files):
        end = files[key].index(b"\0", at)
        # a field's string ends this run; bytes before the field (a number ending in a printable byte) are not text
        if not any(at <= off < end and files[key].index(b"\0", off) == end
                   and not textio.is_japanese(files[key][at:off].decode("cp932", "replace"))
                   for off in fields.get(key, [])):
            problems.append(f"{key} +{at:#x}: Japanese outside every table field: {text}")
    classes = textio.read_classes(CLASSES)
    found = textio.elf_strings(files["ELF"])
    shown = {va for va, cls in classes.items() if cls in textio.ELF_CLASSES_IN_SCRIPT}
    problems += [f"ELF {va:06x}: {name} copies it with fixed-size loads: add it to textio.ELF_FIXED"
                 for va, name in textio.copied_strings(files["ELF"], shown).items() if not textio.fixed_size(va)]
    problems += [f"ELF {va:06x}: not in {CLASSES.name}"for va in sorted(found.keys() - classes.keys())]
    problems += [f"ELF {va:06x}: in {CLASSES.name} but not found" for va in sorted(classes.keys() - found.keys())]


def grown(docs):
    """Every entry one character longer where it has room: the code moves, nothing else does."""
    out = {}
    for name, entries in docs.items():
        if name in ("exe.json", "tables.json"):
            out[name] = entries
            continue
        out[name] = [{**e, "en": "\n".join(line + "Ａ" for line in textio.english(e).split("\n"))} for e in entries]
    return out


def shape(data):
    """An STCM2 file with offsets replaced by instruction indexes: the same for any string lengths."""
    exports, insns = stcm2.parse(data)
    index = {off: i for i, (off, *_rest) in enumerate(insns)}
    out = []
    for off, is_call, op, params, blocks in insns:
        start = off + 16 + 12 * len(params)
        end = start + sum(16 + (len(raw) + 3) // 4 * 4 for _, raw in blocks)
        ps = [("label", index[b], c) if a == stcm2.LABEL_PARAM else
              ("data", c) if blocks and start <= a < end else (a, b, c) for a, b, c in params]
        out.append((is_call, index[op] if is_call else op, ps))
    return out, {index[off]: label for off, label in exports.items()}


def check_roundtrip(files, docs, problems):
    for key, data in textio.insert(files, docs).items():
        if data != files[key]:
            problems.append(f"{key}: inserting the Japanese does not give the original bytes")
    for key, data in textio.insert(files, grown(docs)).items():
        if textio.is_stcm2(files[key]) and shape(data) != shape(files[key]):
            problems.append(f"{key}: longer strings change the code structure")
    for name in textio.ARCHIVES:
        items = [(i, files[f"{name}/{i}"]) for i in
                 sorted(int(k.split("/")[1]) for k in files if k.startswith(name + "/"))]
        original = textio.disc.read(textio.build.ORIGINAL, f"/UNION/{name}.UNI")
        if uni2.pack(items) != original:
            problems.append(f"{name}.UNI does not repack to the original")


def verify(files):
    problems = []
    docs = read_script()
    fresh = textio.extract(files, textio.read_classes(CLASSES))
    keys = ("id", "jp", "box", "speaker", "max")
    if {n: [[e.get(k) for k in keys] for e in d] for n, d in docs.items()} != \
            {n: [[e.get(k) for k in keys] for e in d] for n, d in fresh.items()}:
        problems.append("script/ differs from what the dump extracts to: run tools/extract.py")
    else:
        # The round trip is of the Japanese: translations are checked by the build.
        check_roundtrip(files, {n: [{**e, "en": ""} for e in d] for n, d in docs.items()}, problems)
    check_coverage(files, problems)
    other = dict(files)
    for name in OTHER_ARCHIVES:
        for ident, data in uni2.unpack(textio.disc.read(textio.build.ORIGINAL, f"/UNION/{name}.UNI")):
            if data[:4] != b"ART2" and name != "SOUND":
                other[f"{name}/{ident}"] = data
    problems += [f"{key} +{at:#x}: Japanese in an archive the extractor skips: {text}"
                 for key, at, text in strings_in(other) if key.split("/")[0] in OTHER_ARCHIVES]
    for line in problems[:30]:
        print(line)
    print(f"{len(problems)} problems; {sum(map(len, docs.values()))} entries")
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    check_rom.check()
    files = textio.game_files()
    if a.verify:
        return verify(files)
    extract(files)
    return 0


if __name__ == "__main__":
    sys.exit(main())
