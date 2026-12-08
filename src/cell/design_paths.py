"""Where the time goes on the worst paths of Tutorial 4's SPM, mapped onto HD and onto HD plus our cells
(src.cell.design_ours), so that a change in worst delay can be put down to our cells or to what ABC built.

    python -m src.cell.design_paths      -> results/design_ours_paths.txt
    exit 1 if the parts of a path do not add up to its arrival time

It reads what design_ours left in build/spm/ (the two netlists, the merged library, Tutorial 4's settings)
and times each netlist again with the same constraints, asking OpenSTA for three paths: the worst of all,
the worst that starts at an input port, and the worst from register to register. Each path is split into
  launch    the arrival at the first cell: the clock-to-Q delay of a register, or the input port's own delay;
  buffers   buf_*, clkbuf_* and other one-input non-inverting cells, which ABC adds for fanout;
  ours      dd2_gc1__* cells;
  hd        every other cell.
The two mappings are different netlists: ABC chooses other cells and other buffering when our cells are in
the library, so only paths of the same kind are compared, and a difference in `buffers` is ABC's.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from src.cell.spm_design import WORK, tutorial_settings
from src.cell.tools import STA_IMAGE, run
from src.paths import LIBERTY_TT

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/design_ours_paths.txt"
RUNS = {"hd": LIBERTY_TT, "hd_plus_ours": ROOT / "build/sta/hd_plus_ours.lib"}
OURS = "dd2_gc1__"
BUFFER = re.compile(r"sky130_fd_sc_hd__(clkbuf|buf|clkdlybuf\w*|dlygate\w*|dlymetal\w*)_\d+$")
KINDS = {"worst": "report_checks -path_delay max -group_path_count 1 -digits 4",
         "from an input": "report_checks -from $inputs -path_delay max -digits 4",
         "register to register": "report_checks -from [all_registers -clock_pins] -to [all_registers -data_pins] "
                                 "-path_delay max -digits 4"}


def paths(report: str, group: str = "clk") -> list[dict]:
    """The paths of one clock group in a report_checks output: ends, arrival and the cells of the data path."""
    found = []
    for block in report.split("Startpoint:")[1:]:
        arrival = re.search(r"([-\d.]+)\s+data arrival time", block)
        if not arrival or not re.search(rf"Path Group:\s*{group}\b", block):
            continue
        data = block[:arrival.start()]
        steps = re.findall(r"^\s*([-\d.]+)\s+([-\d.]+)\s+[v^]\s+(\S+?)(?:/(\w+))?\s+\((\w+)\)", data, re.M)
        end = re.search(r"Endpoint:\s*(\S+)", block)[1]
        found.append(dict(start=block.split()[0], end=end, arrival=float(arrival[1]),      # not the endpoint's own pin
                          steps=[dict(delay=float(d), time=float(t), instance=i, pin=p, cell=c)
                                 for d, t, i, p, c in steps if i != end]))
    return found


def breakdown(path: dict) -> dict:
    """The path's time by kind of cell. The launch is the time at the first output on the path: a port's
    line `y (in)`, or a register's Q; the register's own clock pin line adds nothing."""
    parts = dict(launch=0.0, buffers=0.0, ours=0.0, hd=0.0)
    cells = dict(buffers=[], ours=[], hd=[])
    launched = False
    for step in path["steps"]:
        if not launched:                    # the port, or the register's clock pin and then its output
            parts["launch"] += step["delay"]
            launched = step["cell"] == "in" or step["pin"] not in ("CLK", "CLK_N", "GATE", "GATE_N")
            continue
        kind = "ours" if step["cell"].startswith(OURS) else "buffers" if BUFFER.match(step["cell"]) else "hd"
        parts[kind] += step["delay"]
        cells[kind].append(step["cell"].replace("sky130_fd_sc_hd__", ""))
    return dict(parts=parts, cells=cells)


def adds_up(path: dict, tolerance: float = 0.0005) -> bool:
    """The parts of a path give its arrival time (to OpenSTA's four digits per step)."""
    return abs(sum(breakdown(path)["parts"].values()) - path["arrival"]) <= tolerance * max(1, len(path["steps"]))


def time_paths(tag: str, lib: Path, settings: dict) -> dict[str, dict]:
    folder = WORK / tag
    netlist = folder / f"SPM.{tag}.gl.v"
    if not netlist.is_file() or not lib.is_file():
        raise SystemExit(f"{netlist.relative_to(ROOT)} or {lib} is missing: run python -m src.cell.design_ours first")
    lines = [f"read_liberty {lib.resolve()}", f"read_verilog {netlist}", "link_design SPM",
             f"create_clock -name clk -period {settings['period_ps'] / 1000} [get_ports clk]",
             "set inputs [delete_from_list [all_inputs] [get_ports clk]]",
             "set_input_delay 0 -clock clk $inputs", "set_output_delay 0 -clock clk [all_outputs]",
             f"set_driving_cell -lib_cell {settings['driving_cell']} $inputs",
             f"set_load {settings['load_ff'] / 1000} [all_outputs]"]
    for kind, command in KINDS.items():
        lines += [f'puts "== {kind}"', command]
    out = run("sta", ["-no_init", "-no_splash", "-exit"], ROOT, folder / "paths.log", stdin="\n".join(lines) + "\nexit\n",
              image=STA_IMAGE)
    found = {}
    for kind, text in zip(KINDS, re.split(r"^== .*$", out, flags=re.M)[1:]):
        group = paths(text)
        if not group:
            raise RuntimeError(f"{tag}: OpenSTA gave no path for '{kind}', see {folder / 'paths.log'}")
        found[kind] = max(group, key=lambda p: p["arrival"])
    return found


def main() -> int:
    settings = tutorial_settings(WORK / "src")
    runs = {tag: time_paths(tag, lib, settings) for tag, lib in RUNS.items()}
    lines = ["Worst paths of SPM on HD and on HD plus our cells (netlists and library of results/design_ours.txt), "
             f"OpenSTA in {STA_IMAGE}",
             f"clock {settings['period_ps']} ps, driving cell {settings['driving_cell']}, output load "
             f"{settings['load_ff']} fF (Tutorial 4's files)", "",
             f"{'path':22s} {'mapping':13s} {'arrival ns':>10s} {'launch':>8s} {'buffers':>8s} {'ours':>8s} {'hd':>8s}  cells after the launch"]
    ok = True
    for kind in KINDS:
        for tag in RUNS:
            p = runs[tag][kind]
            b = breakdown(p)
            ok &= adds_up(p)
            order = [s["cell"].replace("sky130_fd_sc_hd__", "") for s in p["steps"]][-sum(map(len, b["cells"].values())):]
            lines.append(f"{kind:22s} {tag:13s} {p['arrival']:10.4f} " + " ".join(f"{b['parts'][k]:8.4f}" for k in b["parts"])
                         + f"  {p['start']} -> {p['end']}: {' '.join(order)}")
    hd, mix = runs["hd"], runs["hd_plus_ours"]
    change = {kind: mix[kind]["arrival"] - hd[kind]["arrival"] for kind in KINDS}
    parts = {kind: {k: breakdown(mix[kind])["parts"][k] - breakdown(hd[kind])["parts"][k] for k in ("launch", "buffers")}
             for kind in KINDS}
    lines += ["", "change with our cells in the library (hd_plus_ours - hd), ps:"]
    for kind in KINDS:
        logic = change[kind] - parts[kind]["launch"] - parts[kind]["buffers"]
        lines.append(f"  {kind:22s} {change[kind] * 1000:+7.1f}: launch {parts[kind]['launch'] * 1000:+7.1f}, buffers "
                     f"{parts[kind]['buffers'] * 1000:+7.1f}, the other cells (ours and HD's) {logic * 1000:+7.1f}")
    worst = breakdown(mix["worst"])
    mine = [s for s in mix["worst"]["steps"] if s["cell"].startswith(OURS)]
    lines += ["", f"our cells on the worst path of hd_plus_ours: {len(mine)}"
              + "".join(f"\n  {s['cell']} ({s['instance']}): {s['delay']:.4f} ns" for s in mine),
              f"buffers on it: {len(worst['cells']['buffers'])} ({worst['parts']['buffers']:.4f} ns of "
              f"{mix['worst']['arrival']:.4f} ns)", "",
              f"the parts of every path add up to its arrival time: {'PASS' if ok else 'FAIL'}"]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
