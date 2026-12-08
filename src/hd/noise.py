"""How much the mapped area moves when nothing that should matter changes, so that a saving from new cells can
be told from the mapper's own variation (option 2 handout, section 7).

    python -m src.hd.noise [--orders 10] [--redo]    -> results/hd/mapper_noise.csv, results/hd/mapper_noise.txt

Three things are measured on the six required designs, with the scripts A and B of Table 1:
  run to run     the unchanged reduced library mapped twice: Yosys and ABC are deterministic, so any difference
                 here would be a fault of the flow;
  cell order     the same library with its cell groups in another order (`--orders` orders; order 0 is the
                 file as it is, the others are shuffles with the order's number as the seed). The content is
                 the same, so the area should not change; where it does, that is the mapper's variation;
  script         A against B, as Table 1 has it.
The same orders are applied to the library with the delivered final-set cells (build/libs/hd_reduced_real.lib),
and the saving is then given three ways: at the files' own order (the number of Table 5), over every pair
of orders, and with script B alone where the order turns out not to matter. Each cell of the final set is
put against the spread of the reduced library's total: a contribution smaller than the spread cannot be
told from the order of the file (clears()). The cells' contributions are those of results/hd/curve_real.csv
(each cell added in turn, at the files' own order).

Mappings and their logs are kept in build/noise/ and reused unless --redo is given.
"""

from __future__ import annotations

import argparse
import csv
import functools
import random
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from src.cell.model_check import cell_group
from src.hd.liberty import cell_areas
from src.hd.liberty_writer import EXTENDED_REAL
from src.map_library import table1
from src.map_library.table1 import DESIGNS, LIBS, check_log, map_design
from src.paths import ROOT

WORK = ROOT / "build/noise"
OUT = ROOT / "results/hd"
LIBRARIES = {"reduced": ROOT / LIBS["reduced"], "real": EXTENDED_REAL}
CURVE = OUT / "curve_real.csv"


@functools.lru_cache(maxsize=4)
def parts(text: str) -> tuple[str, tuple[str, ...], str]:
    """A Liberty text as what comes before its cell groups, the groups, and what comes after them."""
    groups = tuple(cell_group(text, name) for name in cell_areas(text))
    starts = [text.index(g) for g in groups]
    return text[:min(starts)], groups, text[max(s + len(g) for s, g in zip(starts, groups)):]


def reordered(text: str, seed: int) -> str:
    """The Liberty text with its cell groups shuffled by `seed`; everything outside the groups stays."""
    head, groups, tail = parts(text)
    groups = list(groups)
    random.Random(seed).shuffle(groups)
    return head + "\n".join(groups) + tail


def library(tag: str, order: int) -> Path:
    """The library file for one order: the file itself for order 0, a shuffled copy in build/noise/ otherwise."""
    if order == 0:
        return LIBRARIES[tag]
    path = WORK / f"{tag}_o{order}.lib"
    if not path.is_file():
        path.write_text(reordered(LIBRARIES[tag].read_text(), order))
    return path


def mapped(tag: str, order: int | str, design: str, script: str, redo: bool) -> dict:
    name = f"{tag}_o{order}"
    log = WORK / f"{design}_{name}_{script}.log"
    lib = library(tag, 0 if order == "again" else order)
    if redo or not log.is_file():
        map_design(design, DESIGNS[design], name, script, library=str(lib), map_out=WORK)
    area, cells = check_log(log.read_text(), log.name)
    return dict(library=tag, order=order, design=design, script=script, area_um2=area, cells=cells)


def spread(values: list[float]) -> float:
    """Largest minus smallest."""
    return max(values) - min(values)


def clears(contribution_um2: float, spread_um2: float) -> bool:
    """A saving counts only if it is larger than what the order of the library file alone moves the total by."""
    return contribution_um2 > spread_um2


def totals(rows: list[dict], tag: str, scripts: str = "AB") -> dict[int, float]:
    """Per order: the sum over the designs of the smallest area among `scripts` (Table 5's metric for "AB")."""
    best: dict[tuple, float] = {}
    for r in rows:
        if r["library"] == tag and r["order"] != "again" and r["script"] in scripts:
            key = (r["order"], r["design"])
            best[key] = min(best.get(key, float("inf")), r["area_um2"])
    return {order: round(sum(a for (o, _), a in best.items() if o == order), 4) for order in sorted({o for o, _ in best})}


