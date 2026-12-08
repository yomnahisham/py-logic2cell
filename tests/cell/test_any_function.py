"""The functions the generator refused before (requests/any/), built in full into cells_any/
(src/cell/any_function.py). Those in DRAWN must have a layout and a clean row in
results/any_function.csv; the others must at least be refused with a reason, and a row with a failed
check must not count as built. The all-functions run (results/networks.txt) must cover every function
and report none wrong."""

import csv
import json
import re
from pathlib import Path

from src.cell.any_function import FIELDS, FOLDER, OUT, REQUESTS, passes
from src.cell.coverage import finished

ROOT = Path(__file__).resolve().parents[2]
# drawn and clean today. The other requests (xor3_1, xor4_1, or_xor_and_1) get a network that is right at
# switch level, but no order of its stages can be routed in one row yet: they must be refused, with why
DRAWN = {"dd2_gc1__and4_1", "dd2_gc1__nand4_1", "dd2_gc1__or4_1", "dd2_gc1__and_xor_1"}
FILES = ("cell.gds", "cell.spice", "cell_extracted.spice", "cell_extracted_rc.spice", "report.json", "response.json",
         "build.log")


def rows():
    with OUT.open() as f:
        return list(csv.DictReader(f))


def test_every_request_has_a_row_and_the_drawn_ones_are_clean():
    built = {r["cell"]: r for r in rows()}
    names = {json.loads(request.read_text())["name"] for request in REQUESTS.glob("*.json")}
    assert len(names) == 7 and names == set(built) and DRAWN <= names
    for name in sorted(DRAWN):
        assert passes(built[name]), built[name]
        for file in FILES:
            assert (ROOT / FOLDER / name / file).is_file(), (name, file)


def test_a_function_that_is_not_drawn_is_refused_with_the_reason():
    for row in rows():
        if row["cell"] not in DRAWN and not passes(row):
            assert row["status"] == "fail" and row["drc"] == "" and "stages" in row["reason"], row
            assert not (ROOT / FOLDER / row["cell"] / "cell.gds").exists()


def test_rows_agree_with_the_responses():
    for row in rows():
        response = json.loads((ROOT / FOLDER / row["cell"] / "response.json").read_text())
        assert response["status"] == row["status"]
        if row["cell"] in DRAWN:
            assert str(response["width_sites"]) == row["width_sites"]
            assert str(response["transistors"]) == row["transistors"]
            assert str(response["checks"]["drc"]) == row["drc"] and response["checks"]["lvs"] == row["lvs"]


def test_broken_row_with_a_failed_check_is_not_built():
    good = dict(zip(FIELDS, ["x", "A & B", "0x8", "pass", "2", "6", "4", "5.0", "0", "match", "match", "0", "pass",
                             "pass", "0", "", "", ""]))
    assert len(good) == len(FIELDS)
    assert passes(good)
    for field, bad in (("status", "fail"), ("drc", "2"), ("lvs", "mismatch"), ("rc_lvs", "mismatch"),
                       ("abutment", "1"), ("layers", "fail"), ("truth_table_check", "fail"), ("drc", "")):
        assert not passes({**good, field: bad}), field


def test_all_functions_run_covers_every_function():
    text = (ROOT / "results/networks.txt").read_text()
    assert re.search(r"constants left out: 65534\n", text)
    assert re.search(r"at most 3 transistors in series: 65534\n", text)
    assert re.search(r"wrong or refused at switch level \(all 16 input combinations\): 0\n", text)
    assert text.rstrip().endswith("result: PASS")
    with (ROOT / "results/networks.csv").open() as f:
        assert sum(int(r["functions"]) for r in csv.DictReader(f)) == 65534


def test_resumed_sweep_keeps_the_rows_that_ended_with_a_result():
    assert finished(dict(status="placed", reason=""))
    assert finished(dict(status="fail", reason="a network of 4 stages, and none of the 400 orders tried can be drawn"))


def test_broken_row_the_budget_stopped_is_not_kept():
    for reason in ("no layout within 900 s", "the placement stopped without a result"):
        assert not finished(dict(status="fail", reason=reason)), reason
    assert not finished(dict(status="not tried", reason="network of 24 transistors: the sweep places at most 22"))


def coverage():
    with (ROOT / "results/coverage.csv").open() as f:
        return list(csv.DictReader(f))


def test_coverage_sweep_covers_every_class_and_says_what_it_left_out():
    """results/coverage.csv as committed: `--most 22 --budget 1800`."""
    rows = coverage()
    assert len(rows) == 208 and len({r["class_table"] for r in rows}) == 208
    tried = [r for r in rows if r["status"] != "not tried"]
    assert len(tried) == 47 and all(int(r["transistors"]) <= 22 for r in tried)
    assert all(int(r["transistors"]) > 22 and "at most 22" in r["reason"] for r in rows if r["status"] == "not tried")
    placed = [r for r in tried if r["status"] == "placed"]
    assert len(placed) == 36 and all(r["width_sites"] and not r["reason"] for r in placed)
    assert sum(r["stages"] == "1" for r in placed) == 8 == sum(r["stages"] == "1" for r in rows)     # every one-stage class
    failed = [r for r in tried if r["status"] == "fail"]
    assert all(r["reason"] and not r["width_sites"] for r in failed)
    assert sum(not finished(r) for r in failed) == 3 and sum("can be drawn in one row" in r["reason"] for r in failed) == 8


def test_broken_sweep_row_without_a_width_or_a_reason():
    """What the test above relies on: a placed row has a width, a failed row has a reason."""
    rows = coverage()
    assert not any(r["status"] == "placed" and not r["width_sites"] for r in rows)
    assert not any(r["status"] in ("fail", "not tried") and not r["reason"] for r in rows)
    assert {r["status"] for r in rows} == {"placed", "fail", "not tried"}
