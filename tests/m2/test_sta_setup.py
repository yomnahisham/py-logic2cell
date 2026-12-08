"""The surroundings of the design timing runs (src/hd/sta.py): a driving cell on every data input, a load on
every output and a transition on the clock, checked in the constraints OpenSTA writes back; our cells on a
worst path; the delay table of src/hd/ppa.py; and the path breakdown of src/cell/design_paths.py. Each
check has the broken case it must fail on."""

import csv
from pathlib import Path

from src.cell import design_paths as dp
from src.hd import ppa
from src.hd.sta import DRIVER, LOAD_FF, REGISTERS, TRANSITION_NS, constraint_problems, ports, script, worst

ROOT = Path(__file__).resolve().parents[2]

NETLIST = """module top(clk, rst, a, y, z);
  input clk;
  input rst;
  input [1:0] a;
  output y;
  output [1:0] z;
endmodule
"""
DRIVE = ("set_driving_cell -lib_cell sky130_fd_sc_hd__inv_1 -pin {Y} -input_transition_rise 0.1000 "
         "-input_transition_fall 0.1000 [get_ports {%s}]\n")
SDC = ("create_clock -name clk -period 100.0000 [get_ports {clk}]\n"
       + "".join(DRIVE % port for port in ("rst", "a[1]", "a[0]"))
       + "".join("set_load -pin_load 0.0334 [get_ports {%s}]\n" % port for port in ("y", "z[1]", "z[0]"))
       + "set_input_transition 0.1000 [get_ports {clk}]\n")


def problems(sdc):
    return constraint_problems(sdc, *ports(NETLIST), ["clk"])


def test_ports_are_read_bit_by_bit():
    assert ports(NETLIST) == ({"clk", "rst", "a[0]", "a[1]"}, {"y", "z[0]", "z[1]"})


def test_the_script_sets_the_surroundings_the_file_names():
    assert (DRIVER, LOAD_FF, TRANSITION_NS) == ("sky130_fd_sc_hd__inv_1", 33.44, 0.1)
    text = script(Path("n.v"), Path("l.lib"), "top", ["clk"], Path("out.sdc"))
    assert f"set_driving_cell -lib_cell {DRIVER} -pin Y -input_transition_rise 0.1 -input_transition_fall 0.1" in text
    assert "set_load 0.03344 [all_outputs]" in text and "set_input_transition 0.1 [get_ports {clk}]" in text
    assert "write_sdc -no_timestamp out.sdc" in text
    assert "report_checks -from [all_registers -clock_pins] -to [all_registers -data_pins]" in text.split(REGISTERS)[1]
    assert text.index("write_sdc") < text.index("report_checks")


def test_constraints_that_cover_every_port_have_no_problem():
    assert problems(SDC) == []


def test_broken_run_with_ideal_inputs_and_no_loads():
    """What the runs were before: the script without surroundings sets none of the three."""
    old = script(Path("n.v"), Path("l.lib"), "top", ["clk"], surroundings=False)
    assert "set_driving_cell" not in old and "set_load" not in old and "set_input_transition" not in old
    found = problems("create_clock -name clk -period 100.0000 [get_ports {clk}]\n")
    assert len(found) == 3 and "3 of 3 ports" in found[0] and "3 of 3 ports" in found[1] and "1 of 1 ports (clk)" in found[2]


def test_broken_constraints_missing_one_port_or_with_another_value():
    assert "1 of 3 ports (a[0])" in problems(SDC.replace(DRIVE % "a[0]", ""))[0]
    assert "1 of 3 ports (z[1])" in problems(SDC.replace("set_load -pin_load 0.0334 [get_ports {z[1]}]\n", ""))[0]
    assert "driving cell" in problems(SDC.replace("inv_1 ", "buf_8 "))[0]                    # another driver
    assert "driving cell" in problems(SDC.replace("-input_transition_rise 0.1000", "-input_transition_rise 0.0000"))[0]
    assert "load" in problems(SDC.replace("0.0334", "0.0000"))[0]                            # no load after all
    assert "transition" in problems(SDC.replace("set_input_transition 0.1000", "set_input_transition 0.0000"))[0]


REPORT = """Startpoint: y (input port clocked by clk)
Endpoint: _446_ (rising edge-triggered flip-flop clocked by clk)
Path Group: clk
Path Type: max

    Delay      Time   Description
-------------------------------------------------------------
   0.0000    0.0000   clock clk (rise edge)
   0.0000    0.0000   clock network delay (ideal)
   0.0000    0.0000 ^ input external delay
   0.0100    0.0100 ^ y (in)
   0.1500    0.1600 ^ _210_/X (sky130_fd_sc_hd__buf_2)
   0.2000    0.3600 v _409_/Y (dd2_gc1__f077f_1)
   0.0600    0.4200 ^ _410_/Y (sky130_fd_sc_hd__inv_2)
   0.0000    0.4200 ^ _446_/D (sky130_fd_sc_hd__dfrtp_1)
             0.4200   data arrival time

   1.2500    1.2500   clock clk (rise edge)
             1.2500 ^ _446_/CLK (sky130_fd_sc_hd__dfrtp_1)
  -0.0644    1.1856   library setup time
             1.1856   data required time
-------------------------------------------------------------
             0.7656   slack (MET)
"""
REGISTER = REPORT.replace("Startpoint: y (input port", "Startpoint: _5_ (register").replace(
    "   0.0000    0.0000 ^ input external delay\n   0.0100    0.0100 ^ y (in)\n",
    "   0.0000    0.0000 ^ _5_/CLK (sky130_fd_sc_hd__dfrtp_1)\n   0.0100    0.0100 ^ _5_/Q (sky130_fd_sc_hd__dfrtp_1)\n")


