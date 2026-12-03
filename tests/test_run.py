import json

import pytest

from gtke import ask, cards, finder, run

CARD = {"family": "made-up-trees",
        "files": {"mini_trees.json": {"columns": {"Street": "street", "Height": "height in metres"},
                                      "filter_columns": ["Street"]}}}
ROWS = [{"Street": "Griffith Avenue", "Height": "4"}, {"Street": "Griffith Avenue", "Height": "10"},
        {"Street": "Malahide Rd", "Height": "7"}]
ROW = {"ID": "q1", "Question": "How many trees are on Griffith Avenue?", "Context": "",
       "Source_IDs": '["SRC_000000000000"]'}


@pytest.fixture
def data(tmp_path, monkeypatch):
    path = tmp_path / "SRC_000000000000__mini_trees.json"
    path.write_text(json.dumps(ROWS), encoding="utf-8")
    monkeypatch.setattr(cards, "path_of", lambda file, *a: path)
    finder._FILES.clear()
    finder._VALUES.clear()


def test_count_question_end_to_end(data, monkeypatch):
    monkeypatch.setattr(ask, "parts", lambda q: {"way": "count", "calculate": True, "judge": False})
    seen = []
    fake = lambda prompt, schema, **kw: seen.append(prompt) or {"answer": "There are 2 trees on Griffith Avenue."}
    pred, log = run.answer_row(ROW, CARD, ask_json=fake, top_tokens=lambda p: [])
    assert pred["answer"] == "There are 2 trees on Griffith Avenue." and log["by"] == "qwen"
    assert pred["evidence"][0].startswith("SRC_000000000000 | mini_trees.json")
    assert log["calls"] == 1 and "2 records" in seen[0]
    assert log["facts"][0].startswith("mini_trees.json: mean of Height = 7.00")
    assert log["calls"] == 1          # only one number column -> no column call, just the answer

def test_mean_question_picks_a_column(data, monkeypatch):
    monkeypatch.setattr(ask, "parts", lambda q: {"way": "mean", "calculate": True, "judge": False})

    def fake(prompt, schema, **kw):
        if "column" in schema["properties"]:
            return {"column": "mini_trees.json:Height"}
        return {"answer": "The average height on Griffith Avenue is 7.00."}
    pred, log = run.answer_row(dict(ROW, Question="Average height on Griffith Avenue?"), CARD, fake, lambda p: [])
    assert log["facts"][0].startswith("mini_trees.json: mean of Height = 7.00") and log["calls"] == 2


def test_guard_stops_at_the_cap():
    g = run.Guard(lambda p, s, **kw: {}, lambda p: [], limit=1)
    g.ask("a", {})
    with pytest.raises(RuntimeError, match="call cap"):
        g.top("b")
        
        
        
def test_file_hint_keeps_the_named_file():
    card = {"files": {"A.json": {"owner": "Dublin City Council", "date": "2024", "columns": {"x": ""}},
                      "B.json": {"owner": "County Council", "date": "2019", "columns": {"x": ""}}}}
    assert run.file_hint("Trees in the 2019 county survey?", card, ["A.json", "B.json"]) == ["B.json"]
    assert run.file_hint("Trees in the Dublin City inventory?", card, ["A.json", "B.json"]) == ["A.json"]
    assert run.file_hint("How many trees in total?", card, ["A.json", "B.json"]) == ["A.json", "B.json"]