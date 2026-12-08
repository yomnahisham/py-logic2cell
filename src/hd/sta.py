"""Worst delay of each design from OpenSTA (option 2 handout, section 7), on the reduced library and
on the library with the new cells, so that a saving bought with a large delay penalty is visible.

Each mapped netlist (build/netlists/<design>_<library>_<script>.v, mapped first if missing) is timed
with the Liberty it was mapped onto, in the dd2-opensta container. The clocks are the input ports that
drive a flip-flop's or latch's clock pin; each gets a clock of PERIOD, and the other inputs and the
outputs are constrained to the first clock with zero delay, so every path is timed: input to
register, register to register, register to output and input to output. The worst delay is the largest
data arrival time OpenSTA reports.

The surroundings of a design are those of Tutorial 4 (its abc_constr.txt), the same as the multiplier's
timing (src.cell.spm_design): every data input is driven by DRIVER, every output carries LOAD_FF, and the
transition at the driving cell's input and on the clock ports is TRANSITION_NS. OpenSTA writes the
constraints it holds back as SDC (write_sdc), and constraint_problems() checks that file, not the script
that asked for them: a run whose inputs are ideal or whose outputs carry no load is refused.

With a driving cell, an input that many cells read (a reset, a load enable) becomes a slow path of its own:
the mapping scripts add no buffers, so one inv_1 drives them all. The row therefore says where the worst
path starts (an input port or a register), and gives the worst register-to-register path beside it, which
does not depend on the driver.

For each worst path the row also says how many cells are on it and how many of them are ours (dd2_gc1__*),
with the delay those add: a change in worst delay with none of our cells on either path is a change in
what ABC built, not in the cells. The `extended` library's new cells carry placeholder timing
(src.hd.liberty_writer), so its delays are indicative only; `real` carries the delivered cells' own.

    python -m src.hd.sta [--libraries reduced extended ...]   -> results/hd/sta.csv
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from src.hd.liberty import cell_areas
from src.hd.liberty_writer import EXTENDED, EXTENDED_REAL
from src.map_library.table1 import DESIGNS, LIBS, NETLIST_OUT, map_design
from src.paths import ROOT

IMAGE = os.getenv("STA_IMAGE", "dd2-opensta")
PERIOD = 100.0      # ns; long enough not to matter: the worst delay does not depend on it
DRIVER = "sky130_fd_sc_hd__inv_1"   # drives every data input (Tutorial 4's abc_constr.txt; in every library used here)
LOAD_FF = 33.44                     # on every output (Tutorial 4's abc_constr.txt)
TRANSITION_NS = 0.1                 # at the driving cell's input and on the clock ports: 100 ps, the transition of
                                    # the point at which the handout compares cells (Table 6)
OURS = "dd2_gc1__"
REGISTERS = "== register to register"      # printed between the two reports of a run
LIBRARIES = {"reduced": ROOT / LIBS["reduced"], "extended": EXTENDED, "real": EXTENDED_REAL}
CLOCK_PINS = ("CLK", "CLK_N", "GATE", "GATE_N")
WORK = ROOT / "build/sta_designs"
OUT = ROOT / "results/hd/sta.csv"


def sta(script: str, log: Path) -> str:
    """Run OpenSTA in its container on a Tcl script; returns its output and writes it to log."""
    mount = Path(os.path.commonpath([ROOT, (ROOT / "given").resolve()]))
    cmd = ["docker", "run", "--rm", "-i", "--user", f"{os.getuid()}:{os.getgid()}", "-v", f"{mount}:{mount}",
           "-w", str(ROOT), IMAGE, "sta", "-no_init", "-no_splash", "-exit"]
    p = subprocess.run(cmd, input=script, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log.write_text(p.stdout)
    if p.returncode:
        raise RuntimeError(f"OpenSTA exited with {p.returncode}, see {log}")
    return p.stdout


def clocks(netlist: str, sequential: set[str]) -> list[str]:
    """Input ports wired to the clock pin of a flip-flop or latch."""
    inputs = set(re.findall(r"^\s*input\s+(?:\[[^\]]*\]\s*)?(\S+?)\s*;", netlist, re.M))
    nets = set()
    for cell, body in re.findall(r"^\s*(\S+)\s+\S+\s*\((.*?)\);", netlist, re.M | re.S):
        if cell in sequential:
            nets |= {net.strip() for pin, net in re.findall(r"\.(\w+)\(([^)]*)\)", body) if pin in CLOCK_PINS}
    return sorted(nets & inputs)


def script(netlist: Path, lib: Path, top: str, clock_ports: list[str], sdc: Path | None = None,
           surroundings: bool = True) -> str:
    """The Tcl for one design. `surroundings=False` leaves the inputs ideal and the outputs unloaded, as the
    runs were before; it is there for the broken case of constraint_problems()."""
    lines = [f"read_liberty {lib}", f"read_verilog {netlist}", f"link_design {top}"]
    for port in clock_ports:
        lines.append(f"create_clock -name {port} -period {PERIOD} [get_ports {port}]")
    data = (f"[delete_from_list [all_inputs] [get_ports {{{' '.join(clock_ports)}}}]]" if clock_ports
            else "[all_inputs]")
    if clock_ports:
        lines += [f"set_input_delay 0 -clock {clock_ports[0]} {data}",
                  f"set_output_delay 0 -clock {clock_ports[0]} [all_outputs]"]
    if surroundings:
        lines += [f"set_driving_cell -lib_cell {DRIVER} -pin Y -input_transition_rise {TRANSITION_NS} "
                  f"-input_transition_fall {TRANSITION_NS} {data}",
                  f"set_load {LOAD_FF / 1000} [all_outputs]"]       # the Liberty's unit is pF
        if clock_ports:
            lines.append(f"set_input_transition {TRANSITION_NS} [get_ports {{{' '.join(clock_ports)}}}]")
    if sdc:
        lines.append(f"write_sdc -no_timestamp {sdc}")
    lines.append("report_checks -path_delay max -digits 4" + ("" if clock_ports else " -unconstrained"))
    if clock_ports:
        lines += [f'puts "{REGISTERS}"', "report_checks -from [all_registers -clock_pins] -to [all_registers -data_pins] "
                                          "-path_delay max -digits 4"]
    return "\n".join(lines) + "\n"


def ports(netlist: str) -> tuple[set[str], set[str]]:
    """The input and output ports of a mapped netlist, a bus as its bits (a[3] ... a[0])."""
    found = {"input": set(), "output": set()}
    for kind, hi, lo, names in re.findall(r"^\s*(input|output)\s+(?:\[(\d+):(\d+)\]\s*)?([^;]+);", netlist, re.M):
        for name in (n.strip() for n in names.split(",")):
            bits = range(min(int(hi), int(lo)), max(int(hi), int(lo)) + 1) if hi else None
            found[kind] |= {f"{name}[{i}]" for i in bits} if bits else {name}
    return found["input"], found["output"]


def constraint_problems(sdc: str, inputs: set[str], outputs: set[str], clock_ports: list[str]) -> list[str]:
    """What the constraints OpenSTA holds (its write_sdc file) lack: a driving cell on a data input, a load
    on an output, a transition on a clock port. Empty when every port has its own."""
    def named(command: str, *need: str) -> set[str]:
        got = set()
        for line in re.findall(rf"^{command}\b[^\n]*", sdc, re.M):
            if all(n in line for n in need):
                got |= set(re.findall(r"\[get_ports \{([^}]*)\}\]", line))
        return {name.replace("\\", "") for name in got}       # write_sdc escapes the brackets of a bus bit
    problems = []
    for what, have, want in (
            (f"driving cell {DRIVER} with a {TRANSITION_NS} ns transition at its input",
             named("set_driving_cell", f"-lib_cell {DRIVER} ", f"-input_transition_rise {TRANSITION_NS:.4f}",
                   f"-input_transition_fall {TRANSITION_NS:.4f}"), inputs - set(clock_ports)),
            (f"load of {LOAD_FF / 1000:.5f} pF", named("set_load", f"{LOAD_FF / 1000:.5f}"[:6]), outputs),
            (f"transition of {TRANSITION_NS} ns", named("set_input_transition", f"{TRANSITION_NS:.4f}"), set(clock_ports))):
        lacking = sorted(want - have)
        if lacking:
            problems.append(f"no {what} on {len(lacking)} of {len(want)} ports ({', '.join(lacking[:3])}"
                            f"{', ...' if len(lacking) > 3 else ''})")
    return problems


def worst(report: str) -> dict:
    """The path with the largest data arrival time in a report_checks output: its delay and ends, the cells
    on it, and how many of them are ours with the delay they add."""
    paths = []
    for block in re.split(r"(?=Startpoint:)", report)[1:]:
        arrival = re.search(r"([-\d.]+)\s+data arrival time", block)
        if arrival:
            data = block[:arrival.start()]              # the data path only, not the capture clock's
            end = re.search(r"Endpoint:\s*(\S+)", block)[1]
            # one line per cell output on the path: not the endpoint's own input pin, nor a register's clock pin
            cells = [(float(d), cell) for d, instance, pin, cell
                     in re.findall(r"^\s*([-\d.]+)\s+[-\d.]+\s+[v^]\s+(\S+)/(\w+)\s+\((\w+)\)", data, re.M)
                     if instance != end and pin not in CLOCK_PINS]
            paths.append((float(arrival[1]), re.search(r"Startpoint:\s*(\S+)", block)[1], end, cells))
    if not paths:
        raise RuntimeError("OpenSTA reported no path")
    delay, start, end, cells = max(paths)
    mine = [(d, c) for d, c in cells if c.startswith(OURS)]
    return dict(worst_delay_ns=delay, startpoint=start, endpoint=end, path_cells=len(cells),
                ours_on_path=len(mine), ours_delay_ns=round(sum(d for d, _ in mine), 4),
                ours_cells=" ".join(sorted({c for _, c in mine})))


def time_design(design: str, top: str, tag: str, script_name: str, sequential: set[str]) -> dict:
    lib = LIBRARIES[tag]
    netlist = NETLIST_OUT / f"{design}_{tag}_{script_name}.v"
    if not netlist.exists():
        map_design(design, top, tag, script_name, library=str(lib), map_out=WORK)
    text = netlist.read_text()
    clock_ports = clocks(text, sequential)
    sdc = WORK / f"{design}_{tag}_{script_name}.sdc"
    report = sta(script(netlist, lib, top, clock_ports, sdc), WORK / f"{design}_{tag}_{script_name}.sta.log")
    inputs, outputs = ports(text)
    problems = constraint_problems(sdc.read_text(), inputs, outputs, clock_ports)
    if problems:
        raise RuntimeError(f"{design} on {tag}, script {script_name}: {'; '.join(problems)} (see {sdc})")
    overall, _, registers = report.partition(REGISTERS)
    found = worst(overall)
    between = worst(registers)["worst_delay_ns"] if "data arrival time" in registers else ""
    return dict(design=design, library=tag, script=script_name, clocks=" ".join(clock_ports), driving_cell=DRIVER,
                load_ff=LOAD_FF, transition_ns=TRANSITION_NS, **found,
                starts_at="input" if found["startpoint"] in inputs else "register", register_to_register_ns=between)


def main(argv: list[str]):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--libraries", nargs="+", default=["reduced", "extended"], choices=list(LIBRARIES))
    args = parser.parse_args(argv)
    missing = [t for t in args.libraries if not LIBRARIES[t].exists()]
    if missing:
        raise SystemExit(f"no library for {missing}: run src.hd.liberty_writer (with --real for real)")
    sequential = {name for name, (_, seq) in cell_areas(LIBRARIES["reduced"].read_text()).items() if seq}
    WORK.mkdir(parents=True, exist_ok=True)
    NETLIST_OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(d, top, tag, s) for d, top in DESIGNS.items() for tag in args.libraries for s in "AB"]
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda j: time_design(*j, sequential), jobs))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(OUT.read_text())


if __name__ == "__main__":
    main(sys.argv[1:])
