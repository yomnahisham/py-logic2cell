"""The build's own record (src/cell/build.py: seconds per step, what the search did, the search limit) and its
summary over every cell (src/cell/build_times.py). Each check has the broken case it must fail on."""

import csv
import json
from pathlib import Path

import pytest

from src.cell import build as b
from src.cell.build_times import FIELDS, largest, limits, requests, row, summary
from src.cell.layout import place
from src.cell.network import euler_orders, stage_variants

ROOT = Path(__file__).resolve().parents[2]
NAND2 = ROOT / "requests/hd/nand2_1.json"


class Clock:
    """A clock the test moves by hand."""

    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_a_step_is_named_without_its_number_and_brackets():
    assert b.step_key("4. Euler orders and placement (first 40 per variant, fewest contacts first)") == "euler orders and placement"
    assert b.step_key("5a. tuned: 3 candidates drawn, checked and measured") == "tuned"
    assert b.step_key("6. checks") == "checks"


def test_the_trace_books_seconds_to_the_step_that_ran():
    clock = Clock()
    log = b.Trace(clock)
    clock.now += 1                  # before the first step: in the total, in no step
    log.step("1. request")
    clock.now += 2
    log.step("4. orders and placement (the 100 ...)")
    clock.now += 30
    log.step("1. request")          # entered again: added to the same step
    clock.now += 3
    seconds = log.seconds()
    assert seconds == dict(steps={"request": 5.0, "orders and placement": 30.0}, total=36.0)
    assert sum(seconds["steps"].values()) <= seconds["total"]
    assert "== 1. request" in log.lines and "== 4. orders and placement (the 100 ...)" in log.lines     # the log is as before


def test_broken_trace_that_never_closes_its_step_books_nothing():
    """What seconds() must not do: report a step that is still running as zero."""
    clock = Clock()
    log = b.Trace(clock)
    log.step("2. network")
    clock.now += 7
    assert log.times == {}          # not booked while it runs
    assert log.seconds()["steps"] == {"network": 7.0}


def test_no_limit_is_never_over_and_a_limit_is_over_once_passed():
    assert not b.over(0.0, None, 1e9)
    assert not b.over(10.0, 5.0, 15.0) and b.over(10.0, 5.0, 15.01)
    assert b.SEARCH_S is None       # the default: a build's result does not depend on the machine's speed


def test_broken_search_that_runs_out_of_its_limit_is_refused_with_the_reason(tmp_path, monkeypatch):
    monkeypatch.setitem(b.CELLS, "handout", str(tmp_path))
    response = b.build(NAND2, limit_s=0)
    assert response["status"] == "fail"
    assert response["reason"] == "no layout within the search limit of 0 s: 0 orders tried in 1 passes, none drawn"
    assert "search limit of 0 s reached after 0 of" in (tmp_path / response["cell"] / "build.log").read_text()
    assert not (tmp_path / response["cell"] / "cell.gds").exists()


def test_a_limit_that_is_not_reached_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.setitem(b.CELLS, "handout", str(tmp_path))
    assert b.build(NAND2, place_only=True, limit_s=1e9) == b.build(NAND2, place_only=True)


def test_place_says_what_a_plan_took():
    stage = stage_variants(("A", "B"), "Y", "!(A & B)")[0]
    plan = place(stage, euler_orders(stage)[0])
    assert set(plan.work) == {"tries", "drawn", "widenings", "grown"}
    assert plan.work["tries"] >= plan.work["drawn"] >= 1 and plan.work["widenings"] >= 1 and plan.work["grown"] == 0


def report(total=10.0, search=4.0, rank=3, tries=50, drawn=5, widenings=1, grown=0, cut=0, passes=1):
    return dict(build=dict(
        seconds=dict(steps={"euler orders and placement": search, "chosen layout": total - search}, total=total,
                     chosen_layout={"drc, extraction and lvs": 2.0, "simulation": 3.0}),
        jobs=4, search=dict(passes=passes, orders_listed=8, orders_tried=8, orders_skipped=0, orders_drawn=6, orders_cut=cut,
                            stopped_by_limit=False, limit_s=None,
                            chosen={"pass": passes, "rank": rank, "tries": tries, "drawn": drawn, "widenings": widenings,
                                    "grown": grown})))


PASS = dict(status="pass", width_sites=4)
LIMIT = dict(MAX_TOTAL_ORDERS=420, TRY_BUDGET=20000, PLACE_BUDGET=400, MAX_WIDENINGS=300, MAX_GROWTH=12)


