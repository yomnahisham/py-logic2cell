"""Why some of our cells are wider than HD's cell of the same function: both layouts measured the same way.

    python -m src.cell.wider      -> results/wider_than_hd.txt, results/wider_than_hd.csv
    exit 1 if a cell is wider than HD's and no measured difference accounts for it

Every pair of results/table6_vs_hd.csv is measured (the .csv); the text gives the pairs with extra sites and
their causes, and which HD cells contact an input outside the npc band or bend a gate. For our layout
(cells/<name>/cell.gds) and HD's (the installed GDS) the script measures, from the shapes alone:
  columns        gates in the NMOS row (a transistor pair each), and the transistors of the cell;
  span           first gate to last gate, per row, in um: what the gates and what sits between them take;
  bent gates     gates whose NMOS and PMOS channels are more than BEND apart in x: the poly jogs between the
                 rows, so the two rows can have different pitches;
  breaks         diffusion breaks per row;
  poly contacts  contacts on poly, and how many of them sit outside the npc band (Table 2 of the option 1
                 handout wants every input pin in that band);
  met1           met1 shapes that are not the two rails.
A cause is stated only where the two layouts differ in one of these, by the rules in causes(). What HD does
and the generator does not is then one of: it contacts an input outside the npc band (the handout does not
allow it here), it bends gates, it joins the gates of one input in poly and contacts them once, or it uses
another network with fewer columns or fewer breaks.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import klayout.db as kdb

from src.cell import compare as c
from src.cell.layout import PAD_CUT

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / "results/table6_vs_hd.csv"
OUT = ROOT / "results/wider_than_hd.txt"
SITE = 0.46
BAND_Y = sum(PAD_CUT) / 2       # centre of a poly contact in the npc band
BEND = 0.03                     # um; a smaller offset between a gate's two channels changes no pitch
FIELDS = ["cell", "layout", "sites", "transistors", "columns", "span_n_um", "span_p_um", "bent_gates", "largest_bend_um",
          "breaks_n", "breaks_p", "poly_contacts", "contacts_outside_band", "met1_inside"]


def measure(layout, cell) -> dict:
    """The measures of one layout (see the module text)."""
    dbu = layout.dbu
    poly = c.region(layout, cell, (66, 20)).merged()
    diff = c.region(layout, cell, (65, 20))
    licon = c.region(layout, cell, (66, 44))
    rows = {"n": [], "p": []}
    bends = []
    for shape in poly.each():
        at = {"n": [], "p": []}
        for channel in (kdb.Region(shape) & diff).each():
            box = channel.bbox().to_dtype(dbu)
            at["n" if box.center().y < 1.2 else "p"].append(round(box.center().x, 3))
        for row in at:
            rows[row] += at[row]
        if len(at["n"]) == len(at["p"]) == 1:       # one transistor pair on this poly: is it straight?
            bends.append(round(abs(at["n"][0] - at["p"][0]), 3))
    strips = {"n": 0, "p": 0}
    for box in c.boxes(layout, cell, (65, 20)):
        strips["n" if box.top < 1.2 else "p"] += 1
    contacts = [b.bbox().to_dtype(dbu).center().y for b in ((licon & poly) - diff).merged().each()]
    boundary = c.boxes(layout, cell, (236, 0))
    width = boundary[0].width() if boundary else cell.bbox().to_dtype(dbu).width()
    span = lambda xs: round(max(xs) - min(xs), 3) if xs else 0.0
    return dict(sites=round(width / SITE), transistors=len(rows["n"]) + len(rows["p"]), columns=len(rows["n"]),
                span_n_um=span(rows["n"]), span_p_um=span(rows["p"]),
                bent_gates=sum(b > BEND for b in bends), largest_bend_um=max(bends, default=0.0),
                breaks_n=strips["n"] - 1, breaks_p=strips["p"] - 1, poly_contacts=len(contacts),
                contacts_outside_band=sum(abs(y - BAND_Y) > 0.05 for y in contacts),
                met1_inside=max(0, len(c.boxes(layout, cell, (68, 20))) - 2))


def causes(ours: dict, hd: dict) -> list[str]:
    """What differs between the two layouts that costs width, in words. Empty if nothing measured differs."""
    found = []
    if hd["contacts_outside_band"] > ours["contacts_outside_band"]:
        found.append(f"HD contacts {hd['contacts_outside_band']} of its {hd['poly_contacts']} inputs' gates outside the npc "
                     f"band, beside a diffusion row; Table 2 of the handout wants every input pin in the band, so ours are")
    if hd["bent_gates"] > ours["bent_gates"]:
        found.append(f"HD bends {hd['bent_gates']} of its {hd['columns']} gates between the rows (by up to "
                     f"{hd['largest_bend_um']:.3f} um), so a contact fits beside a gate in one row where the other row is "
                     f"tight; the generator draws every gate straight, with one pitch for both rows")
    if ours["columns"] > hd["columns"]:
        found.append(f"our network has {ours['columns'] - hd['columns']} more gate column(s): {ours['transistors']} "
                     f"transistors against HD's {hd['transistors']}")
    more = (ours["breaks_n"] + ours["breaks_p"]) - (hd["breaks_n"] + hd["breaks_p"])
    if more > 0:
        found.append(f"{more} more diffusion break(s): n {ours['breaks_n']}, p {ours['breaks_p']} against HD's n "
                     f"{hd['breaks_n']}, p {hd['breaks_p']}")
    if hd["columns"] > hd["poly_contacts"] and ours["columns"] <= ours["poly_contacts"]:
        found.append(f"HD joins the gates of one input in poly and contacts them once ({hd['poly_contacts']} contacts for "
                     f"{hd['columns']} gates); ours contacts each gate ({ours['poly_contacts']} for {ours['columns']}), and "
                     f"a column with a contact and a crossing beside it is wider")
    return found


def pitch(m: dict) -> float:
    """The mean gate pitch of the wider row, um."""
    return max(m["span_n_um"], m["span_p_um"]) / max(1, m["columns"] - 1)


def pairs() -> list[dict]:
    with TABLE.open() as f:
        return list(csv.DictReader(f))


def wider_cells() -> list[dict]:
    return [r for r in pairs() if int(r["extra_sites"]) > 0]


def main() -> int:
    lines = ["Cells wider than HD's cell of the same function (results/table6_vs_hd.csv), both layouts measured from "
             "their shapes (src/cell/wider.py)", ""]
    rows, ok, wide, outside, bent = [], True, 0, [], []
    for r in pairs():
        ours = measure(*c.load(ROOT / "cells" / r["cell"] / "cell.gds"))
        hd = measure(*c.load(c.HD_GDS, r["hd"]))
        ok &= ours["sites"] == int(r["sites_ours"]) and hd["sites"] == int(r["sites_hd"])   # the same cells as Table 6
        rows += [dict(cell=r["cell"], layout="ours", **ours), dict(cell=r["cell"], layout="hd", **hd)]
        outside += [r["hd"].replace(c.PREFIX, "")] if hd["contacts_outside_band"] else []
        bent += [r["hd"].replace(c.PREFIX, "")] if hd["bent_gates"] else []
        ok &= ours["contacts_outside_band"] == 0 and ours["bent_gates"] == 0        # what the generator never draws
        if int(r["extra_sites"]) <= 0:
            continue
        wide += 1
        why = causes(ours, hd)
        ok &= bool(why)
        lines.append(f"{r['cell']} ({r['function']}): {ours['sites']} sites against {hd['sites']}")
        lines.append(f"  {'':5s}" + "".join(f"{k:>23s}" for k in FIELDS[3:]))
        for tag, m in (("ours", ours), ("hd", hd)):
            lines.append(f"  {tag:5s}" + "".join(f"{m[k]:>23}" for k in FIELDS[3:]))
        lines += [f"  cause: {w}" for w in why] or ["  cause: none measured"]
        lines.append(f"  mean gate pitch: ours {pitch(ours):.3f} um, HD {pitch(hd):.3f} um")
        lines.append("")
    n = len(rows) // 2
    lines += [f"HD cells of the {n} pairs with an input contacted outside the npc band: {len(outside)} ({', '.join(outside) or 'none'}); "
              f"ours: none",
              f"HD cells of the {n} pairs with a bent gate: {len(bent)} ({', '.join(bent) or 'none'}); ours: none", ""]
    ok &= wide > 0
    lines.append(f"every wider cell has a measured cause: {'PASS' if ok and rows else 'FAIL'}")
    OUT.write_text("\n".join(lines) + "\n")
    with OUT.with_suffix(".csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print("\n".join(lines))
    return 0 if ok and rows else 1


if __name__ == "__main__":
    sys.exit(main())
