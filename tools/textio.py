"""textio.py: the game's text, out to JSON entries and back into the files (docs/re/text.md).

Entries are {id, jp, en, box, ...}. `english(entry)` is what gets inserted: en, or jp while there is no en.
Extraction reads the unpacked game files: {"SCRIPT/104": bytes, "SUB/102": bytes, "ELF": bytes}."""
import re
import struct

import build
import disc
import dwarf1
import engine
import stcm2
import uni2

ARCHIVES = ("SCRIPT", "SUB")
ELF_BASE, ELF_FILE_OFFSET, ELF_SEGMENT = 0x100000, 0x80, 0x237400

# STCM2 opcodes whose string the player reads. "name" boxes are translated once per distinct string (names.json),
# the rest per occurrence.
BOX_OF = {0xd2: "dialogue", 0xd4: "speaker", 0x1e6: "place", 0x1d8: "default_name",
          0xe7: "choice", 0xd8: "title", 0x3f: "title"}
NOT_SHOWN = (0x34,)  # sets a named script variable ("switch", once a Japanese name in the debug file 102)
UNIQUE = ("speaker", "place", "default_name")
PLACE_FIELD = 20  # bytes of a map point's record that hold its name (MapBaseSet 0x1a6de0)

# Fixed-record tables: u32 record count, u32 header size (8), then records of `stride` bytes. Each text field is
# (offset in the record, width, name): a NUL-terminated string padded with 0xFF.
TABLES = {
    "SCRIPT/50": (106, ((0, 32, "surname"), (32, 32, "given"))),  # party members
    "SCRIPT/51": (126, ((0, 32, "name"), (32, 80, "desc"))),  # skills
    "SCRIPT/52": (144, ((0, 32, "name"), (32, 100, "desc"))),  # items
    "SCRIPT/53": (82, ((0, 32, "name"),)),  # enemies
    "SCRIPT/54": (100, ((0, 32, "name"), (32, 50, "desc"))),  # ujat charms
    "SCRIPT/56": (130, ((0, 32, "name"), (32, 80, "desc"))),  # combo attacks
}
# Placeholder tables of the shared engine ("Key item 3", "Character 1 / New Year greeting"): never shown, not extracted.
UNUSED_TABLES = {
    "SCRIPT/55": (64, ((0, 32, "name"), (32, 32, "desc"))),  # key items; the real ones are in the executable
    "SUB/58": (38, ((0, 16, "name"),)),
    "SUB/72": (76, ((52, 24, "name"),)),  # album files
    "SUB/102": (190, ((6, 20, "name"), (26, 120, "desc"))),  # calendar voices
    "SUB/103": (188, ((4, 20, "name"), (24, 120, "desc"))),
}
ELF_CLASSES_IN_SCRIPT = ("ui", "cmp")  # classes of tools/exe_strings.tsv that are translated


def game_files(source=None):
    """The files that hold text, from the original disc image (or another one)."""
    source = source or build.ORIGINAL
    out = {"ELF": disc.read(source, build.EXECUTABLE)}
    for name in ARCHIVES:
        for ident, data in uni2.unpack(disc.read(source, f"/UNION/{name}.UNI")):
            out[f"{name}/{ident}"] = data
    return out


def decode(raw):
    s = raw.decode("cp932")
    if s.encode("cp932") != raw:
        raise ValueError(f"not canonical cp932: {raw.hex()}")
    return s


def english(entry):
    return entry.get("en") or entry["jp"]


def is_japanese(text):
    return any("　" <= c <= "鿿" or "！" <= c <= "￯" for c in text)


def is_stcm2(data):
    return data[:6] == b"STCM2 "


