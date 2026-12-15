from pathlib import Path

import pytest

from gtke import cards

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("card_file", sorted((ROOT / "src" / "gtke" / "cards").glob("*.json")))
@pytest.mark.skipif(not (ROOT / "data" / "sources").exists(), reason="competition data not present")
def test_every_card_matches_its_files(card_file):
    assert cards.check(cards.load(card_file.stem)) == []


def test_a_wrong_column_name_is_caught():
    card = {"files": {"x.csv": {"columns": {"Specie": "a typo"}}},
            "same_idea_different_column": {"species": {"x.csv": ["Species"]}}}
    problems = cards.check(card, sources="/nowhere")
    assert any("0 files called x.csv" in p for p in problems)
    assert any("Species is not described" in p for p in problems)
    
    
    
def test_a_filter_column_must_be_described():
    card = {"files": {"x.csv": {"columns": {"Street": "street"}, "filter_columns": ["Street", "Stret"]}}}
    problems = cards.check(card, sources="/nowhere")
    assert any("filter column 'Stret'" in p for p in problems)
    assert not any("filter column 'Street'" in p for p in problems)