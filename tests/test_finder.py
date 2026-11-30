import json

from gtke import cards, finder

CARD = {"family": "made-up-trees",
        "files": {"mini_trees.json": {"columns": {"Street": "street", "Condition": "condition", "Species": "species"}}}}
ROWS = [{"Street": "GRIFFITH AVENUE", "Condition": "Poor (Low Vitality/Extensive Defects)", "Species": "Lime spp"},
        {"Street": "Griffith Avenue", "Condition": "Stump", "Species": "London Plane"},
        {"Street": "Malahide Rd", "Condition": "Good (Normal Vitality)", "Species": "1"}]


def found(question, tmp_path, monkeypatch):
    path = tmp_path / "SRC_000000000000__mini_trees.json"
    path.write_text(json.dumps(ROWS), encoding="utf-8")
    monkeypatch.setattr(cards, "path_of", lambda file: path)
    finder._FILES.clear()
    finder._VALUES.clear()
    return {(column, value, how) for _, column, value, how in finder.mentions(question, CARD)}


def test_whole_values_any_letter_case(tmp_path, monkeypatch):
    got = found("How many London plane trees are on Griffith Avenue?", tmp_path, monkeypatch)
    assert got == {("Street", "GRIFFITH AVENUE", "whole"), ("Street", "Griffith Avenue", "whole"),
                   ("Species", "London Plane", "whole")}


def test_head_of_a_value_and_plural(tmp_path, monkeypatch):
    got = found("How many lime trees are in poor condition, and any stumps?", tmp_path, monkeypatch)
    assert got == {("Species", "Lime spp", "head"), ("Condition", "Poor (Low Vitality/Extensive Defects)", "head"),
                   ("Condition", "Stump", "whole")}


def test_spellings_are_never_merged_and_numbers_are_skipped(tmp_path, monkeypatch):
    assert found("How many trees on Malahide Road? Give me 1 number.", tmp_path, monkeypatch) == set()
    
    
    
    
def conds(question, tmp_path, monkeypatch):
    found("", tmp_path, monkeypatch)          # writes the made-up file and points the finder at it
    return {(c["column"], c["op"], frozenset(c["values"])) for c in finder.conditions(question, CARD)}


def test_not_leaves_a_value_out(tmp_path, monkeypatch):
    got = conds("How many trees on Griffith Avenue are not stumps?", tmp_path, monkeypatch)
    assert got == {("Street", "one_of", frozenset({"GRIFFITH AVENUE", "Griffith Avenue"})),
                   ("Condition", "not_one_of", frozenset({"Stump"}))}


def test_question_mark_ends_the_reach_of_not(tmp_path, monkeypatch):
    got = conds("Which trees are not in poor condition? Count the stumps.", tmp_path, monkeypatch)
    assert got == {("Condition", "not_one_of", frozenset({"Poor (Low Vitality/Extensive Defects)"})),
                   ("Condition", "one_of", frozenset({"Stump"}))}


def test_word_after_the_value(tmp_path, monkeypatch):
    got = conds("Lime trees aside, how many are on Griffith Avenue?", tmp_path, monkeypatch)
    assert got == {("Species", "not_one_of", frozenset({"Lime spp"})),
                   ("Street", "one_of", frozenset({"GRIFFITH AVENUE", "Griffith Avenue"}))}
    
    
    
    
    
def test_only_filter_columns_become_conditions(tmp_path, monkeypatch):
    found("", tmp_path, monkeypatch)
    card = {"family": "made-up-trees", "files": {"mini_trees.json": {
        "columns": CARD["files"]["mini_trees.json"]["columns"], "filter_columns": ["Condition"]}}}
    question = "How many stumps are on Griffith Avenue?"
    assert [c["column"] for c in finder.conditions(question, card)] == ["Condition"]
    assert "Street" in {column for _, column, _, _ in finder.mentions(question, card)}   # still seen, just not a condition