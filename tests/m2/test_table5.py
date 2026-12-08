"""Table 5 mapping and CEC checks, including the required broken netlist case."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

import src.map_library.equiv as equiv
import src.map_library.table5 as table5

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(
    shutil.which("docker") is None
    or not (ROOT / "given").exists()
    or subprocess.run(
        ["docker", "image", "inspect", "dd2-yosys"],
        capture_output=True,
    ).returncode,
    reason="needs make setup and the dd2-yosys image",
)


def test_table5_columns():
    assert table5.COLUMNS == [
        "design",
        "script",
        "baseline_um2",
        "new_cells_um2",
        "reduction_percent",
        "new_cell_instances",
        "equivalence",
    ]


TINY = """
module tiny(input clk, input rst_n, input a, input b, input c, output reg q, output y);
  assign y = ~(a & b) ^ c;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) q <= 1'b0; else q <= y | q;
endmodule
"""
WORK = ROOT / "build/tests/equiv"            # inside the repo: the tools run in a container that mounts it


def tiny(name: str, tamper: str = "") -> dict:
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "tiny.v").write_text(TINY)
    return table5.check(str(WORK / "tiny.v"), "tiny", "given/hd_reduced.lib", "A", WORK / name, tamper=tamper)


def test_untouched_netlist_is_equivalent():
    result = tiny("good")
    assert result["equivalent"] is True, result["reason"]
    log = (WORK / "good.cec.log").read_text()
    assert "Networks are equivalent" in log and "1 registers cut" in log


DUAL = {"nand2_1": "nor2_1", "nor2_1": "nand2_1", "xor2_1": "xnor2_1", "xnor2_1": "xor2_1",
        "and2_1": "or2_1", "or2_1": "and2_1"}


@pytest.mark.parametrize("name", ["swapped", "deleted"])
def test_broken_netlist_cec_rejects(name):
    """The required broken case. Yosys and ABC really run on a mapped netlist that is not the design:
    one kind of cell replaced by another with the same pins, or removed."""
    good = tiny("probe")
    assert good["equivalent"] is True, good["reason"]
    cells = set(re.findall(r"sky130_fd_sc_hd__(\w+) ", (WORK / "probe.v").read_text()))
    cell = next(c for c in sorted(cells) if c in DUAL)
    tamper = {"swapped": f"chtype -map sky130_fd_sc_hd__{cell} sky130_fd_sc_hd__{DUAL[cell]}",
              "deleted": f"delete t:sky130_fd_sc_hd__{cell}"}[name]
    bad = tiny(name, tamper)
    assert bad["equivalent"] is False
    assert bad["reason"] != "equivalent"
    assert "FAIL" in (WORK / f"{name}.cec.log").read_text()


def test_registers_must_match():
    """A register that is on one side only, or of another kind, fails before ABC is asked."""
    blif = lambda kind, cell: (".model m\n.inputs clk d\n.outputs q\n"
                               f".subckt {kind} C=clk D=d Q=q\n.cname {cell}\n.end\n")
    WORK.mkdir(parents=True, exist_ok=True)
    for name, gate in (("other_register", blif("REG_DFF_P_", "r2")), ("other_kind", blif("$_DFF_PP1_", "r1"))):
        (WORK / f"{name}_gold.blif").write_text(blif("REG_DFF_P_", "r1"))
        (WORK / f"{name}_gate.blif").write_text(gate)
        ok, reason = equiv.compare(WORK / name)
        assert not ok and reason.startswith("registers differ"), reason


def test_cut_registers():
    text, registers = equiv.cut_registers(
        ".model m\n.inputs clk rst d\n.outputs q\n.subckt $_DFF_PN0_ C=clk D=d Q=q R=rst\n"
        ".cname $flatten\\u1.$auto$liberty.cc:266:create_ff$7\n.end\n")
    assert registers == {"u1": "$_DFF_PP0_"}                 # named after the library cell, reset made active high
    assert ".inputs clk rst d u1$Q" in text and ".outputs q u1$C u1$D u1$R" in text
    assert ".names rst u1$R\n0 1" in text                    # the active-low reset is compared inverted
    assert ".subckt" not in text and ".latch" not in text
    with pytest.raises(ValueError, match="neither logic nor a register"):
        equiv.cut_registers(".model m\n.inputs a\n.outputs y\n.subckt sky130_fd_sc_hd__inv_1 A=a Y=y\n.end\n")
    with pytest.raises(ValueError, match="without its cell name"):
        equiv.cut_registers(".model m\n.inputs c d\n.outputs q\n.latch d q re c 2\n.end\n")


def test_the_check_reads_two_networks():
    """ABC's cec with no file compares a network with itself. The session must not call it that way."""
    script = table5.session("d.v", "top", "lib.lib", "A", Path("stem"))
    assert "+cec" not in script
    assert "stem_gold.blif" in script and "stem_gate.blif" in script
