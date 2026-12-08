"""Check a mapped netlist against its source design with ABC's cec, as two separate networks.

    ok, reason = compare(stem)          # after the Yosys session wrote <stem>_gold.blif and <stem>_gate.blif
        -> <stem>_gold.comb.blif, <stem>_gate.comb.blif   the two networks cec reads
        -> <stem>.cec.log                                  what ABC printed, and the verdict

cec is a combinational check, so the registers are cut first: each register output becomes a primary
input, and its data, clock and reset nets become primary outputs. Both are named after the register
cell, which keeps its name through dfflibmap, so ABC compares the two networks register by register.
(The net a register drives cannot be used for this: a net with two names keeps a different one on
each side.)

The check fails when ABC does not print its equivalence line, when the two sides do not have the same
registers of the same kind, or when a cell is left that is neither logic nor a register. Nothing in
here changes the design that is mapped, so areas are the same with and without the check.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.common.yosys import ROOT, run

PASS = re.compile(r"^Networks are equivalent\b", re.M)
REGISTER = re.compile(r"(?:REG)?\$?_(DFF|DFFSR|ALDFF|DLATCH)\w*_")
# a register inside a flattened library cell is named $flatten<library cell instance>.<name read_liberty gave it>
FLATTENED = re.compile(r"^\$flatten(.+)\.\$auto\$liberty\.cc:\d+:create_\w+\$\d+$")


def to_blif(library: str, top: str, path: str) -> list[str]:
    """Yosys commands that turn the current design into gates and plain registers and write it as BLIF.

    Mapped cells are replaced by the functions the Liberty file gives them. Plain registers are given a
    cell type write_blif does not know, so that it writes them as cells with their names (.cname) and
    not as anonymous .latch lines."""
    return [f"read_liberty -ignore_miss_func {library}", f"hierarchy -top {top}", "flatten",
            "dffunmap", "opt_clean",
            "chtype -map $_DFF_P_ REG_DFF_P_", "chtype -map $_DFF_N_ REG_DFF_N_",
            f"write_blif -cname {path}"]


def normal_kind(kind: str) -> tuple[str, set[str]]:
    """The kind with every control pin active high, and the pins that have to be inverted for that.

    A register with an active-high reset may be mapped to a cell with an active-low one and an inverter
    in front; the two are the same register. $_DFF_PN0_ is clock P, reset N, reset value 0;
    $_DFFSR_PNP_ is clock P, set N, reset P."""
    m = re.fullmatch(r"\$_(DFF|DFFSR)_([NP])(?:([NP])([01NP]))?_", kind)
    if not m:
        return kind, set()
    base, clock, second, third = m.groups()
    pins = {"C": clock}
    if base == "DFFSR":
        pins.update(S=second, R=third)
        tail = "PP"
    else:
        if second:
            pins["R"] = second
        tail = f"P{third}" if second else ""
    return f"$_{base}_P{tail}_", {pin for pin, polarity in pins.items() if polarity == "N"}


def cut_registers(text: str) -> tuple[str, dict[str, str]]:
    """Return the BLIF with every register cut open, and {register cell: kind}.

    kind is the Yosys cell type with its control pins made active high (normal_kind), so a register
    mapped to one with a different reset value, or with a set where there was a reset, is a difference.
    """
    lines = text.replace("\\\n", " ").splitlines()
    registers: dict[str, str] = {}
    body, inputs, outputs, extra = [], [], [], []
    pending = None                              # the register whose .cname line comes next
    for line in lines:
        word = line.split()
        if not word:
            continue
        if word[0] == ".cname":
            if pending is not None:
                kind, pins = pending
                flat = FLATTENED.match(word[1])
                name = (flat[1] if flat else word[1]).lstrip("\\")
                if name in registers:
                    raise ValueError(f"two registers are called {name}")
                registers[name], inverted = normal_kind(kind.replace("REG_", "$_"))
                q = pins.pop("Q")
                extra += [(f"{name}$Q", q, "in")]
                extra += [(f"{name}${pin}", net, "not" if pin in inverted else "out") for pin, net in sorted(pins.items())]
                pending = None
            continue
        if pending is not None:
            raise ValueError("a register has no cell name")
        if word[0] == ".inputs":
            inputs += word[1:]
        elif word[0] == ".outputs":
            outputs += word[1:]
        elif word[0] == ".latch":
            raise ValueError("a register was written without its cell name")
        elif word[0] in (".subckt", ".gate"):
            pins = dict(p.split("=", 1) for p in word[2:])
            if not REGISTER.fullmatch(word[1]) or "Q" not in pins:
                raise ValueError(f"cell {word[1]} is neither logic nor a register")
            pending = (word[1], pins)
        else:
            body.append(line)
    if pending is not None:
        raise ValueError("a register has no cell name")
    head = [l for l in body if l.startswith(".model")]
    rest = [l for l in body if not l.startswith((".model", ".end"))]
    out = head + [".inputs " + " ".join(inputs + [port for port, _, way in extra if way == "in"]),
                  ".outputs " + " ".join(outputs + [port for port, _, way in extra if way != "in"])]
    out += rest
    for port, net, way in extra:
        out += [f".names {port} {net}" if way == "in" else f".names {net} {port}", "0 1" if way == "not" else "1 1"]
    return "\n".join(out + [".end"]) + "\n", registers


def compare(stem: Path | str) -> tuple[bool, str]:
    """Cut the registers of <stem>_gold.blif and <stem>_gate.blif and run cec on the two results."""
    stem = Path(stem)
    log = Path(f"{stem}.cec.log")
    sides = {}
    try:
        for side in ("gold", "gate"):
            text, registers = cut_registers(Path(f"{stem}_{side}.blif").read_text())
            Path(f"{stem}_{side}.comb.blif").write_text(text)
            sides[side] = registers
    except (ValueError, OSError) as error:
        log.write_text(f"FAIL: {error}\n")
        return False, str(error)
    gold, gate = sides["gold"], sides["gate"]
    if gold != gate:
        only = sorted(set(gold) ^ set(gate))
        changed = sorted(q for q in set(gold) & set(gate) if gold[q] != gate[q])
        reason = (f"registers differ: {len(only)} on one side only {only[:4]}, "
                  f"{len(changed)} of a different kind {[(q, gold[q], gate[q]) for q in changed[:4]]}")
        log.write_text(f"FAIL: {reason}\n")
        return False, reason
    files = [Path(f"{stem}_{side}.comb.blif").resolve() for side in ("gold", "gate")]   # same path in the container
    try:
        output = run(["yosys-abc", "-c", f"cec {files[0]} {files[1]}"])
    except RuntimeError as error:
        output = str(error)
    output = output.replace(f"{ROOT}/", "")       # the log is committed: paths inside the repo, not the machine's
    ok = bool(PASS.search(output)) and "NOT EQUIVALENT" not in output.upper()
    lines = [l for l in output.splitlines() if l.strip()]
    said = [l for l in lines if re.search(r"NOT EQUIVALENT|Verification failed|UNDECIDED|different|has failed|rror", l)]
    reason = "equivalent" if ok else ((said or lines)[0][:300] if lines else "ABC printed nothing")
    log.write_text(output + f"\n{'PASS' if ok else 'FAIL'}: {len(gold)} registers cut, {reason}\n")
    return ok, reason
