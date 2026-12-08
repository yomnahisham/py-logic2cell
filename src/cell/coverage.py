"""Which functions the generator can draw (option 1 handout, section 3.1: "any single-output Boolean function
of up to 4 inputs"): one function per NPN class of 4-input functions that depend on all four inputs, placed
only (no views, no checks), with its width or the reason it was refused.

    python -m src.cell.coverage [--limit N] [--budget S] [--most T] [--jobs J] [--resume]   -> results/coverage.csv
    python -m src.cell.coverage --networks                              -> results/networks.txt, results/networks.csv

--networks is the step before any layout: every non-constant function of four inputs (65,534 tables) is
given its stages (network.stages_for) and checked at switch level for all 16 input combinations. It says
how each was built (one stage; inverters around one stage; a Shannon split) and how large it is.

--most T places only the classes whose network has at most T transistors and records the others as "not
tried": what is asked of a cell generator is a cell, and HD's own largest cells of this kind are xor3 with
22 transistors and the full adder (three inputs, two outputs) with 28. --budget S stops the placement of a class after S seconds and records
"no layout within S s"; it is a guard so that a sweep ends, and it depends on the machine and on what else
runs on it, so a class it stops is one the sweep did not finish, not one that cannot be drawn. --jobs J
places J classes at once, each with its share of the processors. --resume keeps the rows of
results/coverage.csv that ended with a result (drawn, or refused by the generator) and places the others:
for a sweep that was stopped, or whose budget stopped some classes.

A class stands for every function that permuting or inverting its inputs, or inverting its output, gives;
inverters at the inputs and output are the same stages for all of them, so a class drawn says that its
whole class can be built (the widths differ by those inverters). Placement only: a function placed here is
then built and checked as any other request.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from src.cell import build as b
from src.cell import network as n
from src.hd.cut_classes import npn_class

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/coverage.csv"
NETWORKS = ROOT / "results/networks.txt"
WORK = ROOT / "build/coverage"


def classes() -> list[int]:
    """The smallest truth table of each NPN class of 4-input functions that depend on every input."""
    full = lambda t: all(any((t >> i & 1) != (t >> (i ^ 1 << k) & 1) for i in range(16)) for k in range(4))
    return sorted({npn_class(t, 4) for t in range(1 << 16) if full(t)})


def expression(table: int) -> str:
    """A sum of products over A..D (input A is bit 0) for a request; the build finds its own network."""
    terms = [" & ".join(("" if i >> k & 1 else "!") + "ABCD"[k] for k in range(4)) for i in range(16) if table >> i & 1]
    return " | ".join(f"({t})" for t in terms) or "A & !A"


def network_of(table: int) -> tuple[int, str, int, int, str]:
    """(table, how it was built, transistors, stages, error) for one function of A..D."""
    inputs = tuple("ABCD")
    try:
        stages = n.stages_for(inputs, "Y", table)
    except n.NetworkError as error:
        return table, "refused", 0, 0, str(error)
    try:
        n.split(inputs, "Y", table)
        how = "one stage" if len(stages) == 1 else "inverters around one stage"
    except n.NetworkError:
        how = "Shannon split"
    errors = n.cell_check(n.cells_of(inputs, "Y", stages, limit=1)[0], table)
    return table, how, n.transistors(stages), len(stages), "; ".join(errors[:2])


def networks():
    """Every non-constant 4-input table: its network, checked at switch level."""
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(network_of, range(1, 0xFFFF), chunksize=256))
    bad = [r for r in rows if r[4]]
    lines = [f"functions of four inputs A..D, constants left out: {len(rows)}",
             f"given a network whose every stage has at most {n.MAX_SERIES} transistors in series: {len(rows) - sum(r[1] == 'refused' for r in rows)}",
             f"wrong or refused at switch level (all 16 input combinations): {len(bad)}"]
    lines += [f"  0x{t:04X}: {error}" for t, _, _, _, error in bad[:20]]
    with NETWORKS.with_suffix(".csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["how", "functions", "transistors_min", "transistors_median", "transistors_max", "stages_max"])
        for how in ("one stage", "inverters around one stage", "Shannon split"):
            of = sorted(r[2] for r in rows if r[1] == how)
            if of:
                w.writerow([how, len(of), of[0], of[len(of) // 2], of[-1], max(r[3] for r in rows if r[1] == how)])
                lines.append(f"{how}: {len(of)} functions, {of[0]} to {of[-1]} transistors (median {of[len(of) // 2]}), "
                             f"at most {max(r[3] for r in rows if r[1] == how)} stages")
    lines.append(f"result: {'FAIL' if bad else 'PASS'}")
    NETWORKS.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if bad else 0


def place(table: int) -> dict:
    """One class, placed only: the row of results/coverage.csv without its time."""
    WORK.mkdir(parents=True, exist_ok=True)
    b.CELLS["handout"] = str((WORK / "cells").relative_to(ROOT))    # refusals go here, not in cells/
    name = f"dd2_gc1__cov_{table:04x}"
    req = WORK / f"{name}.json"
    req.write_text(json.dumps(dict(request_id=f"COV-{table:04X}", name=name, inputs=list("ABCD"), output="Y",
                                   expression=expression(table), truth_table=f"0x{table:04X}", sizing="hd")))
    r = b.build(req, place_only=True)
    return dict(status=r["status"], stages=r.get("stages", ""), transistors=r.get("transistors", ""),
                width_sites=r.get("width_sites", ""), met1=r.get("met1", ""), reason=r.get("reason") or "")


def place_within(table: int, budget: int | None, workers: int | None = None) -> dict:
    """place(), in a process of its own that is stopped, with the workers it started, after `budget` s.
    `workers`: the processes that one placement may use (CELL_JOBS), when several classes run at once."""
    if budget is None:
        return place(table)
    env = dict(os.environ, **({"CELL_JOBS": str(workers)} if workers else {}))
    child = subprocess.Popen([sys.executable, "-m", "src.cell.coverage", "--one", f"{table:04x}"], cwd=ROOT, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    try:
        out, _ = child.communicate(timeout=budget)
        return json.loads(out.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait()
        return dict(status="fail", reason=f"no layout within {budget} s")
    except (IndexError, ValueError):
        return dict(status="fail", reason="the placement stopped without a result")


def finished(row: dict) -> bool:
    """A row that ended with a result: the class was drawn, or the generator refused it with its own reason.
    A class the budget stopped, or one the sweep left out for its size, is not finished."""
    return row["status"] == "placed" or (row["status"] == "fail" and not row["reason"].startswith(
        ("no layout within", "the placement stopped")))


def earlier() -> dict[str, dict]:
    """The finished rows of the results/coverage.csv that is there, by class."""
    if not OUT.is_file():
        return {}
    with OUT.open() as f:
        return {r["class_table"]: r for r in csv.DictReader(f) if finished(r)}


def one(table: int, budget: int | None, most: int | None, workers: int | None, kept: dict | None = None) -> dict:
    """The row of results/coverage.csv for one class."""
    if kept and f"0x{table:04X}" in kept:
        return kept[f"0x{table:04X}"]
    stages = n.stages_for(tuple("ABCD"), "Y", table)
    size = n.transistors(stages)
    t = time.time()
    if most is not None and size > most:
        r = dict(status="not tried", reason=f"network of {size} transistors: the sweep places at most {most}")
    else:
        r = place_within(table, budget, workers)
    row = dict(class_table=f"0x{table:04X}", status=r["status"], stages=r.get("stages") or len(stages),
               transistors=r.get("transistors") or size, width_sites=r.get("width_sites", ""),
               met1=r.get("met1", ""), seconds=round(time.time() - t), reason=r.get("reason") or "")
    print(f"0x{table:04X} {row['status']:9s} {row['transistors']:>2} T {row['width_sites']} {row['seconds']} s {row['reason'][:80]}", flush=True)
    return row


def main(limit: int | None, budget: int | None = None, most: int | None = None, jobs: int = 1, resume: bool = False):
    tables = classes()[:limit]
    kept = earlier() if resume else {}
    if jobs > 1 and budget is None:
        raise SystemExit("coverage: --jobs needs --budget (each class then runs in a process of its own)")
    workers = max(1, (os.cpu_count() or 1) // jobs) if jobs > 1 else None
    rows = {}
    with ThreadPoolExecutor(jobs) as pool:      # a thread per class only waits for that class's process
        for row in pool.map(lambda t: one(t, budget, most, workers, kept), tables):
            rows[row["class_table"]] = row
            with OUT.open("w", newline="") as f:        # in class order, whatever order they ended in
                w = csv.DictWriter(f, fieldnames=list(row))
                w.writeheader()
                w.writerows(rows.values())
    placed = sum(r["status"] == "placed" for r in rows.values())
    print(f"{placed} of {len(rows)} classes drawn -> {OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--budget", type=int, help="seconds allowed per class")
    ap.add_argument("--most", type=int, help="place only networks of at most this many transistors")
    ap.add_argument("--jobs", type=int, default=1, help="classes placed at once (with --budget)")
    ap.add_argument("--resume", action="store_true", help="keep the finished rows of results/coverage.csv")
    ap.add_argument("--networks", action="store_true", help="every 4-input function at switch level, no layout")
    ap.add_argument("--one", help="place one class (hex table) and print its row as JSON; used by --budget")
    args = ap.parse_args()
    if args.one:
        print(json.dumps(place(int(args.one, 16))))
    elif args.networks:
        sys.exit(networks())
    else:
        main(args.limit, args.budget, args.most, args.jobs, args.resume)
