"""The built-image check: a clean build passes, and each way of breaking one is named."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build  # noqa: E402
import engine  # noqa: E402
import movies  # noqa: E402
import romcheck  # noqa: E402
import stcm2  # noqa: E402
import textio  # noqa: E402
import uni2  # noqa: E402

needs_rom = pytest.mark.skipif(not build.ORIGINAL.is_file() or not engine.ARMIPS.is_file(),
                               reason="no dump in rom/ or no armips")


def test_changes_outside_the_allowed_ranges_are_named():
    old = bytes(200)
    new = bytearray(old)
    new[10:14] = b"abcd"
    new[63:66] = b"xyz"      # across the comparison's step
    new[150] = 1
    runs = romcheck.changed_runs(old, bytes(new))
    assert runs == [[10, 14], [63, 66], [150, 151]]
    assert romcheck.outside(runs, [(8, 16), (60, 64), (64, 70)]) == [(150, 151)]
    assert romcheck.outside(runs, [(8, 13), (60, 70), (150, 151)]) == [(10, 14)]


@pytest.fixture(scope="module")
def game():
    """(the dump's files, the same with the translation inserted, script/, the engine's labels)."""
    old, docs = textio.game_files(), build.read_script()
    new = {**old, **textio.insert(old, docs, english_engine=True)}
    return old, new, docs, engine.symbols(old["ELF"])


def text_problems(game, **broken):
    old, new, docs, symbols = game
    return romcheck.check_text(old, {**new, **{k.replace("_", "/"): v for k, v in broken.items()}}, docs, symbols)


def exe_at(data, va, value):
    out = bytearray(data)
    out[engine.file_offset(va):engine.file_offset(va) + len(value)] = value
    return bytes(out)


@needs_rom
def test_a_clean_build_passes(game):
    old, new, docs, _symbols = game
    assert text_problems(game) == []
    assert romcheck.check_executable(old["ELF"], new["ELF"], docs) == []


@needs_rom
def test_a_table_left_japanese_is_named(game):
    bad = text_problems(game, SCRIPT_50=game[0]["SCRIPT/50"])
    assert any(b.startswith("SCRIPT/50:000:surname: the image does not hold") for b in bad)
    assert any(b.startswith("SCRIPT/50:000:surname: Japanese left") for b in bad)


@needs_rom
def test_a_reference_put_back_to_the_original_string_is_named(game):
    old, new = game[0], game[1]
    pair = old["ELF"][engine.file_offset(0x13EFA0):engine.file_offset(0x13EFA8)]
    bad = text_problems(game, ELF=exe_at(new["ELF"], 0x13EFA0, pair))
    assert any(b.startswith("exe:32a660: the reference") for b in bad)
    assert any(b.startswith("exe:32a660: Japanese still read") for b in bad)


@needs_rom
def test_a_jump_destination_that_changed_is_named(game):
    data = bytearray(game[1]["SCRIPT/103"])
    off, params = next((off, params) for off, _c, _op, params, _b in stcm2.parse(bytes(data))[1]
                       if any(p[0] == stcm2.LABEL_PARAM for p in params))
    index = next(i for i, p in enumerate(params) if p[0] == stcm2.LABEL_PARAM)
    struct.pack_into("<I", data, off + 16 + 12 * index + 4, 0)
    assert any(b.startswith("SCRIPT/103: ") for b in text_problems(game, SCRIPT_103=bytes(data)))


@needs_rom
def test_a_line_without_an_entry_is_japanese_with_no_reason(game):
    old, _new, docs, symbols = game
    dropped = next(e for e in docs["scenario/103.json"] if e["box"] == "dialogue")
    fewer = {**docs, "scenario/103.json": [e for e in docs["scenario/103.json"] if e is not dropped]}
    new = {**old, **textio.insert(old, fewer, english_engine=True)}
    bad = romcheck.check_text(old, new, fewer, symbols)
    assert any(b.startswith(f"{dropped['id']}: Japanese left") for b in bad)


@needs_rom
def test_japanese_in_an_executable_slot_needs_a_reason(game):
    old, new, docs, _symbols = game
    broken = exe_at(new["ELF"], 0x220CFB, "\u6f22".encode("cp932"))  # a listed run, but not the dump's bytes
    bad = romcheck.japanese_in_elf(old["ELF"], broken, docs["exe.json"], textio.read_classes(romcheck.CLASSES),
                                   romcheck.read_accepted())
    assert any(b.startswith("0x220cfb phase 0: Japanese with no reason") for b in bad)


@needs_rom
def test_the_instruction_behind_a_patch_may_not_change(game):
    old, new, docs, _symbols = game
    bad = romcheck.check_executable(old["ELF"], exe_at(new["ELF"], 0x219A2C, bytes(4)), docs)
    assert any("changed outside the allowed ranges" in b for b in bad)


@needs_rom
def test_patch_sites_are_exact_and_nothing_jumps_into_one(game):
    elf = game[0]["ELF"]
    sites = romcheck.asm_sites(elf)
    assert (0x219A28, 0x219A2C) in sites and romcheck.check_sites(elf, sites) == []
    assert romcheck.check_targets(elf, sites) == []
    wider = [(a, b + 4 if a == 0x219A28 else b) for a, b in sites]
    assert any("not a site" in b for b in romcheck.check_sites(elf, wider))
    jumping = exe_at(elf, 0x219A10, struct.pack("<I", 2 << 26 | 0x219A2C >> 2))
    assert any("inside the patch" in b for b in romcheck.check_targets(jumping, wider))


def test_a_movie_must_be_the_recorded_encode_of_the_current_inputs():
    source, built = b"original movie", b"english movie"
    inputs = movies.digest("OP", source)
    mark = f"{inputs} {__import__('hashlib').sha1(built).hexdigest()}"
    assert romcheck.check_movie("OP", source, built, mark) == []
    assert "original movie" in romcheck.check_movie("OP", source, source, mark)[0]
    assert "no record" in romcheck.check_movie("OP", source, built, None)[0]
    assert "no record" in romcheck.check_movie("OP", source, built, inputs)[0]
    assert "other inputs" in romcheck.check_movie("OP", b"another source", built, mark)[0]
    assert "not the movie" in romcheck.check_movie("OP", source, built[:-1], mark)[0]


def test_a_damaged_picture_is_named():
    want = uni2.pack([(1, b"a" * 32), (2, b"picture!" * 4)])
    got = uni2.pack([(1, b"a" * 32), (2, b"damaged!" * 4)])
    assert romcheck.check_same("/UNION/ETC.UNI", want, want) == []
    assert romcheck.check_same("/UNION/ETC.UNI", want, got)[0].startswith("ETC/2: ")
