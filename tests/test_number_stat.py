import json

import pytest

from gtke.record_ops import RecordError, distinct_values, number_stat
from gtke.records import read_records

# Made-up trees. Row 4 is empty, row 5 is a word, row 6 is on another street.
TREES = [
    {"Street": "Griffith Avenue", "Act_height": "4", "Species": "Tilia"},
    {"Street": "GRIFFITH AVENUE", "Act_height": "10", "Species": "Acer"},
    {"Street": "Griffith Avenue", "Act_height": "10", "Species": "tilia"},
    {"Street": "Griffith Avenue", "Act_height": "", "Species": "Tilia"},
    {"Street": "Griffith Avenue", "Act_height": "unknown", "Species": "Acer"},
    {"Street": "Malahide Rd", "Act_height": "7.5", "Species": "Tilia"},
]
GRIFFITH = [{"column": "Street", "op": "one_of", "values": ["GRIFFITH AVENUE", "Griffith Avenue"]}]


@pytest.fixture
def rec(tmp_path):
    p = tmp_path / "SRC_000000000000__trees.json"
    p.write_text(json.dumps(TREES), encoding="utf-8")
    return read_records(p)[""]


def test_max_keeps_ties_and_says_what_was_left_out(rec):
    fact = number_stat(rec, "Act_height", "max", GRIFFITH)
    assert fact.value == 10 and fact.rows == (2, 3)
    assert any("1 rows with empty" in n for n in fact.notes)
    assert any("1 rows with Act_height that is not a number" in n for n in fact.notes)


def test_mean_with_condition(rec):
    assert number_stat(rec, "Act_height", "mean", GRIFFITH).value == 8          # (4 + 10 + 10) / 3


def test_min_and_range(rec):
    assert number_stat(rec, "Act_height", "min").value == 4                     # no conditions: all rows
    fact = number_stat(rec, "Act_height", "range", GRIFFITH)
    assert fact.value == 6 and fact.rows == (1, 2, 3)


def test_distinct_keeps_capitals_apart_with_a_note(rec):
    fact = distinct_values(rec, "Species", GRIFFITH)
    assert fact.value == ["Acer", "Tilia", "tilia"]
    assert any("differ only in capital letters" in n for n in fact.notes)


def test_clear_errors(rec):
    with pytest.raises(RecordError, match="unknown way"):
        number_stat(rec, "Act_height", "average")
    with pytest.raises(RecordError, match="no number"):
        number_stat(rec, "Species", "max")
        
        
        
        
def test_band_lower_edge_mean(tmp_path):
    from gtke.record_ops import band_stat
    rows = [{"Height": "00 to 05m"}, {"Height": "05 to 10m"}, {"Height": "Over 25m"}, {"Height": ""}, {"Height": "Unknown"}]
    p = tmp_path / "SRC_000000000000__bands.json"
    p.write_text(json.dumps(rows), encoding="utf-8")
    edges = {"00 to 05m": 0, "05 to 10m": 5, "10 to 15m": 10, "15 to 20m": 15, "20 to 25m": 20, "Over 25m": 25}
    fact = band_stat(read_records(p)[""], "Height", "mean", edges)
    assert fact.value == 10                                    # (0 + 5 + 25) / 3
    assert any("1 rows with empty" in n for n in fact.notes)
    assert any("not one of the bands" in n for n in fact.notes)