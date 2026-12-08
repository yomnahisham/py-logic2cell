"""Functions that are not inverters around one stage (network.decompose), built and checked in full: the
layout, DRC in a row with tap cells, LVS, RC-LVS, abutment, the layer check and the truth table by ngspice.

    python -m src.cell.any_function [names]     -> cells_any/<name>/, results/any_function.csv
    exit 1 if a cell that was drawn fails a check

A function whose network cannot be drawn in one row is refused with the reason, as any request is; its
row says so, and which functions must be drawn is fixed in tests/cell/test_any_function.py.

Requests: requests/any/*.json, the functions the generator refused before it could split any function
(AND4, NAND4, OR4, XOR3, XOR4, (A ^ B) & C, (A ^ B) | (C & D)). `names` are file names without .json; with
names given, only those are built and the rows of the others are kept as they are.

The cells go to cells_any/ and not to cells/. They show that the generator draws these functions and that
the layouts pass the same checks as a delivered cell; they are not part of the delivered library: they
have no Liberty or Verilog view, and Option 2's selection does not use them. Where HD has a cell of the
same function the file gives its width, read from the area in HD's Liberty file.
"""

from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

from src.cell import build as b
from src.hd.liberty import cell_areas

ROOT = Path(__file__).resolve().parents[2]
REQUESTS = ROOT / "requests/any"
FOLDER = "cells_any"
OUT = ROOT / "results/any_function.csv"
SITE_AREA = 0.46 * 2.72         # um2, one site of the HD row
# HD's cell of the same function, where it has one
HD = {"and4_1": "and4_1", "nand4_1": "nand4_1", "or4_1": "or4_1", "xor3_1": "xor3_1"}
FIELDS = ["cell", "expression", "truth_table", "status", "stages", "transistors", "width_sites", "area_um2",
          "drc", "lvs", "rc_lvs", "abutment", "layers", "truth_table_check", "hazards", "hd_cell", "hd_width_sites",
          "reason"]


def passes(row: dict) -> bool:
    """A row of results/any_function.csv is good when the cell was built and every check is clean."""
    return (row["status"] == "pass" and str(row["drc"]) == "0" and row["lvs"] == "match" and row["rc_lvs"] == "match"
            and str(row["abutment"]) == "0" and row["layers"] == "pass" and row["truth_table_check"] == "pass")


def hd_sites() -> dict[str, int]:
    """Width in sites of each HD cell named in HD, or nothing when HD's Liberty file is not installed."""
    lib = os.getenv("HD_LIB_FULL")
    if not lib or not (ROOT / lib).is_file():
        return {}
    areas = cell_areas((ROOT / lib).read_text())
    return {short: round(areas[f"sky130_fd_sc_hd__{short}"][0] / SITE_AREA) for short in set(HD.values())
            if areas.get(f"sky130_fd_sc_hd__{short}", (None,))[0]}


def hazards(name: str) -> int | str:
    """Steps of the transient simulation where several inputs changed at once and the output, which keeps
    its value, crossed VDD/2 (simulate.judge): listed in the cell's report, not a failed check."""
    report = ROOT / FOLDER / name / "report.json"
    if not report.is_file():
        return ""
    return len(json.loads(report.read_text()).get("simulation", {}).get("transient", {}).get("hazards", []))


def row_of(request: Path, response: dict, hd: dict[str, int]) -> dict:
    data, checks = json.loads(request.read_text()), response.get("checks") or {}
    short = HD.get(request.stem, "")
    return dict(cell=data["name"], expression=data["expression"], truth_table=data["truth_table"],
                status=response["status"], stages=response.get("stages", ""), transistors=response.get("transistors", ""),
                width_sites=response.get("width_sites", ""), area_um2=response.get("area_um2", ""),
                drc=checks.get("drc", ""), lvs=checks.get("lvs", ""), rc_lvs=checks.get("rc_lvs", ""),
                abutment=checks.get("abutment", ""), layers=checks.get("layers", ""),
                truth_table_check=checks.get("truth_table", ""),
                hazards=hazards(data["name"]) if checks else "", hd_cell=f"sky130_fd_sc_hd__{short}" if short else "",
                hd_width_sites=hd.get(short, ""), reason=response.get("reason") or "")


def main(names: list[str]) -> int:
    requests = sorted(REQUESTS.glob("*.json"))
    unknown = set(names) - {r.stem for r in requests}
    if unknown:
        raise SystemExit(f"any_function: no request {', '.join(sorted(unknown))} in {REQUESTS.relative_to(ROOT)}/")
    b.CELLS["handout"] = FOLDER
    hd, rows = hd_sites(), []
    for request in requests:
        out = ROOT / FOLDER / json.loads(request.read_text())["name"] / "response.json"
        if not names or request.stem in names:
            response = b.build(request)
        elif out.is_file():
            response = json.loads(out.read_text())
        else:
            continue
        rows.append(row_of(request, response, hd))
        print(f"{rows[-1]['cell']}: {'PASS' if passes(rows[-1]) else 'FAIL'}, {rows[-1]['transistors']} transistors, "
              f"{rows[-1]['width_sites']} sites {rows[-1]['reason']}", flush=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    good = sum(passes(r) for r in rows)
    print(f"{good} of {len(rows)} built and clean -> {OUT.relative_to(ROOT)}")
    refused = [r for r in rows if r["status"] != "pass" and r["drc"] == ""]     # no layout: nothing to check
    for r in refused:
        print(f"  {r['cell']} has no layout: {r['reason']}")
    # a cell that was drawn and fails a check is an error; one that cannot be drawn is a stated limit
    return 0 if rows and good + len(refused) == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
