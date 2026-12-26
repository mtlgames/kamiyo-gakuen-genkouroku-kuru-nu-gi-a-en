"""romcheck.py: the built disc differs from the dump only where the translation writes, and holds all of it.

    python -X utf8 tools/romcheck.py [ISO]      (default: build/kuru_nu_gi_a_en.iso; build it first)

Disc: a sector that differs from the dump belongs to a changed file (old or new place), the padding area, or one of
those files' directory records and UDF file entries. Only the executable, the archives and the redrawn movies change.
Archives: SCRIPT and SUB entries with text, and the pictures tools/gfx.py redraws (each of them must differ); a table
changes only inside its text fields. Executable: only inside the engine's patch sites, the widened functions, the font,
the text slots and the references of moved strings. Text: every string in the image is the English of script/.
Exit code 0 when all of that holds, else 1."""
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
import textio  # noqa: E402
import uni2  # noqa: E402

ORG_WINDOW = 64  # bytes a `.org` patch in asm/engine.asm may write; the longest is 13 instructions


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


def check_tables(key, old, new):
    fields = [(off, off + width) for _, _, off, width in textio.table_fields(key, old)]
    if len(old) != len(new):
        return [f"{key}: size changed"]
    return [f"{key}: bytes {s:#x}-{e:#x} changed outside a text field"
            for s, e in outside(changed_runs(old, new), fields)]


def check_script_file(key, old, new, by_id, unique):
    """The built STCM2 file says what script/ says, box for box and string for string."""
    num, bad = int(key.split("/")[1]), []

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
        if got != want(entry, raw):
            bad.append(f"{num:03d}:{off:06x}: the image does not hold the English")
    return bad


def check_archives(iso, docs):
    entries = [e for doc in docs.values() for e in doc]
    by_id = {e["id"]: e for e in entries}
    unique = {(e["box"], e["jp"]): e for e in docs.get("names.json", [])}
    redrawn = set(gfx.recipes())
    bad = []
    for name in build.ARCHIVES:
        old = uni2.unpack(disc.read(build.ORIGINAL, f"/UNION/{name}.UNI"))
        new = uni2.unpack(disc.read(iso, f"/UNION/{name}.UNI"))
        if [i for i, _ in old] != [i for i, _ in new]:
            bad.append(f"{name}: the list of entries changed")
            continue
        for (ident, a), (_, b) in zip(old, new):
            key, picture = f"{name}/{ident}", f"{name}_{ident:05d}"
            if picture in redrawn:
                if a == b:
                    bad.append(f"{picture}: not redrawn in the image")
            elif key in textio.TABLES:
                bad += check_tables(key, a, b)
            elif name == "SCRIPT" and textio.is_stcm2(a):
                bad += check_script_file(key, a, b, by_id, unique)
            elif a != b:
                bad.append(f"{key}: changed, but holds no translated text or picture")
    return bad


def exe_ranges(old, docs):
    """File-offset ranges the build may write in the executable."""
    at = engine.file_offset
    out = []
    asm = (ROOT / "asm/engine.asm").read_text(encoding="utf-8")
    for va in re.findall(r"^\.org (0x[0-9a-f]+)", asm, re.M):
        out.append((at(int(va, 16)), at(int(va, 16)) + ORG_WINDOW))
    bounds = {low: high for low, high, _n, _u in dwarf1.functions(old)}
    out += [(at(low), at(bounds[low])) for low in frames.GROW]
    fnt = font.Font(old)
    out.append((fnt.pos + 4, fnt.pos + 6))
    out += [(fnt.pos + fnt.info + fnt.index(code) * 8, fnt.pos + fnt.info + fnt.index(code) * 8 + 8)
            for code in (engine.EXTRA.get(c, ord(c) & 0xFF) for c in engine.new_glyphs(fnt))]
    out.append((at(engine.CAVE[0]), at(engine.CAVE[1])))
    out.append((at(engine.DRAW_FLAGS), at(engine.DRAW_FLAGS) + 256))
    out.append(tuple(map(at, engine.PADDED_NUMBERS)))
    out.append((at(engine.KEY_STRINGS), at(engine.KEY_STRINGS) + 12 * 11))
    out.append((at(engine.KEY_POPUPS), at(engine.KEY_POPUPS) + 60))
    moved = []
    for e in docs.get("exe.json", []):
        va = int(e["id"].split(":")[1], 16)
        slot = textio.elf_slot(old, va)
        out.append((at(va), at(va) + slot))
        if len(textio.encoded(e)) > slot:
            moved.append(va)
    for refs in engine.reference_sites(old, moved).values():
        for ref in refs:
            out += [(at(va), at(va) + 4) for va in ref[1:]]
    return out


def check_executable(iso, docs):
    old, new = disc.read(build.ORIGINAL, build.EXECUTABLE), disc.read(iso, build.EXECUTABLE)
    if len(old) != len(new):
        return ["the executable's size changed"]
    bad = [f"executable: bytes {s:#x}-{e:#x} changed outside the allowed ranges"
           for s, e in outside(changed_runs(old, new), exe_ranges(old, docs))]
    for e in docs.get("exe.json", []):
        va = int(e["id"].split(":")[1], 16)
        raw = textio.encoded(e)
        if len(raw) <= textio.elf_slot(old, va):
            found = new[engine.file_offset(va):].split(b"\0", 1)[0] == raw
        else:
            found = raw + b"\0" in new[engine.file_offset(engine.CAVE[0]):engine.file_offset(engine.CAVE[1])]
        if not found:
            bad.append(f"{e['id']}: the image does not hold the English")
    return bad


def main():
    iso = Path(sys.argv[1]) if len(sys.argv) > 1 else build.OUTPUT
    docs = build.read_script()
    bad = check_disc(iso) + check_archives(iso, docs) + check_executable(iso, docs)
    print(f"{iso.name}: {len(bad)} problems")
    print("\n".join(bad[:60]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
