import math

from gtke import judge_lp

PS = [{"n": 1, "source": "SRC_000000000001__Guide.md", "where": "line 3", "text": "Not a census of living trees."},
      {"n": 2, "source": "SRC_000000000002__data.json", "where": "field notes", "text": "notes: Historic records."}]


def find(nums):
    return lambda prompt, schema: {"passages": nums}


def tokens(yes, no, unclear):
    """A fake one-token door that always gives these odds (with different spellings)."""
    return lambda prompt: [(" Yes", math.log(yes)), ("no", math.log(no)), (" unclear", math.log(unclear))]


def test_odds_add_up_spellings():
    got = judge_lp.odds([(" yes", math.log(0.3)), ("Yes", math.log(0.3)), (" No", math.log(0.2)), ("other", 0.0)])
    assert round(got["yes"], 2) == 0.75 and round(got["no"], 2) == 0.25 and got["cannot_tell"] == 0


def test_clear_yes_is_sure():
    got = judge_lp.judge_lp("Is it records?", PS, ask=find([1]), top=tokens(0.6, 0.3, 0.1))
    assert got["verdict"] == "yes" and got["sure"]


def test_calibration_turns_a_weak_yes_into_no():
    # raw: yes 0.45 > no 0.40; but qwen leans to yes, so after dividing by the lean, no wins
    got = judge_lp.judge_lp("I removed stump too, right?", PS, ask=find([1]), top=tokens(0.45, 0.40, 0.15))
    assert got["verdict"] == "no"


def test_nothing_found_means_no_decide_calls():
    calls = []
    got = judge_lp.judge_lp("Q?", PS, ask=find([999]), top=lambda p: calls.append(p) or [])
    assert got["verdict"] == "cannot_tell" and not got["sure"] and calls == []


def test_three_orders_and_listed_first():
    seen = []
    top = lambda p: seen.append(p) or [(" no", math.log(0.9)), (" yes", math.log(0.1))]
    got = judge_lp.judge_lp("Q?", PS, ask=find([1, 2]), top=top, listed=["SRC_000000000002"])
    assert len(seen) == 3 and all(p.endswith("Answer:") for p in seen)
    assert [p["n"] for p in got["passages"]] == [2, 1]