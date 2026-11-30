import json

import pytest

from gtke.record_ops import RecordError, top_group
from gtke.records import read_records

# Made-up trees. Row 7 has only spaces as street.
TREES = [
    {"Street": "GRIFFITH AVENUE", "Condition": "Poor"},
    {"Street": "Griffith Avenue", "Condition": "Poor"},
    {"Street": "Griffith Avenue", "Condition": "Good"},
    {"Street": "Malahide Rd", "Condition": "Poor"},
    {"Street": "Malahide Rd", "Condition": "Poor"},
    {"Street": "Oak Rd", "Condition": "Good"},
    {"Street": "  ", "Condition": "Poor"},
]
POOR = [{"column": "Condition", "op": "one_of", "values": ["Poor"]}]


@pytest.fixture
def rec(tmp_path):
    p = tmp_path / "SRC_000000000000__trees.json"
    p.write_text(json.dumps(TREES), encoding="utf-8")
    return read_records(p)[""]


def test_tie_gives_every_winner_and_case_note(rec):
    fact = top_group(rec, "Street")
    assert fact.value == {"groups": ["Griffith Avenue", "Malahide Rd"], "count": 2}
    assert fact.rows == (2, 3, 4, 5)
    assert any("letter case changes the answer" in n for n in fact.notes)      # ignoring case: Griffith has 3
    assert any("1 rows with empty Street" in n for n in fact.notes)


def test_ignore_case_merges_only_capitals(rec):
    fact = top_group(rec, "Street", ignore_case=True)
    assert fact.value == {"groups": ["GRIFFITH AVENUE / Griffith Avenue"], "count": 3}
    assert fact.rows == (1, 2, 3)


def test_with_a_condition(rec):
    fact = top_group(rec, "Street", conditions=POOR)
    assert fact.value == {"groups": ["Malahide Rd"], "count": 2}
    assert any("letter case changes the answer" in n for n in fact.notes)      # ignoring case: a tie with Griffith


def test_fewest_and_errors(rec):
    fact = top_group(rec, "Street", which="fewest")
    assert fact.value == {"groups": ["GRIFFITH AVENUE", "Oak Rd"], "count": 1}
    assert any("at least once" in n for n in fact.notes)
    with pytest.raises(RecordError, match="unknown way"):
        top_group(rec, "Street", which="biggest")