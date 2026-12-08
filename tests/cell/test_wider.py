"""Why a cell is wider than HD's (src/cell/wider.py): the measures of a layout, the rules that turn a
difference into a cause, and the broken case of two layouts that do not differ."""

import csv
from pathlib import Path

import pytest

from src.cell import compare as c
from src.cell.wider import causes, measure, pairs, wider_cells

ROOT = Path(__file__).resolve().parents[2]
SAME = dict(sites=4, transistors=6, columns=3, span_n_um=0.9, span_p_um=0.9, bent_gates=0, largest_bend_um=0.0,
            breaks_n=0, breaks_p=0, poly_contacts=3, contacts_outside_band=0, met1_inside=0)
needs_pdk = pytest.mark.skipif(not Path(c.HD_GDS).is_file(), reason="the HD GDS is not installed")


def test_our_nand2_is_measured_from_its_shapes():
    m = measure(*c.load(ROOT / "cells/dd2_gc1__nand2_1/cell.gds"))
    assert (m["sites"], m["transistors"], m["columns"], m["poly_contacts"]) == (3, 4, 2, 2)
    assert (m["span_n_um"], m["span_p_um"], m["bent_gates"], m["breaks_n"], m["breaks_p"]) == (0.42, 0.42, 0, 0, 0)
    assert m["contacts_outside_band"] == 0 and m["met1_inside"] == 0


def test_broken_pair_that_does_not_differ_has_no_cause():
    assert causes(dict(SAME), dict(SAME)) == []
    assert causes(dict(SAME, sites=5, span_n_um=1.02, span_p_um=1.02), dict(SAME)) == []    # wider, and nothing says why


def test_each_difference_gives_its_cause():
    assert "outside the npc band" in causes(dict(SAME), dict(SAME, contacts_outside_band=1))[0]
    assert "bends 2 of its 3 gates" in causes(dict(SAME), dict(SAME, bent_gates=2, largest_bend_um=0.06))[0]
    assert "1 more gate column(s): 8 transistors against HD's 6" in causes(dict(SAME, columns=4, transistors=8, poly_contacts=4), dict(SAME))[0]
    assert "2 more diffusion break(s)" in causes(dict(SAME, breaks_n=1, breaks_p=1), dict(SAME))[0]
    assert "contacts them once (2 contacts for 3 gates)" in causes(dict(SAME), dict(SAME, poly_contacts=2))[0]


def test_a_difference_in_hds_disfavour_is_not_a_cause():
    assert causes(dict(SAME, contacts_outside_band=1), dict(SAME)) == []
    assert causes(dict(SAME), dict(SAME, breaks_p=1, columns=4, transistors=8, poly_contacts=4)) == []


@needs_pdk
def test_hds_o22ai_bends_its_gates_and_ours_does_not():
    hd = measure(*c.load(c.HD_GDS, c.PREFIX + "o22ai_1"))
    ours = measure(*c.load(ROOT / "cells/dd2_gc1__o22ai_1/cell.gds"))
    assert (hd["sites"], ours["sites"], hd["contacts_outside_band"], ours["bent_gates"]) == (5, 6, 0, 0)
    assert hd["bent_gates"] == 2 and hd["span_n_um"] < ours["span_n_um"]


def test_committed_file_gives_a_cause_for_every_wider_cell():
    text = (ROOT / "results/wider_than_hd.txt").read_text()
    names = [r["cell"] for r in wider_cells()]
    assert names == ["dd2_gc1__o21ai_1", "dd2_gc1__o22ai_1", "dd2_gc1__maj3_1", "dd2_gc1__xor2_1"]
    for name in names:
        block = text.split(name + " (")[1].split("\n\n")[0]
        assert "cause: " in block and "cause: none measured" not in block, name
    assert text.rstrip().endswith("every wider cell has a measured cause: PASS")
    assert "outside the npc band: 2 (o21ai_1, mux2_1); ours: none" in text
    with (ROOT / "results/wider_than_hd.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert [(r["cell"], r["layout"]) for r in rows] == [(p["cell"], tag) for p in pairs() for tag in ("ours", "hd")]
    assert len(rows) == 28 and not any(int(r["bent_gates"]) or int(r["contacts_outside_band"]) for r in rows if r["layout"] == "ours")
