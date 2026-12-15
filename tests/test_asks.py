import json

import pytest

from gtke import asks, cards, finder
from gtke.facts import render

CARD = {"family": "made-up", "files": {"trees.json": {
    "columns": {"Code": "record code", "Street": "street", "Condition": "condition", "Species": "species",
                "Act_height": "height in metres"},
    "filter_columns": ["Street", "Condition", "Species"]}},
    "keys": {"trees.json": ["Code"]}}
ROWS = [
    {"Code": "T1", "Street": "Oak Road", "Condition": "Poor", "Species": "Acer campestre", "Act_height": "0"},
    {"Code": "T2", "Street": "Oak Road", "Condition": "Good", "Species": "Acer platanoides", "Act_height": "10"},
    {"Code": "T3", "Street": None, "Condition": "Stump", "Species": "Aceraceae", "Act_height": "6"},
    {"Code": "T4", "Street": "  ", "Condition": "Poor", "Species": "Tilia", "Act_height": "8"},
    {"Code": "T5", "Street": "Elm Road", "Condition": "", "Species": "Tilia", "Act_height": "4"},
]


@pytest.fixture
def card(tmp_path, monkeypatch):
    path = tmp_path / "SRC_000000000000__trees.json"
    path.write_text(json.dumps(ROWS), encoding="utf-8")
    monkeypatch.setattr(cards, "path_of", lambda file, *a: path)
    finder._FILES.clear()
    finder._VALUES.clear()
    return CARD


def said(question, card):
    facts, judge, _ = asks.answer_parts(question, card)
    return [render(f) for f in facts], judge


def test_null_count_and_its_percentage(card):
    facts, _ = said("How many records have Street recorded as null, and what percentage of all records is that?", card)
    assert facts == ["trees.json: 1 records where Street is null (JSON null).",
                     "trees.json: 1 of 5 records (20.00%) where Street is null (JSON null); denominator: all trees.json records."]


def test_two_denominators(card):
    facts, _ = said("Give the number marked Poor and its percentage of all rows. "
                    "Then give the percentage using only rows with a recorded condition.", card)
    assert "2 of 5 records (40.00%) where Condition is 'Poor'" in facts[0]
    assert "2 of 4 records (50.00%) where Condition is 'Poor'; denominator: records with a non-blank Condition" in facts[1]


def test_both_counts_blank_and_null(card):
    facts, judge = said("Can a trim-aware check find missing Street text even though SQL reports few nulls? Give both counts.", card)
    assert facts == ["trees.json: 2 records where Street is blank after trimming spaces.",
                     "trees.json: 1 records where Street is null (JSON null)."]
    assert judge


def test_starts_with_beats_a_look_alike_value(card):
    facts, _ = said("For the group whose Species text starts with Acer followed by a space, give the record count.", card)
    assert facts == ["trees.json: 2 records where Species starts with 'Acer '."]


def test_raw_and_filtered_means_and_number_removed(card):
    facts, judge = said("Compare the raw Act_height mean with the mean after keeping strictly positive values. "
                        "Does that identify the removed values as bad measurements?", card)
    assert "1 records where all records, removed by Act_height > 0." in facts[0]
    assert "the mean of Act_height is 5.60" in facts[1] and "Act_height > 0 is 7.00" in facts[2]
    assert judge


def test_record_lookup(card):
    facts, _ = said("Read record Code T2 for me: what are its Act_height and Street values?", card)
    assert facts == ["trees.json: the record with Code T2 has Act_height = 10; Street = Oak Road."]


def test_at_or_below_zero_and_blank_kept_separate(card):
    facts, _ = said("Our importer mixes blank Street values and Act_height values at or below zero. "
                    "How many of each are there? Keep them separate.", card)
    assert "trees.json: 2 records where Street is blank after trimming spaces." in facts
    assert "trees.json: 1 records where Act_height is at or below 0." in facts


def test_pair_of_columns_and_split(card):
    facts, _ = said("Does the pair Street and Condition identify one row? I want an actual duplicate check.", card)
    assert facts == ["trees.json: 0 Condition/Street values occur more than once, on 0 rows; "
                     "keeping one row per Condition/Street would discard 0 rows."]
    facts, _ = said("Give me a split by counting Condition.", card)
    assert facts == ["trees.json: records by Condition: Poor: 2, Good: 1, Stump: 1, (blank): 1 (total 5)."]
