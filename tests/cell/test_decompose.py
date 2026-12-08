"""Any function of up to four inputs as stages (network.decompose): split() where it can build the
function, a Shannon split otherwise. Every network must compute its function at switch level, and a
network joined wrongly must be caught. The rows of a network of many stages are put together stage by
stage (network.staged_orders): every such order must hold each transistor once, on the nets it joins."""

from collections import Counter
from dataclasses import replace

import pytest

from src.cell.network import (BREAK, NetworkError, Order, build_stage, cell_check, cells_of, decompose,
                              euler_orders, split, staged_cost, staged_orders, stages_for, transistors, wiring)
from src.common.request import truth_table
from src.hd.cost import estimate

ABCD = ("A", "B", "C", "D")
# refused before: no input inverters + one stage + output inverter computes them
REFUSED = ["A & B & C & D", "!(A & B & C & D)", "A | B | C | D", "A ^ B ^ C", "A ^ B ^ C ^ D", "(A ^ B) & C",
           "(A ^ B) | (C & D)"]


def inputs_of(expression):
    return tuple(x for x in ABCD if x in expression)


@pytest.mark.parametrize("expression", REFUSED)
def test_refused_functions_get_a_network(expression):
    inputs = inputs_of(expression)
    table = truth_table(expression, inputs)
    with pytest.raises(NetworkError):
        split(inputs, "Y", table)
    stages = stages_for(inputs, "Y", table)
    assert stages[-1][1] == "Y"
    for cell in cells_of(inputs, "Y", stages)[:8]:
        assert cell_check(cell, table) == []


def test_every_stage_keeps_the_series_limit():
    for expression in REFUSED:
        inputs = inputs_of(expression)
        for stage in decompose(inputs, "Y", truth_table(expression, inputs)):
            build_stage(*stage)     # raises NetworkError over 3 transistors in series


def test_what_split_builds_is_built_as_before():
    # a cell delivered before this fallback existed must get the same stages
    for expression in ["A & B", "A ^ B", "(A & !C) | (B & C)", "(A & B) | (C & (A | B))", "!((C & D) | (!A & !B & (C | D)))"]:
        inputs = inputs_of(expression)
        table = truth_table(expression, inputs)
        assert stages_for(inputs, "Y", table) == split(inputs, "Y", table)


def test_a_sample_of_all_functions_is_built_and_right():
    # all 65,534 are checked in full by `python -m src.cell.coverage --networks` (results/networks.txt);
    # here every 277th, about 240 functions
    for table in range(1, 0xFFFF, 277):
        stages = decompose(ABCD, "Y", table)
        assert cell_check(cells_of(ABCD, "Y", stages, limit=1)[0], table) == [], hex(table)


def test_never_larger_than_option_2_estimates():
    # src.hd.cost.estimate is Option 2's count for a function split() refuses: a Shannon split with
    # nothing shared. The network built here has the same choices and more, so it is never larger.
    for table in range(1, 0xFFFF, 631):
        assert transistors(decompose(ABCD, "Y", table)) <= estimate(table).transistors, hex(table)


def test_a_net_needed_twice_is_built_once():
    stages = decompose(("A", "B", "C"), "Y", truth_table("A ^ (B & C)", ("A", "B", "C")))
    outputs = [output for _, output, _ in stages]
    assert len(outputs) == len(set(outputs))
    assert transistors(stages) == 16        # nand2, its inverter, the inverter of A, and one and-or-invert


def test_broken_join_is_caught():
    # the last stage takes the two halves the wrong way round: the switch-level check must fail
    inputs = ("A", "B", "C")
    table = truth_table("A ^ B ^ C", inputs)
    stages = decompose(inputs, "Y", table)
    ins, out, expression = stages[-1]
    swapped = expression.replace("A_b", "#").replace("A", "A_b").replace("#", "A")
    assert swapped != expression
    cell = cells_of(inputs, "Y", stages[:-1] + [(ins, out, swapped)])[0]
    assert cell_check(cell, table)


def test_broken_constant_is_refused():
    with pytest.raises(NetworkError):
        decompose(ABCD, "Y", 0)
    with pytest.raises(NetworkError):
        decompose(ABCD, "Y", 0xFFFF)


def order_errors(cell, order) -> list[str]:
    """What is wrong with an order as two rows of transistors: a transistor left out or used twice, a
    transistor under the wrong gate, or one that does not join the two nets it sits between."""
    errors = []
    if not len(order.gates) + 1 == len(order.n_nodes) == len(order.p_nodes):
        return ["one net is needed on each side of every column"]
    for kind, nodes, fets in (("n", order.n_nodes, order.n_fets), ("p", order.p_nodes, order.p_fets)):
        if Counter(f for f in fets if f is not None) != Counter(f for f in cell.flat.fets if f.kind == kind):
            errors.append(f"{kind} row: not every transistor exactly once")
        for i, (gate, fet) in enumerate(zip(order.gates, fets)):
            if gate == BREAK:
                if fet is not None:
                    errors.append(f"{kind} row, column {i}: a transistor at a break")
            elif fet is not None and (fet.gate != gate or {fet.a, fet.b} != {nodes[i], nodes[i + 1]}):
                errors.append(f"{kind} row, column {i}: {fet} under {gate} between {nodes[i]} and {nodes[i + 1]}")
    return errors