def stcm2_strings(data):
    """[(offset, opcode, first string bytes)] for every text instruction; DIALOGUE lines one per instruction."""
    _, insns = stcm2.parse(data)
    out = []
    for off, is_call, op, params, blocks in insns:
        if not is_call and op in BOX_OF and params and blocks:
            raw = blocks[0][1]
            s = raw.split(b"\0")[0]
            if s and len(raw) == (len(s) // 4 + 1) * 4:  # else not a string (0xFFFFFFFF numbers)
                out.append((off, op, s))
    return out


def stcm2_boxes(data):
    """[(offset of the first line, speaker, [line strings])]: each run of DIALOGUE instructions. The speaker is the
    last speaker op before the box, kept across a box that directly follows another (same voice goes on)."""
    _, insns = stcm2.parse(data)
    out, speaker, run, closed_only = [], "", None, False
    for off, is_call, op, _params, blocks in insns:
        if op == stcm2.DIALOGUE and not is_call and blocks:  # without blocks it prints a string variable
            line = decode(blocks[0][1].split(b"\0")[0])
            if run is None:
                run = [off, speaker, []]
                out.append(run)
            run[2].append(line)
            continue
        if run is not None:
            run, closed_only = None, True
        if op == 0xd4 and not is_call:
            speaker, closed_only = decode(blocks[0][1].split(b"\0")[0]), False
        elif op != 0xd3 and closed_only:
            speaker = ""
    return [(off, who, lines) for off, who, lines in out]


def extract_stcm2(files):
    """{json path: entries} for the script files."""
    out, names, seen = {}, [], set()
    for key, data in files.items():
        if not (key.startswith("SCRIPT/") and is_stcm2(data)):
            continue
        num = int(key.split("/")[1])
        entries = []
        for off, speaker, lines in stcm2_boxes(data):
            if any(line.strip(" 　") for line in lines):
                entries.append({"id": f"{num:03d}:{off:06x}", "jp": "\n".join(lines), "en": "", "box": "dialogue",
                                "speaker": speaker})
        for off, op, s in stcm2_strings(data):
            box = BOX_OF[op]
            if box == "dialogue":
                continue
            text = decode(s)
            if not is_japanese(text):
                continue  # ids, file names
            entry = {"id": f"{num:03d}:{off:06x}", "jp": text, "en": "", "box": box}
            if box not in UNIQUE:
                entries.append(entry)
            elif (box, text) not in seen:
                seen.add((box, text))
                names.append(entry)
        if entries:
            entries.sort(key=lambda e: e["id"])
            out[f"scenario/{num:03d}.json"] = entries
    out["names.json"] = names
    return out


def table_fields(key, data):
    """[(entry id, box, file offset, width)] of every text field in a table."""
    stride, fields = {**TABLES, **UNUSED_TABLES}[key]
    count, header = struct.unpack_from("<II", data)
    out = []
    for i in range(count):
        for at, width, name in fields:
            off = header + i * stride + at
            out.append((f"{key}:{i:03d}:{name}", f"{key.replace('/', '')}_{name}", off, width))
    return out


def extract_tables(files):
    entries = []
    for key in TABLES:
        for ident, box, off, width in table_fields(key, files[key]):
            s = files[key][off:off + width].split(b"\0")[0]
            if s:
                entries.append({"id": ident, "jp": decode(s), "en": "", "box": box, "max": width - 1})
    return {"tables.json": entries}


LEAD = rb"(?:[\x81-\x9f\xe0-\xfc][\x40-\x7e\x80-\xfc])"
RUN = re.compile(rb"(?:" + LEAD + rb"|[\x20-\x7e\n\r\t]|[\xa1-\xdf])+\x00")


def jp_count(text):
    return sum(1 for c in text if "぀" <= c <= "ヿ" or "一" <= c <= "鿿" or "！" <= c <= "～"
               or c in "　、。「」・…！？（）【】○×△□→←↑↓★☆♪＋－")


def elf_refs(elf):
    """{va: set of "data" or "code:FUNCTION"} for every address a data word or a lui/addiu pair holds."""
    funcs = dwarf1.functions(elf)
    refs = {}
    for off in range(ELF_FILE_OFFSET, ELF_FILE_OFFSET + ELF_SEGMENT, 4):
        refs.setdefault(struct.unpack_from("<I", elf, off)[0], set()).add("data")
    for low, high, name, _unit in funcs:
        hi = {}
        for pc in range(low, high, 4):
            w = struct.unpack_from("<I", elf, pc - ELF_BASE + ELF_FILE_OFFSET)[0]
            op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xffff
            if op == 0x0f:
                hi[rt] = imm << 16
            elif op in (0x09, 0x19) and rs in hi:
                refs.setdefault((hi[rs] + imm - ((imm & 0x8000) << 1)) & 0xffffffff, set()).add(f"code:{name}")
    return refs


ELF_STRING_AREAS = ((0x220a94, 0x229600), (0x329f00, 0x337400))  # .data names and .rodata; va


def elf_strings(elf, refs=None):
    """{va: (bytes, references)}: every NUL-terminated Japanese string after the code. Unreferenced ones count only
    inside ELF_STRING_AREAS and with two Japanese characters: elsewhere they are binary data."""
    refs = refs if refs is not None else elf_refs(elf)
    start = max(high for _low, high, _n, _u in dwarf1.functions(elf)) - ELF_BASE + ELF_FILE_OFFSET
    out = {}
    for m in RUN.finditer(elf, start, ELF_FILE_OFFSET + ELF_SEGMENT):
        raw, at = m.group()[:-1], m.start()
        try:
            text = raw.decode("cp932")
        except UnicodeDecodeError:
            continue
        va = at - ELF_FILE_OFFSET + ELF_BASE
        ref = refs.get(va, set())
        n = jp_count(text)
        if ((elf[at - 1] and not ref) or not n or any("｡" <= c <= "ﾟ" for c in text)
                or not all(c.isprintable() or c in "\n\r\t\u3000" for c in text)  # isprintable: no for U+3000
                or (not ref and (n < 2 or not any(low <= va < high for low, high in ELF_STRING_AREAS)))
                or (n < 2 and len(text) > 1 and not re.search(r"[#%]", text))):
            continue
        out[va] = (raw, ref)
    return out


# Strings the code copies with fixed-size loads (char buf[20] = "..."): a longer one would lose its end, so these never
# move. (va, count, distance, bytes copied); the first is one char[5][32].
ELF_FIXED = ((0x226ef0, 5, 0x20, 0x20), (0x227640, 8, 0x20, 20), (0x227960, 1, 0x20, 40))


def fixed_size(va):
    """Bytes of the buffer the string at va is copied into, or 0 when the code only passes its address on."""
    return next((size for at, n, step, size in ELF_FIXED if va in range(at, at + n * step, step)), 0)


LOADS = {0x1e: 16, 0x37: 8, 0x23: 4, 0x31: 4, 0x21: 2, 0x25: 2, 0x20: 1, 0x24: 1}  # lq ld lw lwc1 lh lhu lb lbu


def copied_strings(elf, wanted):
    """{va: function} for the wanted strings whose own bytes some code loads: they need a row in ELF_FIXED."""
    out = {}
    for low, high, name, _unit in dwarf1.functions(elf):
        reg = {}
        for pc in range(low, high, 4):
            w = struct.unpack_from("<I", elf, pc - ELF_BASE + ELF_FILE_OFFSET)[0]
            op, rs, rt, rd, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31, w & 0xffff
            offset = imm - ((imm & 0x8000) << 1)
            if LOADS.get(op, 0) >= 4 and offset == 0 and reg.get(rs) in wanted:
                out[reg[rs]] = name
            if op == 0x0f:
                reg[rt] = imm << 16
            elif op in (0x09, 0x19) and rs in reg:
                reg[rt] = reg[rs] + offset
            elif op == 0 and rd:
                reg.pop(rd, None)
            elif op in LOADS and op != 0x31 or op in (0x09, 0x19):
                reg.pop(rt, None)
    return out


def elf_slot(elf, va):
    """Bytes available to the string at va: it and the NULs after it, minus the terminator."""
    if fixed_size(va):
        return fixed_size(va) - 1
    off = va - ELF_BASE + ELF_FILE_OFFSET
    end = elf.index(b"\0", off)
    while end + 1 < len(elf) and elf[end + 1] == 0 and (end + 1) % 8:
        end += 1
    return end - off


def read_classes(path):
    """tools/exe_strings.tsv: {va: class}. Columns: va (hex), class, preview."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            va, cls = line.split("\t")[:2]
            out[int(va, 16)] = cls
    return out


def extract_elf(files, classes):
    elf = files["ELF"]
    strings = elf_strings(elf)
    entries = []
    for va, (raw, ref) in sorted(strings.items()):
        cls = classes.get(va)
        if cls in ELF_CLASSES_IN_SCRIPT:
            where = sorted(r[5:] for r in ref if r.startswith("code:")) or ["data"]
            entries.append({"id": f"exe:{va:06x}", "jp": decode(raw), "en": "", "box": f"exe_{where[0]}",
                            "max": elf_slot(elf, va)})
            if cls == "cmp":
                entries[-1]["notes"] = "the code compares this name: English must match the same name in the tables"
    return {"exe.json": entries}


def extract(files, classes):
    return {**extract_stcm2(files), **extract_tables(files), **extract_elf(files, classes)}


def encoded(entry):
    """The entry's bytes: English in the build's encoding, or the original Japanese."""
    return engine.encode(entry["en"]) if entry.get("en") else entry["jp"].encode("cp932")


def insert(files, docs, english_engine=False):
    """{key: new bytes} for every file whose text the entries cover (changed or not).

    With english_engine the executable also gets the text engine patch (tools/engine.py). Then a string may outgrow its
    slot (it is moved) and so may a table description (the field holds #T[n], which shows long text n)."""
    long_texts, moved = [], {}
    entries = [e for doc in docs.values() for e in doc]
    by_id = {e["id"]: e for e in entries}
    unique = {(e["box"], e["jp"]): e for e in docs.get("names.json", [])}
    out = {}

    for key, data in files.items():
        if not (key.startswith("SCRIPT/") and is_stcm2(data)):
            continue
        num = int(key.split("/")[1])
        edits = {}
        for off, _speaker, lines in stcm2_boxes(data):
            e = by_id.get(f"{num:03d}:{off:06x}")
            if e:
                edits[off] = encoded(e).split(b"\n")
        for off, op, s in stcm2_strings(data):
            box = BOX_OF[op]
            if box == "dialogue":
                continue
            e = unique.get((box, decode(s))) if box in UNIQUE else by_id.get(f"{num:03d}:{off:06x}")
            if e:
                text = encoded(e)
                # MapBaseSet keeps PLACE_FIELD bytes of a map point's name (no NUL needed by the original's short ones)
                if box == "place" and len(text) >= PLACE_FIELD and english_engine:
                    if text not in long_texts:
                        long_texts.append(text)
                    text = b"#T[%d]" % long_texts.index(text)
                edits[off] = [text]
        out[key] = stcm2.build(data, edits)

    for key in TABLES:
        data = bytearray(files[key])
        for ident, _box, off, width in table_fields(key, files[key]):
            e = by_id.get(ident)
            if not e:
                continue
            s = encoded(e)
            if len(s) >= width and english_engine and ident.endswith(":desc"):
                long_texts.append(s)
                s = b"#T[%d]" % (len(long_texts) - 1)
            if len(s) >= width:
                raise ValueError(f"{ident}: {len(s)} bytes, the field takes {width - 1}")
            if s != files[key][off:off + width].split(b"\0")[0]:
                data[off:off + width] = s + b"\0" + b"\xff" * (width - len(s) - 1)
        out[key] = bytes(data)

    elf = bytearray(files["ELF"])
    for e in docs.get("exe.json", []):
        va = int(e["id"].split(":")[1], 16)
        off, slot = va - ELF_BASE + ELF_FILE_OFFSET, elf_slot(files["ELF"], va)
        s = encoded(e)
        if len(s) > slot:
            if not english_engine or fixed_size(va):
                raise ValueError(f"{e['id']}: {len(s)} bytes, the slot takes {slot}")
            moved[va] = s
            continue
        old = files["ELF"][off:off + slot]
        if s != old.split(b"\0")[0]:
            elf[off:off + slot] = s.ljust(slot, b"\0")
    out["ELF"] = bytes(elf)
    if english_engine:
        out["ELF"], info = engine.patch(out["ELF"], moved, long_texts)
        print(f"engine: {len(moved)} strings moved, {len(long_texts)} long texts, {info['free']} bytes free")
    return out
