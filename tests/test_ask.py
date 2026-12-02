from gtke import ask
from test_finder import CARD, found


def count(question, tmp_path, monkeypatch):
    found("", tmp_path, monkeypatch)          # made-up file from test_finder
    return ask.count(question, CARD)


def test_count_with_two_conditions_and_not(tmp_path, monkeypatch):
    got = count("How many trees on Griffith Avenue are not stumps?", tmp_path, monkeypatch)
    assert list(got) == ["mini_trees.json"]
    assert got["mini_trees.json"].value == 1          # GRIFFITH AVENUE, Poor, Lime
    assert "Street" in got["mini_trees.json"].columns and "Condition" in got["mini_trees.json"].columns


def test_both_spellings_are_counted(tmp_path, monkeypatch):
    assert count("How many trees are on Griffith Avenue?", tmp_path, monkeypatch)["mini_trees.json"].value == 2


def test_nothing_found_means_no_answer(tmp_path, monkeypatch):
    assert count("How many trees are on Malahide Road?", tmp_path, monkeypatch) == {}
    
    
    
    
def test_way_from_the_words():
    assert ask.way("What is the average height of lime trees?") == "mean"
    assert ask.way("How many different species are on the street?") == "distinct"
    assert ask.way("Which is the tallest tree in the park?") == "max"
    assert ask.way("What is the range of heights?") == "range"
    assert ask.way("How many stumps are there?") == "count"
    assert ask.way("Which street has the most trees?") is None          # grouping, not built yet
    
    
    
    
import pytest


@pytest.mark.skipif(not ask.WAY_MODEL.exists(), reason="way model not downloaded (outputs/models/ways_setfit)")
def test_way_picker_loads_and_answers():
    # a check that loading works, not a score: the scores are in evals/ways_colab.py
    assert ask.pick_way("What is the average height of lime trees?") == "mean"
    assert ask.pick_way("How many stumps are on Griffith Avenue?") == "count"
    assert ask.pick_way("Which street has the most trees?") == "top_group"
    
    
    
def test_direction_keeps_what_two_of_three_say():
    # fake qwen that always picks the first option: asks give high, low, high -> high
    assert ask.pick_direction("Which ward has the most parks?", lambda prompt, field, options: options[0]) == "high"
    # fake qwen that always says low
    assert ask.pick_direction("Which ward has the fewest parks?", lambda prompt, field, options: "low") == "low"


def test_direction_prompt_carries_the_question():
    seen = []
    ask.pick_direction("Which ward has the fewest parks?", lambda prompt, field, options: seen.append(prompt) or "low")
    assert len(seen) == 3 and all("Which ward has the fewest parks?" in p for p in seen)
    
    
@pytest.mark.skipif(not ask.PARTS_MODEL.exists() or not ask.WAY_MODEL.exists(), reason="models not downloaded")
def test_parts_router():
    # a check that loading works, not a score: the scores are in evals/train_parts.py
    assert ask.parts("How many stumps are on Griffith Avenue?") == {"way": "count", "calculate": True, "judge": False}
    p = ask.parts("Can I tell the council that the inspection costs are real prices?")
    assert p["judge"]