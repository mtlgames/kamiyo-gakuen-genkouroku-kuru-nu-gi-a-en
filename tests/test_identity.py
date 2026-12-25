"""Identity build: unpack and repack with no edits gives the original bytes; grown files stay readable."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import disc  # noqa: E402
import uni2  # noqa: E402

needs_rom = pytest.mark.skipif(not build.ORIGINAL.is_file(), reason="no dump in rom/")


@needs_rom
@pytest.mark.parametrize("name", build.ARCHIVES)
def test_archive_repacks_byte_identical(name):
    data = disc.read(build.ORIGINAL, f"/UNION/{name}.UNI")
    assert uni2.pack(uni2.unpack(data)) == data


@needs_rom
def test_both_file_systems_name_the_same_extents():
    with open(build.ORIGINAL, "rb") as f:
        iso, udf = disc.iso_files(f), disc.udf_files(f)
    assert {e[:2] for e in iso.values()} == set(udf)


def test_pack_rounds_entries_to_sectors():
    items = [(3, b"a" * 2049), (7, b""), (9, b"b")]
    assert uni2.unpack(uni2.pack(items)) == items
    assert len(uni2.pack(items)) % uni2.SECTOR == 0


@needs_rom
@pytest.mark.slow
def test_identity_build():
    assert subprocess.call([sys.executable, "-X", "utf8", str(ROOT / "tools/build.py"), "--identity"]) == 0


@needs_rom
@pytest.mark.slow
def test_a_grown_and_a_shrunk_file_stay_readable_from_both_file_systems(tmp_path):
    out = tmp_path / "moved.iso"
    script = disc.read(build.ORIGINAL, "/UNION/SCRIPT.UNI") + b"x" * 5000
    sub = disc.read(build.ORIGINAL, "/UNION/SUB.UNI")[:-3000]
    moved = disc.patch(build.ORIGINAL, out, {"/UNION/SCRIPT.UNI": script, "/UNION/SUB.UNI": sub})
    assert moved == {"/UNION/SCRIPT.UNI": disc.FREE_START}
    with open(out, "rb") as f:
        iso, udf = disc.iso_files(f), disc.udf_files(f)
    assert {e[:2] for e in iso.values()} == set(udf)
    assert disc.read(out, "/UNION/SCRIPT.UNI") == script
    assert disc.read(out, "/UNION/SUB.UNI") == sub
    assert out.stat().st_size == build.ORIGINAL.stat().st_size
    out.unlink()
