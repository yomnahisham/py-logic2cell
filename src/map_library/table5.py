"""Map designs with the reduced and extended libraries and write Table 5.

    python -m src.map_library.table5 [--real]
        -> results/table5.csv
        -> build/equiv/<design>_<library>_<script>.{log,v}

With --real, the library is build/libs/hd_reduced_real.lib (src.hd.liberty_writer --final-set
--real: Option 1's real cells in place of the estimated ones) and the table is results/table5_real.csv.

        -> build/equiv/<design>_<library>_<script>.cec.log   what ABC's cec printed, and the verdict
        -> results/table5_cec.txt                             the verdict line of each of those logs
        -> results/mapped/<design>_<library>_<script>.{v,log,cec.log}   the netlists and logs, committed

The equivalence result is ABC's ``cec`` on two networks: the design before mapping and the mapped
netlist with its cells replaced by their Liberty functions (src.map_library.equiv).
"""

from __future__ import annotations

import argparse
import csv
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from src.common.yosys import ROOT, run
from src.hd.liberty_writer import EXTENDED_REAL
from src.map_library.equiv import compare, to_blif
from src.map_library.map_extended import EXTENDED, count_new_cell_instances
from src.map_library.table1 import DESIGNS, LIBS, SCRIPTS, check_log

OUT = ROOT / "results/table5.csv"
OUT_REAL = ROOT / "results/table5_real.csv"
WORK = ROOT / "build/equiv"
MAPPED = ROOT / "results/mapped"
COLUMNS = [
    "design",
    "script",
    "baseline_um2",
    "new_cells_um2",
    "reduction_percent",
    "new_cell_instances",
    "equivalence",
]


def session(
    design: str,
    top: str,
    library: str,
    script: str,
    stem: Path,
    tamper: str = "",
    sv: bool = False,
) -> str:
    """Return one Yosys script that maps, records statistics, and writes the original and the mapped
    design as BLIF for the equivalence check. sv reads the design as SystemVerilog (read_verilog -sv)."""
    return "; ".join([
        f"read_verilog {'-sv ' if sv else ''}{design}",
        f"synth -flatten -top {top}",
        "design -save gold0",
        f"dfflibmap -liberty {library}",
        f'abc -liberty {library} -script "{SCRIPTS[script]}"',
        "opt_clean -purge",
        *([tamper] if tamper else []),
        f"tee -o {stem}.log stat -liberty {library}",
        f"write_verilog -noattr {stem}.v",
        *to_blif(library, top, f"{stem}_gate.blif"),
        "design -load gold0",
        *to_blif(library, top, f"{stem}_gold.blif"),
    ])


def check(
    design: str,
    top: str,
    library: str,
    script: str,
    stem: Path,
    tamper: str = "",
    sv: bool = False,
) -> dict:
    """Map one design and return its area, generated-cell count, and CEC result."""
    # print(f"Mapping {design} with {library} using script {script}")
    stem.parent.mkdir(parents=True, exist_ok=True)
    run(["yosys", "-q", "-p", session(design, top, library, script, stem, tamper, sv)])
    log = Path(f"{stem}.log").read_text()
    area, cells = check_log(log, f"{stem.name}.log")
    equivalent, reason = compare(stem)
    return {
        "equivalent": equivalent,
        "reason": reason,
        "area_um2": area,
        "cells": cells,
        "new_cell_instances": count_new_cell_instances(log),
    }


def libraries(real: bool = False) -> dict[str, str]:
    """Return the baseline and generated libraries used for Table 5 (the real-cell one if real)."""
    return {"reduced": LIBS["reduced"], "real" if real else "extended": str(EXTENDED_REAL if real else EXTENDED)}


def _job(job: tuple[str, str, str, str, str]) -> tuple[dict, dict]:
    design, top, script, name, library = job
    stem = WORK / f"{design}_{name}_{script}"
    return (
        check(f"given/designs/{design}.v", top, library, script, stem),
        {"design": design, "script": script, "library": name},
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--real", action="store_true", help="map with the real cells from Option 1")
    args = parser.parse_args(argv)
    libs = libraries(args.real)
    new = "real" if args.real else "extended"
    out = OUT_REAL if args.real else OUT
    library_file = EXTENDED_REAL if args.real else EXTENDED
    if not library_file.is_file():
        hint = "src.hd.liberty_writer --final-set --real" if args.real else "src.hd.liberty_writer"
        raise FileNotFoundError(f"{library_file}: run `python -m {hint}` first")

    jobs = [
        (design, top, script, name, library)
        for design, top in DESIGNS.items()
        for script in "AB"
        for name, library in libs.items()
    ]
    with ThreadPoolExecutor(4) as pool:
        checked = list(pool.map(_job, jobs))

    by_key = {
        (meta["design"], meta["script"], meta["library"]): result
        for result, meta in checked
    }
    rows = []
    failures = []
    for design, top in DESIGNS.items():
        for script in "AB":
            baseline = by_key[(design, script, "reduced")]
            extended = by_key[(design, script, new)]
            reduction = 100.0 * (baseline["area_um2"] - extended["area_um2"]) / baseline["area_um2"]
            equivalent = baseline["equivalent"] and extended["equivalent"]
            rows.append([
                design,
                script,
                f"{baseline['area_um2']:.4f}",
                f"{extended['area_um2']:.4f}",
                f"{reduction:.2f}",
                extended["new_cell_instances"],
                "pass" if equivalent else "FAIL",
            ])
            if not equivalent:
                failures.append((design, script))

    out.parent.mkdir(parents=True, exist_ok=True)
    # the last line of every cec log: the verdict, the number of registers cut, and what ABC said
    evidence = [f"{design} {script} {name}: {Path(f'{WORK}/{design}_{name}_{script}.cec.log').read_text().splitlines()[-1]}"
                for design in DESIGNS for script in "AB" for name in libs]
    out.with_name(out.stem + "_cec.txt").write_text("\n".join(evidence) + "\n")
    # the deliverable of the handout's section 9.2: every mapped netlist, and the log of every mapping and
    # equivalence check, kept in results/ because build/ is not committed
    MAPPED.mkdir(parents=True, exist_ok=True)
    for design in DESIGNS:
        for script in "AB":
            for name in libs:
                for suffix in (".v", ".log", ".cec.log"):
                    shutil.copy(f"{WORK}/{design}_{name}_{script}{suffix}", MAPPED / f"{design}_{name}_{script}{suffix}")
    with out.open("w", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    print(out.read_text())
    if failures:
        raise SystemExit(f"NOT EQUIVALENT: {failures}")


if __name__ == "__main__":
    main(sys.argv[1:])
