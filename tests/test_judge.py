from gtke import judge

PS = [{"n": 1, "source": "SRC_000000000001__Guide.md", "where": "line 3", "text": "Not a census of living trees."},
      {"n": 2, "source": "SRC_000000000002__data.json", "where": "field notes", "text": "notes: Historic records."},
      {"n": 3, "source": "SRC_000000000001__Guide.md", "where": "line 5", "text": "Costs are made up."}]


def fake(replies):
    """A fake qwen that gives these replies in turn, and remembers every prompt."""
    seen = []

    def ask(prompt, schema, **kw):
        seen.append(prompt)
        return replies[len(seen) - 1]
    return ask, seen


def test_find_then_decide_twice():
    ask, seen = fake([{"passages": [1, 999, 1, 2]}, {"verdict": "no"}, {"verdict": "no"}])
    got = judge.judge("Can we call this a count of living trees?", PS, ask=ask)
    assert got["verdict"] == "no" and got["sure"]
    assert [p["n"] for p in got["passages"]] == [1, 2]            # 999 dropped, the repeated 1 kept once
    assert len(seen) == 3


def test_decide_sees_only_the_found_passages():
    ask, seen = fake([{"passages": [3]}, {"verdict": "yes"}, {"verdict": "yes"}])
    judge.judge("Are the costs real?", PS, ask=ask)
    assert "[1] Not a census" in seen[0] and "[3] Costs are made up." in seen[0]    # FIND sees everything
    assert "[3] Costs are made up." in seen[1] and "[1] Not a census" not in seen[1]  # DECIDE sees only [3]


def test_disagreement_means_cannot_tell_not_sure():
    ask, _ = fake([{"passages": [1]}, {"verdict": "yes"}, {"verdict": "no"}])
    got = judge.judge("Is it a census?", PS, ask=ask)
    assert got["verdict"] == "cannot_tell" and not got["sure"]


def test_nothing_found_means_one_call_only():
    ask, seen = fake([{"passages": [999]}])
    got = judge.judge("Is it a census?", PS, ask=ask)
    assert got == {"verdict": "cannot_tell", "sure": False, "passages": []} and len(seen) == 1


def test_listed_source_comes_first_and_options_are_reversed():
    ask, seen = fake([{"passages": [1, 2]}, {"verdict": "no"}, {"verdict": "no"}])
    got = judge.judge("Is it a census?", PS, listed=["SRC_000000000002"], ask=ask)
    assert [p["n"] for p in got["passages"]] == [2, 1]
    assert seen[1].index("yes ") < seen[1].index("cannot_tell") and seen[2].index("cannot_tell") < seen[2].index("yes ")


def test_reason_boxes_come_before_the_verdict():
    schema = judge.decide_schema(judge.ORDERS[0], reason=True)
    assert list(schema["properties"]) == ["rule", "did", "verdict"]
    assert "rule: copy" in judge.decide_prompt("Q?", PS[:1], [], judge.ORDERS[0], reason=True)
    assert list(judge.decide_schema(judge.ORDERS[0])["properties"]) == ["verdict"]


def test_think_reaches_only_the_decide_calls():
    seen_think = []

    def ask(prompt, schema, think=False):
        seen_think.append(think)
        return {"passages": [1]} if "passages" in schema["properties"] else {"verdict": "no"}
    judge.judge("Is it a census?", PS, ask=ask, think=True)
    assert seen_think == [False, True, True]                     # FIND without thinking, both DECIDE with it
    
    
    
def test_two_options_yes_no_both_orders():
    ask, seen = fake([{"passages": [1]}, {"verdict": "no"}, {"verdict": "no"}])
    got = judge.judge("Can we say it is a census?", PS, ask=ask, two=True)
    assert got["verdict"] == "no" and got["sure"]
    assert "cannot_tell" not in seen[1] and "cannot_tell" not in seen[2]
    assert seen[1].index("yes ") < seen[1].index("no ") and seen[2].index("no ") < seen[2].index("yes ")