def summary(rows: list[dict], curve: list[dict]) -> tuple[list[str], bool]:
    pct = lambda part, whole: part / whole * 100
    orders = sorted({r["order"] for r in rows if r["order"] != "again"})
    at = {(r["library"], r["order"], r["design"], r["script"]): r["area_um2"] for r in rows}
    again = [(d, s) for d in DESIGNS for s in "AB"]
    same = sum(at[("reduced", "again", d, s)] == at[("reduced", 0, d, s)] for d, s in again)
    lines = [f"Mapped area of the required designs when only the order of the cell groups in the Liberty file changes: "
             f"{len(orders)} orders (order 0 is the file as it is), scripts A and B of Table 1 (src/hd/noise.py)", "",
             f"run to run, the same file mapped twice: identical in {same} of {len(again)} mappings", "",
             "reduced library, area in um2 over the orders:",
             f"  {'design':10s} {'script':6s} {'smallest':>11s} {'largest':>11s} {'spread':>9s} {'spread %':>9s}"]
    moved = {s: 0 for s in "AB"}
    for d in DESIGNS:
        for s in "AB":
            v = [at[("reduced", o, d, s)] for o in orders]
            moved[s] += spread(v) > 0
            lines.append(f"  {d:10s} {s:6s} {min(v):11.4f} {max(v):11.4f} {spread(v):9.4f} {pct(spread(v), min(v)):8.2f}%")
    lines.append(f"  designs whose area depends on the order: script A {moved['A']} of {len(DESIGNS)}, script B "
                 f"{moved['B']} of {len(DESIGNS)}")
    red, real = totals(rows, "reduced"), totals(rows, "real")
    noise = spread(list(red.values()))
    lines += ["", "total over the designs, the smaller of A and B for each (Table 5's metric), over the orders:"]
    for tag, t in (("reduced", red), ("real", real)):
        v = list(t.values())
        lines.append(f"  {tag:8s} {min(v):.4f} to {max(v):.4f} um2, median {statistics.median(v):.4f}, spread {spread(v):.4f} um2 "
                     f"({pct(spread(v), min(v)):.2f}%)")
    pairs = [red[j] - real[k] for j in orders for k in orders]
    own = red[0] - real[0]
    lines += ["", "saving of the final set (reduced - real):",
              f"  at the files' own order: {own:.4f} um2 ({pct(own, red[0]):.2f}%)",
              f"  over all {len(pairs)} pairs of orders: {min(pairs):.4f} to {max(pairs):.4f} um2, median "
              f"{statistics.median(pairs):.4f} um2 ({pct(statistics.median(pairs), statistics.median(list(red.values()))):.2f}%); "
              f"positive in {sum(p > 0 for p in pairs)} of {len(pairs)}",
              f"  same order in both libraries: {min(red[o] - real[o] for o in orders):.4f} to "
              f"{max(red[o] - real[o] for o in orders):.4f} um2"]
    red_b, real_b = totals(rows, "reduced", "B"), totals(rows, "real", "B")
    b_fixed = spread(list(red_b.values())) == 0 and spread(list(real_b.values())) == 0
    lines.append(f"  script B alone, which {'does not depend' if b_fixed else 'also depends'} on the order: "
                 f"{red_b[0]:.4f} -> {real_b[0]:.4f} um2, {red_b[0] - real_b[0]:.4f} um2 ({pct(red_b[0] - real_b[0], red_b[0]):.2f}%)")
    separated = max(real.values()) < min(red.values())
    lines += ["", f"the largest total with the final set is {'below' if separated else 'not below'} the smallest total "
              f"without it: the saving {'is' if separated else 'is not'} larger than the variation from the order", "",
              f"each cell of the final set, added in turn (results/hd/curve_real.csv), against the reduced library's spread of "
              f"{noise:.4f} um2:"]
    before, flagged = 0.0, []
    for step in curve:
        if step["cell"] == "(baseline)":
            continue
        gain = -(float(step["change_um2"]) - before)
        before = float(step["change_um2"])
        ok = clears(gain, noise)
        flagged += [] if ok else [step["cell"]]
        lines.append(f"  {step['cell']:20s} {gain:10.4f} um2  {'larger than the spread' if ok else 'within the spread: flagged'}")
    lines += ["", f"cells flagged: {len(flagged)} of {len(curve) - 1}" + (f" ({', '.join(flagged)})" if flagged else ""),
              "A flagged cell is not shown to be useless: its contribution is smaller than what reordering the library "
              "moves the total by, so these runs cannot tell.", "",
              f"run-to-run check: {'PASS' if same == len(again) else 'FAIL'}"]
    return lines, same == len(again)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--orders", type=int, default=10, help="orders of the library file, the file's own included")
    ap.add_argument("--redo", action="store_true", help="map again what build/noise/ already holds")
    args = ap.parse_args(argv)
    missing = [str(p) for p in LIBRARIES.values() if not p.is_file()]
    if missing:
        raise SystemExit(f"missing {missing}: run src.hd.liberty_writer --real")
    WORK.mkdir(parents=True, exist_ok=True)
    table1.NETLIST_OUT = WORK                # the netlists of these runs stay out of build/netlists/
    jobs = [(tag, order, d, s) for tag in LIBRARIES for order in range(args.orders) for d in DESIGNS for s in "AB"]
    jobs += [("reduced", "again", d, s) for d in DESIGNS for s in "AB"]
    for tag in LIBRARIES:                    # write the shuffled files once, before the threads read them
        for order in range(args.orders):
            library(tag, order)
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda j: mapped(*j, args.redo), jobs))
    with (OUT / "mapper_noise.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with CURVE.open() as f:
        curve = list(csv.DictReader(f))
    lines, ok = summary(rows, curve)
    (OUT / "mapper_noise.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
