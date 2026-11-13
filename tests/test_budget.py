"""Tests for the budget guard (S0 step 4), using a fake model (no real LLM needed).
Run from the project root:  pytest -q tests/test_budget.py
"""
import json

import pytest

from gtke.budget import Budget, BudgetExceeded



class FakeModel:
    """Pretends to be an LLM: always 'generates' the same number of tokens."""

    def __init__(self, tokens_per_call=100):
        self.tokens_per_call = tokens_per_call
        self.times_called = 0

    def __call__(self, prompt, max_new_tokens):
        self.times_called += 1
        return f"fake answer to: {prompt}", self.tokens_per_call


def test_stops_a_fake_model_at_12_calls():
    budget, model = Budget(), FakeModel(tokens_per_call=10)
    done = 0
    with pytest.raises(BudgetExceeded):
        for _ in range(20):
            budget.call(model, "plan", "q1", "plan", max_new_tokens=50)
            done += 1
    assert done == 12
    assert model.times_called == 12   # the 13th call never reached the model


def test_stops_before_the_token_limit():
    budget, model = Budget(), FakeModel(tokens_per_call=1000)
    for _ in range(9):
        budget.call(model, "p", "q1", "plan", max_new_tokens=1000)   # 9 x 1000 = 9,000 used
    with pytest.raises(BudgetExceeded):
        budget.call(model, "p", "q1", "plan", max_new_tokens=1000)
    assert model.times_called == 9


def test_reserves_the_worst_case_before_calling():
    budget, model = Budget(), FakeModel(tokens_per_call=100)
    budget.call(model, "p", "q1", "plan", max_new_tokens=8500)  # really used 100
    budget.used["q1"]["tokens"] = 8500                           # pretend 8,500 already used
    with pytest.raises(BudgetExceeded):
        # Even if the model would only write 100 tokens, it MIGHT write 1,000, which is over 9,000.
        budget.call(model, "p", "q1", "compose", max_new_tokens=1000)


def test_shared_call_charges_every_question_in_full():
    budget, model = Budget(), FakeModel(tokens_per_call=300)
    budget.call(model, "plan the whole case", ["q1", "q2", "q3"], "case_plan", max_new_tokens=500)
    for qid in ["q1", "q2", "q3"]:
        assert budget.used[qid]["calls"] == 1
        assert budget.used[qid]["tokens"] == 300       # not 100 each: the full 300 each
        assert budget.used[qid]["call_ids"] == [1]


def test_questions_have_separate_budgets():
    budget, model = Budget(), FakeModel(tokens_per_call=10)
    for _ in range(12):
        budget.call(model, "p", "q1", "plan", max_new_tokens=50)
    budget.call(model, "p", "q2", "plan", max_new_tokens=50)   # q2 still has room
    assert budget.room("q2") == (11, 8990)


def test_model_writing_too_much_is_caught():
    budget, model = Budget(), FakeModel(tokens_per_call=700)
    with pytest.raises(BudgetExceeded):
        budget.call(model, "p", "q1", "plan", max_new_tokens=500)


def test_log_line_per_question(tmp_path):
    log = tmp_path / "budget.jsonl"
    budget, model = Budget(log_path=log), FakeModel(tokens_per_call=200)
    budget.call(model, "p", ["q1", "q2"], "case_plan", max_new_tokens=500)
    budget.call(model, "p", "q1", "compose", max_new_tokens=500)
    budget.finish("q1")
    budget.finish("q2")
    lines = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    assert lines[0] == {"question": "q1", "calls": 2, "tokens": 400, "call_ids": [1, 2],
                        "purposes": ["case_plan", "compose"]}
    assert lines[1]["question"] == "q2" and lines[1]["calls"] == 1


def test_our_limits_cannot_exceed_the_official_ones():
    with pytest.raises(ValueError):
        Budget(max_calls=16)
    with pytest.raises(ValueError):
        Budget(max_tokens=12_001)