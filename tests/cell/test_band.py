from src.cell.band import Item, Stats, solutions
from src.cell.layout import CUT_PITCH, GRID, LI_SPACE, PAD_HALF, PAD_REACH, band_clear


def test_band_backtracks_where_greedy_would_not():
    a = Item("A", "pad", 0.165, gates=(0.0, 0.0), reach=1.0)    # wants x = 0
    b = Item("B", "pad", 0.165, gates=(0.2, 0.2), reach=0.2)    # must sit in 0 .. 0.4
    found = next(solutions([a, b], lambda p, q: 0.5, 0.005, 0.17, False, 1000, Stats()))
    assert abs(found[0] - found[1]) >= 0.5 - 1e-9

def two_runs_of_one_net():
    """Input B on two gates 0.94 um apart, as in (A ^ B) & C: the inverter of B, a diffusion break, and
    the stage that takes B. Other gates keep each contact off its own gate and on the side of the break,
    where the nearest places are 2.795 and 3.055: 0.26 um apart, less than the contact pitch."""
    return [Item("B", "pad", PAD_HALF, gates=(2.455, 2.455), reach=0.9, blocked=((2.255, 0.54),)),
            Item("B", "pad", PAD_HALF, gates=(3.395, 3.395), reach=0.9, blocked=((3.595, 0.54),))]


def test_two_contacts_of_one_net_keep_the_contact_pitch():
    found = next(solutions(two_runs_of_one_net(), band_clear, GRID, LI_SPACE, False, 1000, Stats()))
    assert abs(found[0] - found[1]) >= CUT_PITCH - 1e-9


def test_broken_rule_that_lets_one_nets_contacts_touch():
    # the rule as it was: distances only between different nets. The same search then puts the two
    # contacts closer than the pitch, which is what Magic reported as licon.2 on (A ^ B) & C
    between_nets_only = lambda a, b: 0 if a.net == b.net else band_clear(a, b)
    found = next(solutions(two_runs_of_one_net(), between_nets_only, GRID, LI_SPACE, False, 1000, Stats()))
    assert (found[0], found[1]) == (2.795, 3.055)
    assert abs(found[0] - found[1]) < CUT_PITCH


def test_objects_of_different_nets_keep_their_distance_as_before():
    a = Item("A", "pad", PAD_HALF, gates=(0.0, 0.0), reach=PAD_REACH)
    b = Item("B", "pad", PAD_HALF, gates=(0.1, 0.1), reach=PAD_REACH)
    y = Item("A", "crossing", 0.085, candidates=(0.0,))
    assert band_clear(a, b) == band_clear(b, a) > 2 * PAD_HALF
    assert band_clear(a, y) == 0        # a net's contact may sit on its own crossing
    found = next(solutions([a, b, y], band_clear, GRID, LI_SPACE, False, 1000, Stats()))
    assert abs(found[0] - found[1]) >= band_clear(a, b) - 1e-9
