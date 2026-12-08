"""The mapper's variation (src/hd/noise.py): a library with its cells in another order holds the same cells,
the totals follow Table 5's metric, and a saving smaller than the spread is flagged, not counted."""

import csv
from pathlib import Path

from src.hd.liberty import cell_areas
from src.hd.noise import DESIGNS, clears, reordered, spread, summary, totals

ROOT = Path(__file__).resolve().parents[2]
LIB = (ROOT / "given/hd_reduced.lib").read_text()


def test_a_reordered_library_holds_the_same_cells_in_another_order():
    again = reordered(LIB, 3)
    assert list(cell_areas(again)) != list(cell_areas(LIB))
    assert cell_areas(again) == cell_areas(LIB) and len(again) == len(reordered(LIB, 4))
    assert again[:again.index("cell (")] == LIB[:LIB.index("cell (")]          # the library's own header stays
    assert reordered(LIB, 3) == again and reordered(LIB, 4) != again           # the seed is the order


def rows(reduced, real):
    """Mappings of every design: reduced[order] and real[order] give the area of script A; B is 10 larger."""
    out = []
    for tag, areas in (("reduced", reduced), ("real", real)):
        for order, a in enumerate(areas):
            for d in DESIGNS:
                out += [dict(library=tag, order=order, design=d, script="A", area_um2=a, cells=1),
                        dict(library=tag, order=order, design=d, script="B", area_um2=a + 10.0, cells=1)]
    return out + [dict(library="reduced", order="again", design=d, script=s, area_um2=reduced[0] + (10.0 if s == "B" else 0), cells=1)
                  for d in DESIGNS for s in "AB"]


CURVE = [dict(cell="(baseline)", change_um2="0.0"), dict(cell="small", change_um2="-2.0"), dict(cell="large", change_um2="-62.0")]


def test_totals_take_the_smaller_script_per_design():
    r = rows([100.0, 104.0], [99.0, 101.0])
    n = len(DESIGNS)
    assert totals(r, "reduced") == {0: 100.0 * n, 1: 104.0 * n} and totals(r, "real", "B") == {0: 109.0 * n, 1: 111.0 * n}
    assert spread([100.0 * n, 104.0 * n]) == 4.0 * n


def test_a_saving_must_be_larger_than_the_spread():
    assert clears(60.0, 24.0)
    lines, ok = summary(rows([100.0, 104.0], [90.0, 91.0]), CURVE)       # spread of the reduced total: 4 a design
    text = "\n".join(lines)
    assert ok and "identical in 12 of 12 mappings" in text
    assert "is below the smallest total without it" in text and f"positive in 4 of 4" in text
    assert "small" in text and "within the spread: flagged" in text and "cells flagged: 1 of 2 (small)" in text
    assert [l for l in lines if l.strip().startswith("large")][0].endswith("larger than the spread")


def test_broken_saving_inside_the_spread_is_flagged():
    assert not clears(24.0, 24.0) and not clears(2.0, 24.0) and not clears(-5.0, 0.0)
    lines, ok = summary(rows([100.0, 130.0], [99.0, 131.0]), CURVE)      # spread 30 a design: both cells inside it
    text = "\n".join(lines)
    assert "is not below the smallest total without it" in text and "cells flagged: 2 of 2 (small, large)" in text


def test_broken_run_that_differs_from_its_repeat_fails():
    r = rows([100.0, 104.0], [99.0, 101.0])
    r[-1] = dict(r[-1], area_um2=r[-1]["area_um2"] + 1.0)
    lines, ok = summary(r, CURVE)
    assert not ok and lines[-1] == "run-to-run check: FAIL" and "identical in 11 of 12 mappings" in "\n".join(lines)


def test_committed_measurement_covers_every_mapping():
    with (ROOT / "results/hd/mapper_noise.csv").open() as f:
        r = list(csv.DictReader(f))
    orders = {x["order"] for x in r} - {"again"}
    assert len(orders) == 10 and len(r) == (2 * len(orders) + 1) * len(DESIGNS) * 2
    text = (ROOT / "results/hd/mapper_noise.txt").read_text()
    assert text.rstrip().endswith("run-to-run check: PASS") and "cells flagged:" in text
    own = {(x["design"], x["script"]): float(x["area_um2"]) for x in r if x["library"] == "reduced" and x["order"] == "0"}
    with (ROOT / "results/table5_best_real.csv").open() as f:           # order 0 is the mapping the tables use
        for t in csv.DictReader(f):
            if t["design"] in DESIGNS:
                assert own[(t["design"], t["baseline_script"])] == float(t["baseline_best_um2"])
