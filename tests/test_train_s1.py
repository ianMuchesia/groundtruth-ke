"""The S1 exam (S1.5): the 6 spreadsheet Train questions, answered ONLY through S1.

Each test gives a hand-written plan (later the LLM writes these), runs it, then checks:
  1. every number we report appears in the published Train answer,
  2. every cell the published evidence cites is in our evidence lines.
The 3 Liverpool questions (GeoJSON, CSV, GeoPackage) need other readers: stage S2.
Run from the project root:  pytest -q tests/test_train_s1.py
"""
import csv
from pathlib import Path

import pytest

from gtke.ops import numbers_in
from gtke.plan import PlanError, check_plan, run_plan

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data" / "sources").exists(), reason="competition data not present")

BUS01, BUS03, BUS04II, HSY = "SRC_f9068c4ee468", "SRC_275feba90619", "SRC_8512b6d57ce4", "SRC_d0ba40e73d2c"


def train(qid):
    with open(ROOT / "data" / "Train.csv", encoding="utf-8") as f:
        return next(r for r in csv.DictReader(f) if r["ID"] == qid)


def look(sid, source, sheet, row, col, **narrow):
    return {"id": sid, "op": "lookup", "source": source, "sheet": sheet, "row": row, "col": col, **narrow}


def check_against_train(result, qid, cited_cells):
    answer = train(qid)["Answer"]
    written = numbers_in(answer)
    for sid, value in result.report.items():
        assert value in written, f"{sid} = {value} is not in the Train answer: {answer}"
    ours = " ".join(result.evidence)
    for cell in cited_cells:
        assert f"cell {cell} " in ours + " ", f"Train evidence cites {cell}, ours does not:\n{ours}"


# ---- the 6 questions --------------------------------------------------------------------

def test_london_vs_rest_of_england():
    plan = {"use": "shown", "places": 2, "steps": [
        look("l25", BUS01, "BUS01a", "2025", "London"),
        look("l19", BUS01, "BUS01a", "2019", "London"),
        look("r25", BUS01, "BUS01a", "2025", "England outside London"),
        look("r19", BUS01, "BUS01a", "2019", "England outside London"),
        {"id": "london", "op": "ratio_percent", "args": ["l25", "l19"]},
        {"id": "rest", "op": "ratio_percent", "args": ["r25", "r19"]},
        {"id": "closer", "op": "largest", "args": {"London": "london", "England outside London": "rest"}},
    ], "report": ["london", "rest"]}
    r = run_plan(plan)
    assert r.winners["closer"] == "England outside London"
    check_against_train(r, "2e0fb2b9-99d3-4f21-bf7a-a56489ce351a", ["H23", "T23", "H29", "T29"])


def test_z_is_not_a_zero_share():
    plan = {"use": "shown", "steps": [
        look("met", BUS04II, "BUS04aii", "2022", "English metropolitan areas"),
        look("non", BUS04II, "BUS04aii", "2022", "English non-metropolitan areas"),
        look("eng", BUS04II, "BUS04aii", "2022", "England"),
        {"id": "met_share", "op": "share", "args": ["met", "eng"]},
        {"id": "non_share", "op": "share", "args": ["non", "eng"]},
    ], "report": ["met_share", "non_share"]}
    r = run_plan(plan)
    assert r.status == "not supported" and r.report == {}
    assert any("not applicable" in why for why in r.reasons)
    check_against_train(r, "0840316b-4488-43bb-9a16-de9ffa445d7c", ["A3", "C26", "D26"])
    # Train also cites "Notes, note 4". No cell points to note 4, so finding it is the
    # claim checker's job (stage S4), not S1's.


def test_km_per_journey():
    plan = {"use": "shown", "steps": [
        look("km", BUS03, "BUS03a_km", "2025", "England"),
        look("trips", BUS01, "BUS01a", "2025", "England"),
        {"id": "avg", "op": "divide", "args": ["km", "trips"], "unit": "km per journey"},
    ], "report": ["avg"]}
    r = run_plan(plan)
    check_against_train(r, "41108499-f2b9-45d4-922b-4ad00a9216e3", ["E29", "P29"])
    # The NTS-year part of this question comes from bus03 note 1: stage S4 again.


def hsy(sid, row, year, area, has_row):
    return look(sid, HSY, "Tulokset", row, year, block=area, unit="GWh", has_row=has_row)


