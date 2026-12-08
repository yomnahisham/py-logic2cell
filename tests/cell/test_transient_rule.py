"""The rule the transient simulation is judged by (simulate.judge): the settled value at every step, and
no crossing of VDD/2 where the output should not change and one input changed. Where several inputs
change at the same instant a pulse is a hazard of the function, listed and not failed. Waveforms are
made here, so the rule is tested without ngspice."""

from src.cell.simulate import STEP, VDD, judge, sequence

NAND2 = 0x7


def wave_of(vectors, table, pulses=(), wrong=()):
    """An ideal output: the table's value through each step (5 points a step), with a pulse to the other
    rail in the middle of the steps in `pulses`, and the other rail throughout the steps in `wrong`."""
    points = []
    for j, v in enumerate(vectors):
        level = (table >> v & 1) ^ (j in wrong)
        for k in range(5):
            y = VDD * (level ^ (j in pulses and k == 2))
            points.append(((j + k / 5) * STEP * 1e-9, y))
    return points


def steps_by_inputs_changed(vectors, table):
    """Steps where the output keeps its value: {1: [...], 2: [...]} by the number of inputs that changed."""
    out = {}
    for j in range(1, len(vectors)):
        if (table >> vectors[j] & 1) == (table >> vectors[j - 1] & 1):
            out.setdefault((vectors[j] ^ vectors[j - 1]).bit_count(), []).append(j)
    return out


def test_ideal_waveform_passes():
    vectors = sequence(2)
    assert judge(vectors, NAND2, wave_of(vectors, NAND2), 2) == ([], [])


def test_the_sequence_changes_several_inputs_only_between_states():
    # inside a state every step is one input toggled or toggled back; the step to the next state is the
    # only place where several change
    for n in (2, 3, 4):
        vectors = sequence(n)
        several = [j for j in range(1, len(vectors)) if (vectors[j] ^ vectors[j - 1]).bit_count() > 1]
        assert several and all(j % (2 * n) == 0 for j in several)
        toggled = {(vectors[j - 1], vectors[j] ^ vectors[j - 1]) for j in range(1, len(vectors))
                   if (vectors[j] ^ vectors[j - 1]).bit_count() == 1}
        assert all((state, 1 << k) in toggled for state in range(1 << n) for k in range(n))


def test_broken_pulse_where_one_input_changes_is_an_error():
    vectors = sequence(2)
    j = steps_by_inputs_changed(vectors, NAND2)[1][0]
    errors, hazards = judge(vectors, NAND2, wave_of(vectors, NAND2, pulses={j}), 2)
    assert len(errors) == 1 and f"step {j} " in errors[0] and "glitched" in errors[0]
    assert hazards == []


def test_pulse_where_several_inputs_change_is_listed_and_not_failed():
    vectors = sequence(2)
    j = steps_by_inputs_changed(vectors, NAND2)[2][0]
    errors, hazards = judge(vectors, NAND2, wave_of(vectors, NAND2, pulses={j}), 2)
    assert errors == []
    assert len(hazards) == 1 and f"step {j} " in hazards[0] and "2 inputs at once" in hazards[0]


def test_broken_wrong_value_is_an_error_at_every_kind_of_step():
    vectors = sequence(2)
    kinds = steps_by_inputs_changed(vectors, NAND2)
    for j in (kinds[1][0], kinds[2][0], 0, len(vectors) - 1):
        errors, _ = judge(vectors, NAND2, wave_of(vectors, NAND2, wrong={j}), 2)
        assert any(f"step {j} " in e and "expected" in e for e in errors), j