MANY_STAGES = ["A ^ B ^ C", "(A ^ B) & C", "(A ^ B) | (C & D)", "A ^ B ^ C ^ D"]


@pytest.mark.parametrize("expression", MANY_STAGES)
def test_staged_orders_hold_every_transistor_on_its_nets(expression):
    inputs = inputs_of(expression)
    cell = cells_of(inputs, "Y", decompose(inputs, "Y", truth_table(expression, inputs)), limit=1)[0]
    assert len(cell.stages) > 3
    orders = staged_orders(cell, max_breaks=len(cell.stages))
    assert orders
    for order in orders:
        assert order_errors(cell, order) == []
    cost = [staged_cost(o) for o in orders]
    assert cost == sorted(cost)             # fewest wires side by side first, then breaks, length, contacts


def test_staged_orders_keep_the_break_limit():
    inputs = ("A", "B", "C")
    cell = cells_of(inputs, "Y", decompose(inputs, "Y", truth_table("A ^ B ^ C", inputs)), limit=1)[0]
    for limit in (len(cell.stages), 3, 2):
        assert all(o.gates.count(BREAK) <= limit for o in staged_orders(cell, max_breaks=limit))
    assert staged_orders(cell, max_breaks=len(cell.stages))


def test_wiring_counts_wires_side_by_side_and_their_length():
    # two inverters, then a NAND2 of their outputs. A_b runs from its diffusion at column 0 to its gate
    # after column 3 (position 3.5), B_b from column 2 to its gate after column 4 (4.5), and Y from the
    # p row at column 3 to column 5: between column 3 and the gate of A_b all three are side by side
    order = Order(("A", "B", BREAK, "A_b", "B_b"), ("A_b", "VGND", "B_b", "VGND", "n1", "Y"),
                  ("A_b", "VPWR", "B_b", "Y", "VPWR", "Y"))
    assert wiring(order) == (3, 3.5 + 2.5 + 2)
    # one inverter alone needs no wire along the row
    assert wiring(Order(("A",), ("VGND", "Y"), ("VPWR", "Y"))) == (0, 0)


def test_broken_order_with_a_longer_wire_ranks_behind():
    # the same stages with the inverter of A moved to the far end: its output crosses the whole row
    near = Order(("A", "A_b", "B"), ("A_b", "VGND", "n1", "Y"), ("A_b", "VPWR", "Y", "VPWR"))
    far = Order(("A_b", "B", BREAK, "A"), ("VGND", "n1", "Y", "VGND", "A_b"), ("VPWR", "Y", "VPWR", "VPWR", "A_b"))
    assert wiring(far)[1] > wiring(near)[1]
    assert staged_cost(far) > staged_cost(near)


def test_staged_orders_are_never_better_than_the_exact_search():
    # on a network small enough for euler_orders, which lists every order, the stage-by-stage selection
    # cannot find fewer breaks: it would mean an order the exact search missed
    inputs = ABCD
    cell = cells_of(inputs, "Y", decompose(inputs, "Y", truth_table("A & B & C & D", inputs)), limit=1)[0]
    exact, staged = euler_orders(cell.flat)[0], staged_orders(cell)[0]
    assert order_errors(cell, exact) == [] and order_errors(cell, staged) == []
    assert staged.gates.count(BREAK) >= exact.gates.count(BREAK)


def test_broken_order_is_caught():
    inputs = ("A", "B", "C")
    cell = cells_of(inputs, "Y", decompose(inputs, "Y", truth_table("(A ^ B) & C", inputs)), limit=1)[0]
    good = staged_orders(cell, max_breaks=len(cell.stages))[0]
    assert order_errors(cell, good) == []
    # a transistor left out of the n row
    k = next(i for i, f in enumerate(good.n_fets) if f is not None)
    assert order_errors(cell, replace(good, n_fets=good.n_fets[:k] + (None,) + good.n_fets[k + 1:]))
    # two columns of the p row swapped: the transistors no longer sit under their gates or between their nets
    i, j = [i for i, f in enumerate(good.p_fets) if f is not None and f.gate != good.p_fets[k].gate][:1][0], k
    p = list(good.p_fets)
    p[i], p[j] = p[j], p[i]
    assert order_errors(cell, replace(good, p_fets=tuple(p)))