def test_a_row_holds_the_run_of_one_cell():
    r = row("dd2_gc1__x", "test", report(), PASS, True)
    assert list(r) == FIELDS
    assert (r["total_s"], r["search_s"], r["layout_s"], r["drc_lvs_s"], r["simulation_s"]) == (10.0, 4.0, 6.0, 2.0, 3.0)
    assert (r["chosen_rank"], r["chosen_tries"], r["chosen_drawn"], r["same_as_delivered"]) == (3, 50, 5, "yes")
    assert r["chosen_li_retry"] == "no"


def test_the_summary_holds_each_limit_against_the_largest_need():
    rows = [row("dd2_gc1__a", "hd", report(tries=12240, rank=7), PASS, True),
            row("dd2_gc1__b", "test", report(tries=900, rank=416, cut=3, passes=2), PASS, True)]
    assert largest(rows, "chosen_tries") == (12240, "dd2_gc1__a", 900)
    lines, ok = summary(rows, LIMIT, 8, 4)
    text = "\n".join(lines)
    assert ok and lines[-2] == "every request timed: PASS" and lines[-1].endswith("PASS")
    assert "at most 12240 (a), then 900   = 61% of the limit" in text
    assert "at most 416 (b), then 7   = 99% of the limit" in text
    assert "cut at MAX_TOTAL_ORDERS: 1 (b)" in text and "only in a later pass (met1 along a row, or a split of the network): 1 (b)" in text
    assert "the delivered layout, shape for shape: 2 of 2" in text


def test_broken_report_without_times_is_not_counted_as_measured():
    old = row("dd2_gc1__old", "hd", dict(network={}), PASS, True)       # a report an older build wrote
    assert old["status"] == "not timed" and old["total_s"] == ""
    lines, ok = summary([row("dd2_gc1__a", "hd", report(), PASS, True), old], LIMIT, 8, 4)
    assert not ok and lines[-2] == "every request timed: FAIL" and "requests without a timed report: 1 (old)" in lines


def test_an_order_drawn_again_for_li_alone_is_not_held_against_the_budgets():
    retried = report(tries=19540, drawn=1754)
    retried["build"]["search"]["chosen"]["li_retry"] = True
    rows = [row("dd2_gc1__a", "hd", report(tries=300, drawn=40), PASS, True), row("dd2_gc1__r", "test", retried, PASS, True)]
    assert largest(rows, "chosen_tries") == (300, "dd2_gc1__a", 0) and largest(rows, "chosen_drawn") == (40, "dd2_gc1__a", 0)
    assert "outside TRY_BUDGET and PLACE_BUDGET: 1 (r (19540 tries, 1754 drawn))" in "\n".join(summary(rows, LIMIT, 8, 4)[0])


def test_broken_rebuild_that_differs_from_the_delivered_layout_fails():
    lines, ok = summary([row("dd2_gc1__a", "hd", report(), PASS, False, delivered_sites=5)], LIMIT, 8, 4)
    text = "\n".join(lines)
    assert not ok and lines[-1] == "every layout built again is the delivered one: FAIL" and lines[-2].endswith("PASS")
    assert "shape for shape: 0 of 1" in text and "differ, sites delivered -> built again: a 5 -> 4" in text
    assert "of these with another width: 1 (a)" in text


def test_committed_measurement_covers_every_request_of_make_all():
    with (ROOT / "results/build_times.csv").open() as f:
        rows = list(csv.DictReader(f))
    names = [json.loads(request.read_text())["name"] for request, _, _ in requests()]
    assert [r["cell"] for r in rows] == names and len(names) == 32
    assert all(r["status"] == "pass" and float(r["total_s"]) > 0 and r["same_as_delivered"] in ("yes", "no") for r in rows)
    assert all(int(r["chosen_rank"]) <= limits()["MAX_TOTAL_ORDERS"] and int(r["chosen_tries"]) >= 1 for r in rows)
    text = (ROOT / "results/build_times.txt").read_text()
    assert "every request timed: PASS" in text
    for name, value in limits().items():        # the limits in the text are the code's
        assert any(line.split()[:2] == [name, str(value)] for line in text.splitlines()), name


@pytest.mark.xfail(strict=True, reason="11 delivered layouts were built by an earlier version of the generator and were "
                                       "not built again when it changed: results/build_times.txt")
def test_every_delivered_layout_is_what_the_generator_builds_now():
    with (ROOT / "results/build_times.csv").open() as f:
        assert all(r["same_as_delivered"] == "yes" for r in csv.DictReader(f))
