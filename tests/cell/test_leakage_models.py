"""Leakage with the transistors' typical-leakage models (characterize.leak_corner, leak_models), and the
reading of the timing validation's largest relative errors (src/cell/char_outliers.py)."""

import csv
import re
from pathlib import Path

import pytest

from src.cell import characterize as ch
from src.cell.char_outliers import near_zero
from src.cell.liberty_write import POWER_NOTE, POWER_NOTE_LEAK, power_note

ROOT = Path(__file__).resolve().parents[2]
TT = '''* SKY130 Spice File.
.include "../../../libs.ref/sky130_fd_pr/spice/sky130_fd_pr__nfet_01v8__tt.pm3.spice"
.include "../../../libs.ref/sky130_fd_pr/spice/sky130_fd_pr__nfet_01v8__mismatch.corner.spice"
.include "../../../libs.ref/sky130_fd_pr/spice/sky130_fd_pr__pfet_01v8_hvt__tt.pm3.spice"
.include "../../../libs.ref/sky130_fd_pr/spice/sky130_fd_pr__npn_05v5__t.corner.spice"
.include "tt/nonfet.spice"
.include "../all.spice"
'''
CORNERS = Path("/pdk/libs.tech/ngspice/corners")
needs_pdk = pytest.mark.skipif(not ch.MODELS.is_file(), reason="the PDK is not installed")


def test_each_transistor_model_is_replaced_by_its_leakage_model():
    text, swapped = ch.leak_corner(TT, CORNERS, exists=lambda p: "tt_leak" in p.name)
    assert swapped == ["sky130_fd_pr__nfet_01v8__tt_leak.pm3.spice", "sky130_fd_pr__pfet_01v8_hvt__tt_leak.pm3.spice"]
    assert '.include "/pdk/libs.ref/sky130_fd_pr/spice/sky130_fd_pr__nfet_01v8__tt_leak.pm3.spice"' in text
    assert '.include "/pdk/libs.ref/sky130_fd_pr/spice/sky130_fd_pr__nfet_01v8__mismatch.corner.spice"' in text     # as it was
    assert '.include "/pdk/libs.tech/ngspice/corners/tt/nonfet.spice"' in text and '.include "/pdk/libs.tech/ngspice/all.spice"' in text
    assert "__tt.pm3" not in text and text.startswith("* SKY130 Spice File.\n")


def test_broken_pdk_without_a_leakage_model_keeps_tt_and_says_so():
    text, swapped = ch.leak_corner(TT, CORNERS, exists=lambda p: "nfet_01v8__tt_leak" in p.name)
    assert swapped == ["sky130_fd_pr__nfet_01v8__tt_leak.pm3.spice"]
    assert "sky130_fd_pr__pfet_01v8_hvt__tt.pm3.spice" in text
    assert [m for m in ch.LEAK_NEEDED if m not in swapped] == ["sky130_fd_pr__pfet_01v8_hvt__tt_leak.pm3.spice"]


@needs_pdk
def test_the_installed_pdk_gives_a_leakage_library(tmp_path):
    lib = ch.leak_models(tmp_path)
    text = lib.read_text()
    assert text.startswith(f".lib {ch.LEAK_CORNER}\n") and text.rstrip().endswith(f".endl {ch.LEAK_CORNER}")
    corner = Path(re.search(r'\.include "([^"]*_corner\.spice)"', text)[1]).read_text()
    assert all(m in corner for m in ch.LEAK_NEEDED) and "nfet_01v8__tt.pm3" not in corner
    assert all(Path(p).is_file() for p in re.findall(r'\.include "([^"]+)"', text + corner))         # nothing relative left


def entry(table, slew, ours, hd):
    return dict(table=table, slew_ns=str(slew), ours=str(ours), hd=str(hd))


def test_a_few_picoseconds_at_a_slow_ramp_are_a_near_zero_reference():
    assert near_zero(entry("cell_fall", 1.5, 0.01556, 0.0032486))          # the +379% entry: 12 ps of 1500


def test_broken_outlier_that_is_a_real_error_is_not_explained_away():
    assert not near_zero(entry("cell_fall", 0.1, 0.48, 0.1))               # +380% of a delay as long as the ramp
    assert not near_zero(entry("cell_fall", 1.5, 0.060, 0.0032486))        # near zero in HD, but 57 ps off: over 2%
    assert not near_zero(entry("fall_transition", 1.5, 0.01556, 0.0032486))        # a transition is never near zero


def test_committed_power_validation_uses_the_leakage_models():
    text = (ROOT / "results/power_validation.txt").read_text()
    new = float(re.search(r"^leakage\s+\d+ entries\s+median \|error\|\s+([\d.]+)%", text, re.M)[1])
    old = float(re.search(r"^leakage_tt_models\s+\d+ entries\s+median \|error\|\s+([\d.]+)%", text, re.M)[1])
    assert new < 5 < 50 < old
    with (ROOT / "results/power_validation_entries.csv").open() as f:
        kinds = [r["kind"] for r in csv.DictReader(f)]
    assert kinds.count("leakage") == kinds.count("leakage_tt_models") == 34 and kinds.count("rise_power") == 126
    assert (ROOT / "results/char_validation_outliers.txt").read_text().rstrip().endswith("PASS")


def test_the_note_in_a_library_names_the_leakage_it_holds():
    assert "tt_leak" in power_note([dict(leakage_models="tt_leak"), dict(leakage_models="tt_leak")])
    assert power_note([dict(leakage_models="tt_leak")]) == POWER_NOTE_LEAK != POWER_NOTE


def test_broken_note_for_a_run_measured_with_the_tt_models():
    """A run that does not name its leakage models, or one such run among others, keeps the old warning."""
    assert "2-4x low" in power_note([dict()]) and power_note([dict()]) == POWER_NOTE
    assert power_note([dict(leakage_models="tt_leak"), dict()]) == POWER_NOTE
    assert power_note([dict(leakage_models="tt")]) == POWER_NOTE and power_note([]) == POWER_NOTE
