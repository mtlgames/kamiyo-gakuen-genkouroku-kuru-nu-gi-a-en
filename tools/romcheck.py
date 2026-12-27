"""romcheck.py: the built disc is what the translation makes of the dump, and nothing else.

    python -X utf8 tools/romcheck.py [ISO]      (default: build/kuru_nu_gi_a_en.iso; build it first)
    python -X utf8 tools/romcheck.py --sites    rewrite asm/sites.tsv after a reviewed change to asm/engine.asm

Exit code 0 when all of this holds, else 1:
- disc: a sector that differs from the dump belongs to a changed file (old or new place), the padding area, or one of
  those files' directory records and UDF file entries;
- same: the executable and every archive entry are byte for byte what tools/build.py makes from the dump and script/
  now (pictures included), and every movie is the recorded output of an encode from the current inputs;
- text, read back from the image without the inserter: every text box, string, table field and executable string is
  the English of script/; every reference to a moved string leads to it; every call, label and export of a script
  file leads to the same instruction as in the dump;
- executable writes: nothing changes outside the exact bytes each patch writes; asm/engine.asm writes only the sites of
  asm/sites.tsv, over the recorded original bytes, and no jump of the game lands inside one; widened functions change
  only stack offsets;
- Japanese: whatever still decodes as Japanese in script strings, tables and the executable's string areas has a
  reason of its own (script/keep_jp.txt, tools/exe_strings.tsv, tools/jp_accepted.tsv), and no code or data points at
  the original of a moved string."""
import hashlib
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import dwarf1  # noqa: E402
import engine  # noqa: E402
import font  # noqa: E402
import frames  # noqa: E402
import gfx  # noqa: E402
import movies  # noqa: E402
import stcm2  # noqa: E402
import textio  # noqa: E402
import uni2  # noqa: E402

SITES = ROOT / "asm/sites.tsv"
ACCEPTED = ROOT / "tools/jp_accepted.tsv"
KEEP = ROOT / "script/keep_jp.txt"
CLASSES = ROOT / "tools/exe_strings.tsv"
# Classes of tools/exe_strings.tsv that stay Japanese: never shown, digits and signs, the name entry palette.
STAYS = ("debug", "engine", "namepal")
LONG = re.compile(rb"#T\[(\d+)\]")


def changed_runs(a, b, step=64):
    """[(start, end)] of the byte ranges where two equally long buffers differ."""
    out = []
    for at in range(0, len(a), step):
        x, y = a[at:at + step], b[at:at + step]
        if x == y:
            continue
        for i in range(len(x)):
            if x[i] != y[i]:
                if out and out[-1][1] == at + i:
                    out[-1][1] = at + i + 1
                else:
                    out.append([at + i, at + i + 1])
    return out


def outside(runs, allowed):
    """The runs not wholly inside the union of the allowed (start, end) ranges."""
    merged = []
    for low, high in sorted(allowed):
        if merged and low <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], high)
        else:
            merged.append([low, high])
    return [(s, e) for s, e in runs if not any(low <= s and e <= high for low, high in merged)]