def test_helsinki_metropolitan_rise():
    plan = {"use": "stored", "steps": [
        hsy("t24", "Yhteensä", "2024", "PKS", "Kaukolämpö"),
        hsy("t23", "Yhteensä", "2023", "PKS", "Kaukolämpö"),
        hsy("h24", "Asuminen", "2024", "PKS", "Asuminen"),
        hsy("h23", "Asuminen", "2023", "PKS", "Asuminen"),
        {"id": "rise", "op": "difference", "args": ["t24", "t23"]},
        {"id": "pct", "op": "percent_change", "args": ["t24", "t23"]},
        {"id": "homes", "op": "difference", "args": ["h24", "h23"]},
    ], "report": ["rise", "pct", "homes"]}
    r = run_plan(plan)
    assert r.report["homes"] != r.report["rise"]            # "did residential rise by the same?" -> No
    check_against_train(r, "0b7af6de-5f09-454e-827a-fd995c240b3a", ["AA9", "Z9", "AA11", "Z11"])


def test_residential_share_helsinki_espoo():
    plan = {"use": "stored", "steps": [
        hsy("hh", "Asuminen", "2024", "Helsinki", "Asuminen"),
        hsy("ht", "Yhteensä", "2024", "Helsinki", "Kaukolämpö"),     # Train uses the energy-type total
        hsy("eh", "Asuminen", "2024", "Espoo", "Asuminen"),
        hsy("et", "Yhteensä", "2024", "Espoo", "Kaukolämpö"),
        {"id": "hel", "op": "share", "args": ["hh", "ht"]},
        {"id": "esp", "op": "share", "args": ["eh", "et"]},
        {"id": "gap", "op": "points_difference", "args": ["esp", "hel"]},
        {"id": "higher", "op": "largest", "args": {"Helsinki": "hel", "Espoo": "esp"}},
    ], "report": ["hel", "esp", "gap"]}
    r = run_plan(plan)
    assert r.winners["higher"] == "Espoo"
    check_against_train(r, "3d9a1704-e43d-4fa9-8a7c-e05bb64fd733", ["AA24", "AA22", "AA37", "AA35"])


def test_city_increases():
    steps = []
    for city in ("Helsinki", "Espoo", "Vantaa"):
        c = city[:3].lower()
        steps += [hsy(f"{c}24", "Yhteensä", "2024", city, "Kaukolämpö"),
                  hsy(f"{c}23", "Yhteensä", "2023", city, "Kaukolämpö"),
                  {"id": f"{c}_rise", "op": "difference", "args": [f"{c}24", f"{c}23"]},
                  {"id": f"{c}_pct", "op": "percent_change", "args": [f"{c}24", f"{c}23"]}]
    steps += [{"id": "top_rise", "op": "largest", "args": {"Helsinki": "hel_rise", "Espoo": "esp_rise", "Vantaa": "van_rise"}},
              {"id": "top_pct", "op": "largest", "args": {"Helsinki": "hel_pct", "Espoo": "esp_pct", "Vantaa": "van_pct"}}]
    r = run_plan({"use": "stored", "steps": steps, "report": ["top_rise", "top_pct"]})
    assert r.winners == {"top_rise": "Helsinki", "top_pct": "Helsinki"}
    check_against_train(r, "4abd19dd-1b4e-49c8-9463-bf030c2782bc", ["AA22", "Z22", "AA35", "Z35"])


# ---- bad plans are refused, with a message the LLM can fix ----------------------------------

@pytest.mark.parametrize("plan, message", [
    ({"use": "both", "steps": []}, "'stored' or 'shown'"),
    ({"use": "shown", "steps": [{"id": "x", "op": "magic"}]}, "unknown operation 'magic'"),
    ({"use": "shown", "steps": [{"id": "x", "op": "difference", "args": ["a", "b"]}]}, "not an earlier step"),
    ({"use": "shown", "steps": [look("a", "SRC_000000000000", "S", "r", "c")]}, "no source file"),
    ({"use": "shown", "steps": [look("a", BUS01, "BUS01a", "2019", "London"),
                                {"id": "b", "op": "difference", "args": ["a"]}]}, "exactly 2 inputs"),
])
def test_bad_plans_are_refused(plan, message):
    with pytest.raises(PlanError, match=message):
        check_plan(plan)
