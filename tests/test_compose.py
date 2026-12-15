from decimal import Decimal

from gtke import compose

FACTS = [{"text": "DCC.json: 412 records with Street GRIFFITH AVENUE or Griffith Avenue",
          "evidence": "SRC_a9426f7d7b10 | DCC.json, field Street | 412 records"}]
RULE = {"n": 3, "source": "SRC_36c9e32d5795__Analysis.md", "where": "line 3",
        "text": "They are historic inventory records, not a census of all living trees."}
SURE_NO = {"verdict": "no", "sure": True, "passages": [RULE]}


def fake(*answers):
    seen = []

    def ask(prompt, schema):
        seen.append(prompt)
        return {"answer": answers[len(seen) - 1]}
    return ask, seen


def test_numbers_are_compared_as_values():
    assert compose.numbers("1,941 rows, mean 8.10 m") == {Decimal("1941"), Decimal("8.1")}
    assert compose.fmt(1941) == "1,941" and compose.fmt(Decimal("8.104")) == "8.10"


def test_right_numbers_pass_first_time():
    ask, seen = fake("DCC lists 412 records on Griffith Avenue; that is not a count of living trees.")
    got = compose.compose("How many trees on Griffith Avenue, and are they living trees?", FACTS, SURE_NO, ask)
    assert got["by"] == "qwen" and len(seen) == 1
    assert got["evidence"][0].startswith("SRC_a9426f7d7b10") and got["evidence"][1].startswith("SRC_36c9e32d5795 | Analysis.md, line 3")


def test_a_wrong_number_gets_one_retry():
    ask, seen = fake("DCC lists 421 records.", "DCC lists 412 records.")
    got = compose.compose("How many trees on Griffith Avenue?", FACTS, None, ask)
    assert got["by"] == "qwen-retry" and "421" in seen[1]


def test_wrong_twice_means_code_writes_it():
    ask, _ = fake("There are 999 trees.", "There are 998 trees.")
    got = compose.compose("How many trees on Griffith Avenue?", FACTS, None, ask)
    assert got["by"] == "code" and "412 records" in got["answer"]


def test_unsure_judge_must_not_say_yes_or_no():
    ask, seen = fake("The documentation says the files are historic records, not a census of living trees.")
    compose.compose("Can we call them living trees?", FACTS, {"verdict": "no", "sure": False, "passages": [RULE]}, ask)
    assert "Do NOT say yes or no" in seen[0]


def test_numbers_from_the_question_and_rules_are_allowed():
    ask, _ = fake("For 2024, the rule uses 0 and 25 metres.")
    rule = dict(RULE, text="Use 0, 5, 10, 15, 20, 25 metres for the bands.")
    got = compose.compose("What bands were used in 2024?", [], {"verdict": "yes", "sure": True, "passages": [rule]}, ask)
    assert got["by"] == "qwen"