def check_disc(iso):
    """Every differing sector is accounted for; the set of changed files is the expected one."""
    bad = []
    expected = {build.EXECUTABLE, *(f"/UNION/{n}.UNI" for n in build.ARCHIVES),
                *(f"/PSS/{n}.PSS" for n in movies.SCREENS)}
    if iso.stat().st_size != build.ORIGINAL.stat().st_size:
        return ["the image's size changed"]
    with open(build.ORIGINAL, "rb") as a, open(iso, "rb") as b:
        old, new = disc.iso_files(a), disc.iso_files(b)
        udf_old = disc.udf_files(a)
        if set(old) != set(new):
            return ["the list of files changed"]
        if {e[:2] for e in new.values()} != set(disc.udf_files(b)):
            bad.append("ISO9660 and UDF name different extents")
        allowed = {disc.FREE_START + i for i in range(disc.FREE_END - disc.FREE_START)}
        for path in expected:
            for lba, size, pos in (old[path], new[path]):
                allowed.update(range(lba, lba + disc.sectors(size)))
                allowed.add(pos // disc.SEC)
            allowed.add(udf_old[old[path][:2]])
        a.seek(0)
        b.seek(0)
        lba, chunk, stray = 0, 512 * disc.SEC, []
        while x := a.read(chunk):
            y = b.read(chunk)
            if x != y:
                stray += [lba + i // disc.SEC for i in range(0, len(x), disc.SEC)
                          if x[i:i + disc.SEC] != y[i:i + disc.SEC] and lba + i // disc.SEC not in allowed]
            lba += chunk // disc.SEC
        if stray:
            bad.append(f"{len(stray)} sectors changed outside the translated files, first {stray[:8]}")
    for path, (lba, size, _) in old.items():
        if path not in expected and new[path][:2] != (lba, size):
            bad.append(f"{path}: moved or resized")
    return bad


# --- the image against a fresh build -----------------------------------------------------------------------------

def check_same(path, want, got):
    """The file in the image against the one the build makes now: an archive entry by entry."""
    if want == got:
        return []
    if not path.endswith(".UNI"):
        return [f"{path}: not what the build makes from script/ now"]
    name = path.rsplit("/", 1)[1][:-4]
    a, b = uni2.unpack(want), uni2.unpack(got)
    if [i for i, _ in a] != [i for i, _ in b]:
        return [f"{name}: the list of entries changed"]
    return [f"{name}/{i}: not what the build makes (picture or text damaged, stale or missing)"
            for (i, x), (_, y) in zip(a, b) if x != y] or [f"{path}: the archive's layout differs"]


def check_movie(name, source, built, mark):
    """built is the recorded output of a successful encode of source with the current inputs. mark: the text of
    build/movies/NAME.sha1, or None."""
    if built == source:
        return [f"{name}.PSS: the original movie, without the English"]
    if mark is None or len(mark.split()) != 2:
        return [f"{name}.PSS: no record of an encode (build again)"]
    inputs, output = mark.split()
    if inputs != movies.digest(name, source):
        return [f"{name}.PSS: encoded from other inputs than the current ones (build again)"]
    if hashlib.sha1(built).hexdigest() != output:
        return [f"{name}.PSS: not the movie the encoder wrote"]
    return []


# --- the text, read back -----------------------------------------------------------------------------------------

def check_table(key, old, new, by_id, long_text):
    """Every field of the table says what script/ says; nothing else of it changes. long_text(n): what #T[n] shows."""
    fields = textio.table_fields(key, old)
    if len(old) != len(new):
        return [f"{key}: size changed"]
    spans = [(off, off + width) for _, _, off, width in fields]
    bad = [f"{key}: bytes {s:#x}-{e:#x} changed outside a text field" for s, e in outside(changed_runs(old, new), spans)]
    for ident, _box, off, width in fields:
        entry = by_id.get(ident)
        got = new[off:off + width].split(b"\0")[0]
        if not entry:
            if new[off:off + width] != old[off:off + width]:
                bad.append(f"{ident}: changed, but script/ has no entry for it")
            continue
        if m := LONG.fullmatch(got):
            got = long_text(int(m[1]))
        if got != textio.encoded(entry):
            bad.append(f"{ident}: the image does not hold the English")
    return bad


def boxed(data):
    """An STCM2 file with each text box as one instruction and every offset as an instruction number: equal for two
    files that differ in their text only. ValueError: a call, label or export leads nowhere."""
    exports, insns = stcm2.parse(data)
    items, index = [], {}  # [off, is_call, op, params, blocks]
    for off, is_call, op, params, blocks in insns:
        box = op == stcm2.DIALOGUE and not is_call and blocks
        if not (box and items and items[-1][2] == stcm2.DIALOGUE and not items[-1][1] and items[-1][4]):
            index[off] = len(items)
            items.append([off, is_call, op, params, blocks])

    def number(off):
        if off not in index:
            raise ValueError(f"a jump or export leads to {off:#x}, which is no instruction")
        return index[off]

    out = []
    for off, is_call, op, params, blocks in items:
        start = off + 16 + 12 * len(params)
        end = start + sum(16 + (len(raw) + 3) // 4 * 4 for _, raw in blocks)
        ps = tuple(("label", number(b), c) if a == stcm2.LABEL_PARAM else
                   ("data", c) if blocks and start <= a < end else (a, b, c) for a, b, c in params)
        if op in textio.BOX_OF and not is_call:
            data_blocks = len(blocks) if op != stcm2.DIALOGUE else bool(blocks)
        else:
            data_blocks = tuple(raw for _, raw in blocks)
        out.append((is_call, number(op) if is_call else op, ps, data_blocks))
    return out, {number(off): label for off, label in exports.items()}


def check_script_file(key, old, new, by_id, unique, long_text):
    """The built STCM2 file has the dump's code and says what script/ says, box for box and string for string.
    long_text(n): what #T[n] shows."""
    num = int(key.split("/")[1])
    try:
        if boxed(old) != boxed(new):
            return [f"{key}: the code, a jump destination or an export differs from the dump's"]
    except (ValueError, KeyError, struct.error) as err:
        return [f"{key}: {err}"]
    bad = []

    def want(entry, raw):
        return textio.encoded(entry) if entry else raw

    old_boxes, new_boxes = textio.stcm2_boxes(old), textio.stcm2_boxes(new)
    old_strings = [s for s in textio.stcm2_strings(old) if textio.BOX_OF[s[1]] != "dialogue"]
    new_strings = [s for s in textio.stcm2_strings(new) if textio.BOX_OF[s[1]] != "dialogue"]
    if len(old_boxes) != len(new_boxes) or [s[1] for s in old_strings] != [s[1] for s in new_strings]:
        return [f"{key}: the number of text boxes or strings changed"]
    for (off, _, lines), (_, _, got) in zip(old_boxes, new_boxes):
        ident = f"{num:03d}:{off:06x}"
        expect = want(by_id.get(ident), "\n".join(lines).encode("cp932"))
        if "\n".join(got).encode("cp932") != expect:
            bad.append(f"{ident}: the image does not hold the English")
    for (off, op, raw), (_, _, got) in zip(old_strings, new_strings):
        box = textio.BOX_OF[op]
        entry = unique.get((box, textio.decode(raw))) if box in textio.UNIQUE else by_id.get(f"{num:03d}:{off:06x}")
        expect = want(entry, raw)
        if box == "place" and len(expect) >= textio.PLACE_FIELD:  # too long for the point's record: a code
            code = LONG.fullmatch(got)
            got = long_text(int(code[1])) if code else None
        if got != expect:
            bad.append(f"{num:03d}:{off:06x}: the image does not hold the English")
    return bad


def string_at(elf, va):
    at = engine.file_offset(va)
    if not engine.FILE_OFFSET <= at < engine.FILE_OFFSET + engine.SEGMENT:
        return None
    return elf[at:elf.index(b"\0", at)]


def readers(new, ref):
    """The address the built executable's reference reads: ref as engine.reference_sites gives it."""
    if ref[0] == "word":
        return struct.unpack_from("<I", new, engine.file_offset(ref[1]))[0]
    high, = struct.unpack_from("<H", new, engine.file_offset(ref[1]))
    low, = struct.unpack_from("<h", new, engine.file_offset(ref[2]))
    return ((high << 16) + low) & 0xFFFFFFFF


def moved_entries(old, entries):
    """{va: entry} for the executable strings that outgrew their slot."""
    out = {}
    for e in entries:
        va = int(e["id"].split(":")[1], 16)
        if len(textio.encoded(e)) > textio.elf_slot(old, va):
            out[va] = e
    return out


def check_strings(old, new, entries):
    """Every executable string is read as script/ says: in its slot, or through every reference to where it moved."""
    bad = []
    moved = moved_entries(old, entries)
    sites = engine.reference_sites(old, list(moved))
    for e in entries:
        va = int(e["id"].split(":")[1], 16)
        raw = textio.encoded(e)
        if va not in moved:
            slot = textio.elf_slot(old, va)
            at = engine.file_offset(va)
            if raw != textio.decode(old[at:at + slot].split(b"\0")[0]).encode("cp932") \
                    and new[at:at + slot] != raw.ljust(slot, b"\0"):
                bad.append(f"{e['id']}: the image does not hold the English")
            continue
        if not sites[va]:
            bad.append(f"{e['id']}: moved, but nothing refers to it")
        for ref in sites[va]:
            to = readers(new, ref)
            if not engine.CAVE[0] <= to < engine.CAVE[1] or string_at(new, to) != raw:
                bad.append(f"{e['id']}: the reference at {ref[-1]:#x} does not lead to the English")
    return bad


# --- what the executable may change ------------------------------------------------------------------------------

def original_sha(elf, low, high):
    return hashlib.sha1(elf[engine.file_offset(low):engine.file_offset(high)]).hexdigest()[:16]


def read_sites():
    out = []
    for line in SITES.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            va, size, sha = line.split("\t")
            out.append((int(va, 16), int(size), sha))
    return out


def asm_sites(old):
    """[(start va, end va)] asm/engine.asm writes outside the free space."""
    return [(low, high) for low, high in engine.asm_writes(old)
            if not engine.CAVE[0] <= low < high <= engine.CAVE[1]]


def check_sites(old, sites):
    """The assembly writes exactly the recorded sites, over the recorded bytes."""
    want = {(va, va + size): sha for va, size, sha in read_sites()}
    bad = [f"asm writes {low:#x}-{high:#x}, not a site of asm/sites.tsv" for low, high in sites if (low, high) not in want]
    bad += [f"asm/sites.tsv lists {low:#x}-{high:#x}, which the assembly does not write"
            for low, high in want if (low, high) not in sites]
    return bad + [f"the original bytes at {low:#x}-{high:#x} are not the recorded ones"
                  for (low, high), sha in want.items() if original_sha(old, low, high) != sha]


def jump_target(pc, word):
    """Where the branch or jump at pc leads, or None."""
    op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
    if op in (2, 3):
        return (pc & 0xF0000000) | (word & 0x3FFFFFF) << 2
    if op in (4, 5, 6, 7, 20, 21, 22, 23) or (op == 1 and rt in (0, 1, 2, 3, 16, 17, 18, 19)) \
            or (op == 17 and rs == 8):
        return pc + 4 + ((word & 0xFFFF) - ((word & 0x8000) << 1)) * 4
    return None


def check_targets(old, sites):
    """No jump, branch or data pointer of the game leads into the middle of a patched run of code."""
    functions = dwarf1.functions(old)
    code = [(low, high) for low, high, _n, _u in functions]
    inner = {}
    for low, high in sites:
        if any(a <= low < b for a, b in code):
            inner.update({va: low for va in range(low + 4, high, 4)})
    bad = []
    patched = {va for low, high in sites for va in range(low, high, 4)}
    for low, high in code:
        for pc in range(low, high, 4):
            to = jump_target(pc, struct.unpack_from("<I", old, engine.file_offset(pc))[0])
            if to in inner and pc not in patched:
                bad.append(f"the jump at {pc:#x} leads to {to:#x}, inside the patch at {inner[to]:#x}")
    end = max(high for _low, high in code)
    for off in range(engine.file_offset(end), engine.FILE_OFFSET + engine.SEGMENT, 4):
        to = struct.unpack_from("<I", old, off)[0]
        if to in inner:
            bad.append(f"the pointer at {off - engine.FILE_OFFSET + engine.BASE:#x} leads into the patch at "
                       f"{inner[to]:#x}")
    return bad


def writes(old, entries, sites):
    """([(start, end, who)] file-offset ranges the build may write, [what is wrong with a widened function])."""
    at = engine.file_offset
    out = [(at(low), at(high), "asm") for low, high in sites]
    bad = []
    grown = frames.grow(old, dwarf1.functions(old))
    for low, high in changed_runs(old, grown):
        for pos in range(low - (low - at(engine.BASE)) % 4, high, 4):
            a, b = struct.unpack_from("<I", old, pos)[0], struct.unpack_from("<I", grown, pos)[0]
            if a == b:
                continue
            if (a ^ b) >> 16 or a >> 21 & 31 != frames.SP:
                bad.append(f"frames.py changes more than a stack offset at {pos - at(engine.BASE) + engine.BASE:#x}")
            out.append((pos, pos + 2, "frames"))
    fnt = font.Font(old)
    out.append((fnt.pos + 4, fnt.pos + 6, "font"))
    for ch in engine.new_glyphs(fnt):
        info = fnt.pos + fnt.info + fnt.index(engine.EXTRA.get(ch, ord(ch) & 0xFF)) * 8
        out.append((info, info + 8, "font"))
    out.append((at(engine.CAVE[0]), at(engine.CAVE[1]), "free space"))
    out += [(at(engine.DRAW_FLAGS) + c, at(engine.DRAW_FLAGS) + c + 1, "draw flags") for c in engine.UNDRAWN]
    out += [(i, i + 1, "number padding") for i in range(*map(at, engine.PADDED_NUMBERS)) if old[i] == 0x20]
    out.append((at(engine.KEY_STRINGS), at(engine.KEY_STRINGS) + 12 * 11, "name keys"))
    out.append((at(engine.KEY_POPUPS), at(engine.KEY_POPUPS) + 60, "name popups"))
    moved = moved_entries(old, entries)
    for e in entries:
        va = int(e["id"].split(":")[1], 16)
        if va not in moved:
            out.append((at(va), at(va) + textio.elf_slot(old, va), f"string {e['id']}"))
    for refs in engine.reference_sites(old, list(moved)).values():
        for ref in refs:
            size = 4 if ref[0] == "word" else 2
            out += [(at(va), at(va) + size, "reference") for va in ref[1:]]
    return sorted(set(out)), bad


def check_writes(old, new, entries, sites):
    if len(old) != len(new):
        return ["the executable's size changed"]
    ranges, bad = writes(old, entries, sites)
    for (a, b, who), (c, d, other) in zip(ranges, ranges[1:]):
        if c < b and who != other:
            bad.append(f"{who} and {other} both write {c:#x}-{min(b, d):#x}")
    return bad + [f"executable: bytes {s:#x}-{e:#x} changed outside the allowed ranges"
                  for s, e in outside(changed_runs(old, new), [(a, b) for a, b, _ in ranges])]


# --- Japanese left -----------------------------------------------------------------------------------------------

def japanese(text):
    """Kana, kanji or full-width characters: one is enough."""
    return any("\u3040" <= c <= "\u30ff" or "\u4e00" <= c <= "\u9fff" or "\uff01" <= c <= "\uff5e" for c in text)


def readings(raw):
    """The Japanese that raw reads as, from either byte phase."""
    for skip in (0, 1):
        try:
            text = raw[skip:].decode("cp932")
        except UnicodeDecodeError:
            continue
        if japanese(text) and all(c.isprintable() or c in "\n\r\t\u3000" for c in text) \
                and not any("\uff61" <= c <= "\uff9f" for c in text):
            yield skip, text


def kept_scripts():
    return {line.split()[0] for line in KEEP.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#") and len(line.split()) > 1}


def japanese_in_script(key, data, kept):
    num = int(key.split("/")[1])
    bad = []
    for off, is_call, op, _params, blocks in stcm2.parse(data)[1]:
        for _, raw in blocks:
            s = raw.split(b"\0")[0]
            if len(raw) != (len(s) // 4 + 1) * 4 or (not is_call and op in textio.NOT_SHOWN):
                continue  # not a string; a variable's name
            for _skip, text in readings(s):
                if f"{num}:*" not in kept and f"{num:03d}:{off:06x}" not in kept:
                    bad.append(f"{num:03d}:{off:06x}: Japanese left: {text}")
                break
    return bad


def japanese_in_table(key, data):
    return [f"{ident}: Japanese left" for ident, _box, off, width in textio.table_fields(key, data)
            if any(readings(data[off:off + width].split(b"\0")[0]))]


def read_accepted():
    """{(va, phase): reason} of tools/jp_accepted.tsv."""
    out = {}
    for line in ACCEPTED.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            va, phase, _text, reason = line.split("\t")
            out[int(va, 16), int(phase)] = reason
    return out


def elf_japanese(elf):
    """(va of the NUL-terminated run, phase, text) for every run of the string areas that reads as Japanese."""
    for low, high in textio.ELF_STRING_AREAS:
        pos = engine.file_offset(low)
        for chunk in elf[pos:engine.file_offset(high)].split(b"\0"):
            va, pos = pos - engine.FILE_OFFSET + engine.BASE, pos + len(chunk) + 1
            for skip, text in readings(chunk):
                yield va, skip, text


def japanese_in_elf(old, new, entries, classes, accepted):
    """A Japanese run stays only for a reason of its own. The original of a translated string stays only where it
    moved away and nothing in the built executable points at it any more. A data word that now holds the address of
    a moved string is one of check_strings' references, not text."""
    english = {int(e["id"][4:], 16) for e in entries if e.get("en")}
    refs = textio.elf_refs(new)
    redirected = {ref[1] for sites in engine.reference_sites(old, list(moved_entries(old, entries))).values()
                  for ref in sites if ref[0] == "word"}
    bad = []
    for va, skip, text in elf_japanese(new):
        cls = classes.get(va)
        if cls in STAYS or va & ~3 in redirected:
            continue
        if cls in textio.ELF_CLASSES_IN_SCRIPT:
            if va in english and va not in refs:
                continue
            bad.append(f"exe:{va:06x}: Japanese still read: {text}")
            continue
        start = engine.file_offset(va)
        end = old.index(b"\0", start)
        if (va, skip) in accepted and new[start:end + 1] == old[start:end + 1]:
            continue
        bad.append(f"{va:#x} phase {skip}: Japanese with no reason in {ACCEPTED.name}: {text}")
    return bad


# --- all of it ----------------------------------------------------------------------------------------------------

def check_text(old, new, docs, symbols):
    """old, new: textio.game_files() of the dump and of the image."""
    entries = [e for doc in docs.values() for e in doc]
    by_id = {e["id"]: e for e in entries}
    unique = {(e["box"], e["jp"]): e for e in docs.get("names.json", [])}
    exe, elf, kept = docs.get("exe.json", []), new["ELF"], kept_scripts()

    def long_text(n):
        at = engine.file_offset(symbols["longtext"]) + n * 4
        return string_at(elf, struct.unpack_from("<I", elf, at)[0])

    bad = []
    for key, data in old.items():
        if key.startswith("SCRIPT/") and textio.is_stcm2(data):
            bad += check_script_file(key, data, new[key], by_id, unique, long_text)
            if not any(b.startswith(f"{key}:") for b in bad):
                bad += japanese_in_script(key, new[key], kept)
    for key in textio.TABLES:
        bad += check_table(key, old[key], new[key], by_id, long_text)
        bad += japanese_in_table(key, new[key])
    for key in textio.UNUSED_TABLES:  # placeholder tables no screen reads: textio.UNUSED_TABLES
        if new[key] != old[key]:
            bad.append(f"{key}: a placeholder table changed")
    bad += check_strings(old["ELF"], elf, exe)
    bad += japanese_in_elf(old["ELF"], elf, exe, textio.read_classes(CLASSES), read_accepted())
    return bad


def check_executable(old, new, docs):
    sites = asm_sites(old)
    return (check_sites(old, sites) + check_targets(old, sites)
            + check_writes(old, new, docs.get("exe.json", []), sites))


def write_sites(old):
    rows = [f"{low:#x}\t{high - low}\t{original_sha(old, low, high)}" for low, high in asm_sites(old)]
    SITES.write_text("# The runs of the executable asm/engine.asm writes: va, bytes, SHA-1 (16 digits) of what the "
                     "dump holds there.\n# tools/romcheck.py --sites rewrites this; read the diff before committing it."
                     "\n" + "".join(r + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)} sites")


def main():
    old_elf = disc.read(build.ORIGINAL, build.EXECUTABLE)
    if "--sites" in sys.argv:
        write_sites(old_elf)
        return 0
    iso = Path(sys.argv[1]) if len(sys.argv) > 1 else build.OUTPUT
    docs = build.read_script()
    bad = check_disc(iso)
    built = build.files(docs=docs)
    for path, want in built.items():
        bad += check_same(path, want, disc.read(iso, path))
    for archive in sorted({name.split("_")[0] for name in gfx.recipes()}):
        was = dict(uni2.unpack(disc.read(build.ORIGINAL, f"/UNION/{archive}.UNI")))
        now = dict(uni2.unpack(built[f"/UNION/{archive}.UNI"]))
        bad += [f"{name}: the redraw leaves the original picture" for name in gfx.recipes()
                if name.split("_")[0] == archive and was[int(name.split("_")[1])] == now[int(name.split("_")[1])]]
    for name in movies.SCREENS:
        source = disc.read(build.ORIGINAL, f"/PSS/{name}.PSS")
        mark = movies.OUT / f"{name}.sha1"
        bad += check_movie(name, source, disc.read(iso, f"/PSS/{name}.PSS"),
                           mark.read_text() if mark.is_file() else None)
    new = textio.game_files(iso)
    bad += check_text(textio.game_files(), new, docs, engine.symbols(old_elf))
    bad += check_executable(old_elf, new["ELF"], docs)
    print(f"{iso.name}: {len(bad)} problems")
    print("\n".join(bad[:60]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
