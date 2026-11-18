"""The plan runner with record steps (S1, last item of DL-001).
The 2 Liverpool Train questions as PLANS, plus a count that feeds a sum, plus bad plans.
Run from the project root:  pytest -q tests/test_plan_records.py
"""
import datetime as dt
from decimal import Decimal
from pathlib import Path

import pytest

from gtke.plan import PlanError, check_plan, run_plan

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data" / "sources").exists(), reason="competition data not present")

TREES, ORDERS, ZONES, GPKG = "SRC_013eda19f72a", "SRC_5b6ce878f23c", "SRC_4b81bb5b1c48", "SRC_5ddbc42bcd4a"


def test_train_1bbb3964_reference_sets_match_as_a_plan():
    plan = {"use": "stored", "steps": [
        {"id": "diff", "op": "set_difference", "source": TREES, "column": "reference",
         "other_source": GPKG, "other_layer": "ezytreevcurrenttpotrees", "other_column": "reference"},
        {"id": "dup_csv", "op": "duplicates", "source": TREES, "column": "reference"},
        {"id": "dup_gpkg", "op": "duplicates", "source": GPKG, "layer": "ezytreevcurrenttpotrees", "column": "reference"},
    ], "report": ["diff", "dup_csv", "dup_gpkg"]}
    r = run_plan(plan)
    assert r.report == {"diff": [[], []], "dup_csv": {}, "dup_gpkg": {}}
    text = "\n".join(r.evidence)
    assert "tpo-trees.csv, field reference" in text and "trees.gpkg, layer ezytreevcurrenttpotrees" in text
    assert "no duplicate reference values" in text


def test_train_1d78cef6_tpo453_as_a_plan():
    plan = {"use": "stored", "steps": [
        {"id": "days", "op": "date_difference", "source": ORDERS, "key_column": "reference", "key": "TPO453",
         "from_column": "made_date", "to_column": "confirmed_date"}], "report": ["days"]}
    r = run_plan(plan)
    assert r.report["days"] == {"from": dt.date(2018, 4, 20), "to": dt.date(2018, 5, 25), "days": 35}
    assert r.evidence[0].endswith("| 2018-04-20 to 2018-05-25: 35 days")


def test_a_count_feeds_a_sum():
    """What percent of tree points have no confirmed date? 76 / 1,571 x 100 = 4.84%."""
    plan = {"use": "stored", "places": 2, "steps": [
        {"id": "none", "op": "count_where", "source": TREES, "column": "confirmed-date", "operator": "empty"},
        {"id": "all", "op": "count", "source": TREES},
        {"id": "pct", "op": "share", "args": ["none", "all"]}], "report": ["none", "all", "pct"]}
    r = run_plan(plan)
    assert r.report == {"none": 76, "all": 1571, "pct": Decimal("4.84")}
    assert "76 records where confirmed-date empty" in r.evidence[0]


def test_group_counts_in_a_plan():
    r = run_plan({"use": "stored", "steps": [
        {"id": "types", "op": "count_by_group", "source": ZONES, "column": "tree-preservation-zone-type"}],
        "report": ["types"]})
    assert sum(r.report["types"].values()) == 727


def test_wrong_column_is_sent_back_for_repair():
    with pytest.raises(PlanError, match="Did you mean 'confirmed-date'"):
        run_plan({"use": "stored", "steps": [
            {"id": "x", "op": "count_where", "source": TREES, "column": "confirmed_date", "operator": "empty"}],
            "report": ["x"]})


def test_missing_data_is_not_supported_not_a_crash():
    """TPO453 exists, but a key that is not in the file cannot give a date difference."""
    r = run_plan({"use": "stored", "steps": [
        {"id": "d", "op": "date_difference", "source": ORDERS, "key_column": "reference", "key": "TPO99999",
         "from_column": "made_date", "to_column": "confirmed_date"}], "report": ["d"]})
    assert r.status == "not supported" and "0 rows have reference = 'TPO99999'" in r.reasons[0]


@pytest.mark.parametrize("step, message", [
    ({"id": "x", "op": "count_where", "source": TREES, "column": "notes"}, "needs 'operator'"),
    ({"id": "x", "op": "count_where", "source": TREES, "column": "notes", "operator": "magic"}, "unknown operator"),
    ({"id": "x", "op": "set_difference", "source": TREES, "column": "reference",
      "other_source": "SRC_000000000000", "other_column": "reference"}, "no source file"),
])
def test_bad_record_steps_are_refused(step, message):
    with pytest.raises(PlanError, match=message):
        check_plan({"use": "stored", "steps": [step], "report": []})
