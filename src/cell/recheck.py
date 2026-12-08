"""Run DRC, extraction, LVS and RC-LVS again on the delivered cells, from the files in cells/.

    python -m src.cell.recheck [--save] [--seed] [cell ...]
        -> build/recheck/<name>/      the extracted netlists and the Magic and Netgen logs
        -> results/recheck.csv        each result beside the one in cells/<name>/report.json
        --save: the extracted netlists into cells/<name>/, as src.cell.build does for a new cell
        --seed: build/cells/<name>/ filled from build/recheck/<name>/ where it does not exist, so the steps
                that read a built cell (deliver, characterize) run on a clean checkout without a rebuild

For when a check changes: every committed cell is checked with the current code without building it again.
built_with is the stamp in the cell's response (the commit at build time; before "-dirty" was added it
did not show uncommitted code), checked_with is the code that ran this check.
A cell that was compared with an installed HD cell is also checked against that cell's netlist.
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

from src.cell import verify
from src.cell.build import tool_version
from src.cell.compare import hd_reference
from src.paths import PREFIX

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "build/recheck"
OUT = ROOT / "results/recheck.csv"
KEYS = ("drc", "lvs", "rc_lvs")


EXTRACTED = {"_lvs.spice": "cell_extracted.spice", "_pex.spice": "cell_extracted_rc.spice"}


def save_extracted(work: Path, name: str, out: Path) -> None:
    """The two netlists Magic extracted, beside the layout: devices only (what LVS compares), and with
    the wiring's resistors and capacitors (what RC-LVS and the simulations read)."""
    for suffix, target in EXTRACTED.items():
        shutil.copy(work / f"{name}{suffix}", out / target)


def recheck(name: str) -> dict:
    source = ROOT / "cells" / name
    report = json.loads((source / "report.json").read_text())
    order = report["order"]
    folder = WORK / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    shutil.copy(source / "cell.gds", folder / f"{name}.gds")
    shutil.copy(source / "cell.spice", folder / f"{name}.spice")
    (folder / f"{name}.json").write_text(json.dumps(order))     # the layout facts the checks read: width, pins
    now = verify.verify(folder, name)
    row = {"cell": name}
    for key in KEYS:
        row[key], row[f"{key}_committed"] = now[key], report["checks"][key]
    hd = report.get("compare", {}).get("hd")
    if hd:
        hd_dir = hd_reference(WORK / "hd", hd.removeprefix(PREFIX))
        row["lvs_vs_hd"] = "match" if verify.lvs(folder, f"{name}_lvs", name, str(hd_dir / f"{hd}.spice"), hd) else "fail"
        row["lvs_vs_hd_committed"] = report["compare"]["lvs_vs_hd"]
    row["built_with"] = json.loads((source / "response.json").read_text()).get("tool_version", "")
    row["checked_with"] = tool_version()
    row["same"] = all(row[k] == row[f"{k}_committed"] for k in (*KEYS, "lvs_vs_hd") if k in row)
    return row


def main(argv: list[str]) -> int:
    save, seed = "--save" in argv, "--seed" in argv
    names = [a for a in argv if not a.startswith("--")]
    names = names or sorted(p.parent.name for p in (ROOT / "cells").glob("*/cell.gds"))
    rows = []
    for name in names:
        rows.append(recheck(name))
        print(rows[-1], flush=True)
        if save and rows[-1]["lvs"] == rows[-1]["rc_lvs"] == "match":
            save_extracted(WORK / name, name, ROOT / "cells" / name)
        if seed and not (ROOT / "build/cells" / name).exists():
            shutil.copytree(WORK / name, ROOT / "build/cells" / name)
    columns = ["cell", *KEYS, "lvs_vs_hd", *(f"{k}_committed" for k in (*KEYS, "lvs_vs_hd")), "same",
               "built_with", "checked_with"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        writer = csv.DictWriter(f, columns, restval="")
        writer.writeheader()
        writer.writerows(rows)
    changed = [r["cell"] for r in rows if not r["same"]]
    print(f"{len(rows)} cells checked again, {len(changed)} with a different result: {changed}")
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
