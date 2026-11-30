import json

import pytest

from gtke.record_ops import RecordError, count_rows, count_where
from gtke.records import read_records

# Made-up trees. Row 5 has only spaces as condition, row 6 has null.
TREES = [
    {"Street": "GRIFFITH AVENUE", "Condition": "Poor", "Species": "Acer platanoides"},
    {"Street": "Griffith Avenue", "Condition": "Poor", "Species": "Acer campestre"},
    {"Street": "Griffith Avenue", "Condition": "Good", "Species": "Aceraceae"},
    {"Street": "Malahide Rd", "Condition": "Poor", "Species": "Tilia"},
    {"Street": "Griffith Avenue", "Condition": "  ", "Species": "Tilia"},
    {"Street": "Griffith Avenue", "Condition": None, "Species": "Tilia"},
]
GRIFFITH = {"column": "Street", "op": "one_of", "values": ["GRIFFITH AVENUE", "Griffith Avenue"]}


@pytest.fixture
def rec(tmp_path):
    p = tmp_path / "SRC_000000000000__trees.json"
    p.write_text(json.dumps(TREES), encoding="utf-8")
    return read_records(p)[""]


def test_two_conditions_at_once(rec):                   # on Griffith Avenue (either spelling) AND Poor
    fact = count_rows(rec, [GRIFFITH, {"column": "Condition", "op": "equals", "value": "Poor"}])
    assert fact.value == 2 and fact.rows == (1, 2)


def test_not_never_counts_an_unknown(rec):              # on Griffith Avenue AND not Poor: row 3 only
    fact = count_rows(rec, [GRIFFITH, {"column": "Condition", "op": "not_one_of", "values": ["Poor"]}])
    assert fact.value == 1 and fact.rows == (3,)
    assert any("2 rows with empty Condition were left out" in n for n in fact.notes)


def test_one_condition_gives_the_same_as_before(rec):
    new = count_rows(rec, [{"column": "Condition", "op": "equals", "value": "Poor"}])
    old = count_where(rec, "Condition", "equals", "Poor")
    assert new.value == old.value == 3 and new.rows == old.rows


def test_starts_with_and_null(rec):
    acer = count_rows(rec, [{"column": "Species", "op": "starts_with", "value": "Acer "}])
    assert acer.rows == (1, 2)                          # 'Aceraceae' does not start with 'Acer ' (with a space)
    assert count_rows(rec, [{"column": "Condition", "op": "null"}]).rows == (6,)      # null, not the spaces
    assert count_rows(rec, [{"column": "Condition", "op": "empty"}]).rows == (5, 6)   # spaces too


def test_no_conditions_is_the_total(rec):
    assert count_rows(rec, []).value == 6


def test_clear_errors(rec):
    with pytest.raises(RecordError, match="Did you mean 'Species'"):
        count_rows(rec, [{"column": "species", "op": "equals", "value": "Tilia"}])
    with pytest.raises(RecordError, match="unknown operator 'like'"):
        count_rows(rec, [{"column": "Species", "op": "like", "value": "Tilia"}])