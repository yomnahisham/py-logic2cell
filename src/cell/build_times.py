"""What building every cell takes, and what the search's limits are needed for, measured over the whole cell set.

    python -m src.cell.build_times --build [--redo] [--only <name> ...]   build every request of `make all` again,
                                                                          into build/times/ (nothing in cells/ changes)
    python -m src.cell.build_times      -> results/build_times.csv, results/build_times.txt from build/times/
    exit 1 if a request has no timed report, or a rebuilt layout differs from the delivered one (two verdicts)

Each build writes the seconds of its steps and what its search did into report.json (key "build", see
src/cell/build.py). This script builds the requests one after another, as `make all` does, and puts together:
  the time per cell, and how it splits into the search for an order and the checks of the chosen layout;
  what the chosen order of each cell needed, against the limits in src/cell/layout.py and src/cell/build.py
  that were set from single cells: where it stood in the list of orders (MAX_TOTAL_ORDERS), the crossing
  choices tried (TRY_BUDGET), the layouts drawn (PLACE_BUDGET), the widenings looked at (MAX_WIDENINGS) and
  the rounds of the targeted widening (MAX_GROWTH);
  whether the layout built again is the delivered one, shape for shape, and its width if it is not.
An order that is drawn again in search of a plan on li alone (the build's li retry) has limits of its own, so
what it took is not held against TRY_BUDGET and PLACE_BUDGET.
The times are of one run on one machine (its processor count is in the text); the counts do not depend on
the machine. A limit is only held against what the chosen orders needed: what a lower limit would save in
time on the orders that are given up was not measured.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = "build/times"
OUT = ROOT / "results/build_times.txt"
# the requests `make all` builds, in its order, and whether each is compared with the installed HD cell (--hd)
LISTS = (("hd", True), ("test", False), ("candidates", False), ("sizing", False))
FIELDS = ["cell", "requests", "status", "width_sites", "total_s", "search_s", "layout_s", "drc_lvs_s", "simulation_s",
          "passes", "orders_listed", "orders_tried", "orders_drawn", "orders_cut", "chosen_pass", "chosen_rank",
          "chosen_tries", "chosen_drawn", "chosen_widenings", "chosen_grown", "chosen_li_retry", "same_as_delivered",
          "delivered_sites"]
SEARCH_STEPS = ("euler orders and placement", "orders and placement")


def requests() -> list[tuple[Path, str | None, str]]:
    """(request file, HD cell to compare with or None, the folder's name), in the order `make all` builds them."""
    return [(path, path.stem if hd else None, folder)
            for folder, hd in LISTS for path in sorted((ROOT / "requests" / folder).glob("*.json"))]


def limits() -> dict:
    """The limits held against the measurement, read from the code so that the text cannot go stale."""
    from src.cell import build as b, layout as l
    return dict(MAX_TOTAL_ORDERS=b.MAX_TOTAL_ORDERS, TRY_BUDGET=l.TRY_BUDGET, PLACE_BUDGET=l.PLACE_BUDGET,
                MAX_WIDENINGS=l.MAX_WIDENINGS, MAX_GROWTH=l.MAX_GROWTH)


def same_layout(a: Path, b: Path) -> bool:
    """Whether two GDS files hold the same shapes on the same layers (klayout's layout diff)."""
    import klayout.db as kdb
    one, two = kdb.Layout(), kdb.Layout()
    one.read(str(a))
    two.read(str(b))
    return kdb.LayoutDiff().compare(one, two)


def row(name: str, folder: str, report: dict | None, response: dict, same: bool | None, delivered_sites="") -> dict:
    """One line of the table. A cell without a timed report (none written, or written by an older build) has
    status "not timed" and no numbers: it must not count as measured."""
    out = dict.fromkeys(FIELDS, "")
    out.update(cell=name, requests=folder, status=response.get("status", "no response"))
    run = (report or {}).get("build")
    if not run:
        out["status"] = "not timed" if response.get("status") == "pass" else out["status"]
        return out
    seconds, did, chosen = run["seconds"], run["search"], run["search"].get("chosen", {})
    layout = seconds.get("chosen_layout", {})
    out.update(width_sites=response.get("width_sites", ""), total_s=seconds["total"],
               search_s=round(sum(seconds["steps"].get(s, 0) for s in SEARCH_STEPS), 2),
               layout_s=seconds["steps"].get("chosen layout", ""),
               drc_lvs_s=layout.get("drc, extraction and lvs", ""), simulation_s=layout.get("simulation", ""),
               passes=did["passes"], orders_listed=did["orders_listed"], orders_tried=did["orders_tried"],
               orders_drawn=did["orders_drawn"], orders_cut=did["orders_cut"],
               chosen_pass=chosen.get("pass", ""), chosen_rank=chosen.get("rank", ""), chosen_tries=chosen.get("tries", ""),
               chosen_drawn=chosen.get("drawn", ""), chosen_widenings=chosen.get("widenings", ""),
               chosen_grown=chosen.get("grown", ""), chosen_li_retry="yes" if chosen.get("li_retry") else "no",
               same_as_delivered={True: "yes", False: "no", None: ""}[same], delivered_sites=delivered_sites)
    return out


BUDGETED = ("chosen_tries", "chosen_drawn")      # what TRY_BUDGET and PLACE_BUDGET bound; not in the li retry


def largest(rows: list[dict], field: str) -> tuple[int, str, int]:
    """The largest value of a field over the timed cells, the cell that has it, and the next largest. An order
    of the li retry is left out of the fields its own limits bound."""
    values = sorted(((int(r[field]), r["cell"]) for r in rows
                     if r[field] != "" and not (field in BUDGETED and r["chosen_li_retry"] == "yes")), reverse=True)
    if not values:
        return 0, "none", 0
    return values[0][0], values[0][1], values[1][0] if len(values) > 1 else 0


def summary(rows: list[dict], limit: dict, cores: int, jobs: int) -> tuple[list[str], bool]:
    """The text, and whether every request was timed and every rebuilt layout is the delivered one."""
    timed = [r for r in rows if r["total_s"] != ""]
    short = lambda name: name.replace("dd2_gc1__", "")
    total, search = sum(float(r["total_s"]) for r in timed), sum(float(r["search_s"]) for r in timed)
    lines = [f"Building every request of `make all` again, one after another (src/cell/build_times.py): {len(rows)} requests, "
             f"{len(timed)} timed, on {cores} processors with {jobs} orders placed at once",
             "The times are of this run and this machine; the counts are the same on any machine.", "",
             f"all cells: {total / 60:.1f} min, of which the search for an order {search / 60:.1f} min "
             f"({100 * search / total if total else 0:.0f}%) and the chosen layouts' checks {(total - search) / 60:.1f} min", "",
             f"{'cell':22s}{'total s':>10s}{'search s':>10s}{'checks s':>10s}{'orders tried':>14s}{'drawn':>7s}"]
    for r in sorted(timed, key=lambda r: -float(r["total_s"]))[:8]:
        lines.append(f"{short(r['cell']):22s}{float(r['total_s']):>10.1f}{float(r['search_s']):>10.1f}"
                     f"{float(r['total_s']) - float(r['search_s']):>10.1f}{r['orders_tried']:>14}{r['orders_drawn']:>7}")
    half = sorted(float(r["total_s"]) for r in timed)
    lines += [f"(the 8 slowest; median over all {len(timed)}: {half[len(half) // 2] if half else 0:.1f} s)", "",
              "The limits set from single cells, against what the chosen order of each cell needed:"]
    for name, field, what in (("MAX_TOTAL_ORDERS", "chosen_rank", "place of the chosen order in the list"),
                              ("TRY_BUDGET", "chosen_tries", "crossing choices tried for the chosen order"),
                              ("PLACE_BUDGET", "chosen_drawn", "layouts drawn for the chosen order"),
                              ("MAX_WIDENINGS", "chosen_widenings", "widenings looked at for the chosen order"),
                              ("MAX_GROWTH", "chosen_grown", "rounds of targeted widening for the chosen order")):
        top, cell, second = largest(timed, field)
        lines.append(f"  {name:17s}{limit[name]:>6}   {what}: at most {top} ({short(cell)}), then {second}"
                     f"   = {100 * top / limit[name]:.0f}% of the limit")
    cut = [short(r["cell"]) for r in timed if int(r["orders_cut"] or 0)]
    later = [short(r["cell"]) for r in timed if r["chosen_pass"] not in ("", 1, "1")]
    again = [f"{short(r['cell'])} ({r['chosen_tries']} tries, {r['chosen_drawn']} drawn)" for r in timed if r["chosen_li_retry"] == "yes"]
    lines += [f"  cells whose list of orders was cut at MAX_TOTAL_ORDERS: {len(cut)} ({', '.join(cut) or 'none'})",
              f"  cells drawn only in a later pass (met1 along a row, or a split of the network): {len(later)} "
              f"({', '.join(later) or 'none'})",
              f"  chosen orders drawn again for li alone, outside TRY_BUDGET and PLACE_BUDGET: {len(again)} ({', '.join(again) or 'none'})",
              "  EARLY_TRIES and the limits on orders that are given up cannot be held against the chosen orders: not measured.",
              ""]
    compared = [r for r in rows if r["same_as_delivered"]]
    differ = [r for r in compared if r["same_as_delivered"] == "no"]
    lines.append(f"layouts built again that are the delivered layout, shape for shape: {len(compared) - len(differ)} of "
                 f"{len(compared)}")
    if differ:
        other = [r for r in differ if str(r["delivered_sites"]) != str(r["width_sites"])]
        lines += ["  differ, sites delivered -> built again: "
                  + ", ".join(f"{short(r['cell'])} {r['delivered_sites']} -> {r['width_sites']}" for r in differ),
                  f"  of these with another width: {len(other)} ({', '.join(short(r['cell']) for r in other) or 'none'})"]
    missing = [short(r["cell"]) for r in rows if r["status"] == "not timed"]
    timed_ok, same_ok = bool(timed) and not missing, bool(compared) and not differ
    lines += [f"requests without a timed report: {len(missing)}" + (f" ({', '.join(missing)})" if missing else ""), "",
              f"every request timed: {'PASS' if timed_ok else 'FAIL'}",
              f"every layout built again is the delivered one: {'PASS' if same_ok else 'FAIL'}"]
    return lines, timed_ok and same_ok


def collect(folder: Path) -> list[dict]:
    rows = []
    for request, _, name in requests():
        cell = json.loads(request.read_text())["name"]
        here = folder / cell
        response = json.loads((here / "response.json").read_text()) if (here / "response.json").is_file() else {}
        report = json.loads((here / "report.json").read_text()) if (here / "report.json").is_file() else None
        delivered = ROOT / "cells" / cell / "cell.gds"
        same = same_layout(here / "cell.gds", delivered) if (here / "cell.gds").is_file() and delivered.is_file() else None
        was = ROOT / "cells" / cell / "response.json"
        rows.append(row(cell, name, report, response, same,
                        json.loads(was.read_text()).get("width_sites", "") if was.is_file() else ""))
    return rows


def build_all(only: list[str], redo: bool) -> None:
    from src.cell import build as b
    b.CELLS["handout"] = FOLDER
    for request, hd, _ in requests():
        cell = json.loads(request.read_text())["name"]
        report = ROOT / FOLDER / cell / "report.json"
        if only and not any(o in cell for o in only):
            continue
        if not redo and report.is_file() and "build" in json.loads(report.read_text()):
            print(f"{cell}: timed already", flush=True)
            continue
        report.unlink(missing_ok=True)      # a request that is refused now must not keep an older report
        response = b.build(request.resolve(), hd)
        print(f"{cell}: {response['status']}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--only", nargs="*", default=[])
    args = ap.parse_args()
    if args.build:
        build_all(args.only, args.redo)
    from src.cell.build import JOBS
    rows = collect(ROOT / FOLDER)
    lines, ok = summary(rows, limits(), os.cpu_count() or 1, JOBS)
    OUT.write_text("\n".join(lines) + "\n")
    with OUT.with_suffix(".csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