def test_our_cells_on_the_worst_path_are_counted():
    found = worst(REPORT)
    assert (found["worst_delay_ns"], found["path_cells"], found["ours_on_path"]) == (0.42, 3, 1)
    assert found["ours_delay_ns"] == 0.2 and found["ours_cells"] == "dd2_gc1__f077f_1"
    none = worst(REPORT.replace("dd2_gc1__f077f_1", "sky130_fd_sc_hd__maj3_1"))
    assert none["ours_on_path"] == 0 and none["ours_delay_ns"] == 0 and none["ours_cells"] == ""


def test_a_path_is_split_into_launch_buffers_ours_and_hd():
    (path,) = dp.paths(REPORT)
    assert (path["start"], path["end"], path["arrival"]) == ("y", "_446_", 0.42)
    split = dp.breakdown(path)
    assert {k: round(v, 4) for k, v in split["parts"].items()} == dict(launch=0.01, buffers=0.15, ours=0.2, hd=0.06)
    assert split["cells"] == dict(buffers=["buf_2"], ours=["dd2_gc1__f077f_1"], hd=["inv_2"])
    assert dp.adds_up(path)
    (register,) = dp.paths(REGISTER)                # the clock-to-Q delay is the launch, not a cell of the path
    assert {k: round(v, 4) for k, v in dp.breakdown(register)["parts"].items()} == dict(launch=0.01, buffers=0.15, ours=0.2, hd=0.06)


def test_broken_path_whose_parts_do_not_add_up():
    (path,) = dp.paths(REPORT.replace("0.4200   data arrival time", "0.5200   data arrival time"))
    assert not dp.adds_up(path)
    assert dp.paths(REPORT.replace("Path Group: clk", "Path Group: asynchronous")) == []     # not the clock's group


def row(delay, cells=10, ours=0, ours_delay=0.0):
    return dict(worst_delay_ns=delay, path_cells=cells, ours_on_path=ours, ours_delay_ns=ours_delay, starts_at="register",
                register_to_register_ns=delay)


def table(reduced_a, reduced_b, real_a, ours=0):
    timed = {}
    for design in ppa.DESIGNS:
        timed[(design, "reduced", "A")], timed[(design, "reduced", "B")] = row(reduced_a), row(reduced_b)
        timed[(design, "real", "A")] = row(real_a, ours=ours, ours_delay=0.1 * ours)
    picked = {(design, lib): "A" for design in ppa.DESIGNS for lib in ("reduced", "real")}
    return ppa.delay_table(timed, picked)


def test_a_change_smaller_than_the_scripts_change_is_within_it():
    lines = table(10.0, 13.0, 9.0)                  # library -10%, scripts 30%
    assert all("within the scripts' change" in line and "none of 10 cells" in line for line in lines[-2 - 1 - len(ppa.DESIGNS):-3])
    assert lines[-2].endswith(f"{len(ppa.DESIGNS)} of {len(ppa.DESIGNS)}") and lines[-1].endswith(f"0 of {len(ppa.DESIGNS)}")


def test_broken_change_larger_than_the_scripts_change_is_not_within_it():
    lines = table(10.0, 10.1, 12.0, ours=2)         # library +20%, scripts 1%
    assert all("beyond the scripts' change" in line and "2 of 10 cells, 0.2000 ns" in line
               for line in lines[-2 - 1 - len(ppa.DESIGNS):-3])
    assert lines[-2].endswith(f"0 of {len(ppa.DESIGNS)}") and lines[-1].endswith(f"{len(ppa.DESIGNS)} of {len(ppa.DESIGNS)}")


def test_committed_timings_were_made_with_the_surroundings():
    with (ROOT / "results/hd/sta.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 36
    assert all((r["driving_cell"], r["load_ff"], r["transition_ns"]) == (DRIVER, str(LOAD_FF), str(TRANSITION_NS)) for r in rows)
    assert f"driving cell {DRIVER}, output load {LOAD_FF} fF and transition {TRANSITION_NS} ns" in (ROOT / "results/hd/ppa.txt").read_text()
    assert (ROOT / "results/design_ours_paths.txt").read_text().rstrip().endswith("PASS")
