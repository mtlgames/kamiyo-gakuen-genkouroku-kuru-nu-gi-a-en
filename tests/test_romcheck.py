"""The built-image check: a write outside the allowed ranges is caught."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import romcheck  # noqa: E402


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
