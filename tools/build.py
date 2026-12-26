"""build.py: the English disc image from the original dump.

    python -X utf8 tools/build.py              -> build/kuru_nu_gi_a_en.iso
    python -X utf8 tools/build.py --identity   no edits: unpack, repack and rebuild, then compare with rom.sha1

Every archive goes through unpack and pack, and every touched file through disc.patch, edits or not. Exit code:
0 on success; with --identity, only when the rebuilt image is byte-identical to the dump."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import check_rom  # noqa: E402
import disc  # noqa: E402
import uni2  # noqa: E402

ORIGINAL = ROOT / "rom/Kamiyo Gakuen Genkouroku - Kuru Nu Gi A (Japan).iso"
OUTPUT = ROOT / "build/kuru_nu_gi_a_en.iso"
ARCHIVES = ("BACK", "CHARA", "ETC", "MEMORY", "SCRIPT", "SOUND", "SUB", "SYSTEM")
EXECUTABLE = "/SLPM_550.65"


def sha1(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha1").hexdigest()


def read_script():
    """{"scenario/103.json": entries, ...}: every text entry in script/."""
    folder = ROOT / "script"
    return {p.relative_to(folder).as_posix(): json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(folder.rglob("*.json"))}


def files(edit=True, docs=None):
    """{disc path: new bytes} for everything the build writes. docs: text entries (default: script/)."""
    import gfx  # these import this module
    import textio
    executable = disc.read(ORIGINAL, EXECUTABLE)
    archives = {name: uni2.unpack(disc.read(ORIGINAL, f"/UNION/{name}.UNI")) for name in ARCHIVES}
    new = {}
    if edit:
        text = {"ELF": executable, **{f"{name}/{ident}": data for name in textio.ARCHIVES
                                      for ident, data in archives[name]}}
        new = textio.insert(text, docs or read_script(), english_engine=True)
        images = {f"{name}_{ident:05d}": data for name in ("ETC", "BACK") for ident, data in archives[name]}
        for name, data in gfx.redraw_all(images.get).items():
            archive, ident = name.split("_")
            new[f"{archive}/{int(ident)}"] = data
    out = {EXECUTABLE: new.get("ELF", executable)}
    for name, items in archives.items():
        out[f"/UNION/{name}.UNI"] = uni2.pack([(ident, new.get(f"{name}/{ident}", data)) for ident, data in items])
    return out


def build(out, edit=True, docs=None):
    check_rom.check()
    out.parent.mkdir(parents=True, exist_ok=True)
    new = files(edit, docs)
    if edit:
        import movies  # imports this module
        new |= movies.movies()  # kept in build/movies; the first time takes minutes
    moved = disc.patch(ORIGINAL, out, new)
    for path, lba in moved.items():
        print(f"moved {path} to sector {lba}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--identity", action="store_true", help="build without edits and compare with the dump")
    a = ap.parse_args()
    if not a.identity:
        out = build(OUTPUT)
        print(f"{out.relative_to(ROOT).as_posix()} sha1 {sha1(out)}")
        return 0
    out = build(ROOT / "build/identity.iso", edit=False)
    want, got = sha1(ORIGINAL), sha1(out)
    if got != want:
        print(f"identity build differs: {got}, dump is {want} (kept {out})")
        return 1
    out.unlink()
    print(f"identity build matches the dump: {got}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
