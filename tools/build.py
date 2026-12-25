"""build.py: the English disc image from the original dump.

    python -X utf8 tools/build.py              -> build/kuru_nu_gi_a_en.iso
    python -X utf8 tools/build.py --identity   no edits: unpack, repack and rebuild, then compare with rom.sha1

Every archive goes through unpack and pack, and every touched file through disc.patch, edits or not. Exit code:
0 on success; with --identity, only when the rebuilt image is byte-identical to the dump."""
import argparse
import hashlib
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


def files(edit=True):
    """{disc path: new bytes} for everything the build writes."""
    out = {EXECUTABLE: disc.read(ORIGINAL, EXECUTABLE)}
    for name in ARCHIVES:
        path = f"/UNION/{name}.UNI"
        items = uni2.unpack(disc.read(ORIGINAL, path))
        out[path] = uni2.pack(items)  # later phases edit `items` here when `edit` is true
    return out


def build(out, edit=True):
    check_rom.check()
    out.parent.mkdir(parents=True, exist_ok=True)
    moved = disc.patch(ORIGINAL, out, files(edit))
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
