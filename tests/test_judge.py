from gtke import judge

PS = [{"n": 1, "source": "SRC_000000000001__Guide.md", "where": "line 3", "text": "Not a census of living trees."},
      {"n": 2, "source": "SRC_000000000002__data.json", "where": "field notes", "text": "notes: Historic records."}]


def fake(replies):
    """A fake qwen that gives these replies in turn, and remembers the prompts."""
    seen = []

    def ask(prompt, schema):
        seen.append(prompt)
        return replies[len(seen) - 1]
    return ask, seen


def v(verdict, passages, caveat=False):
    return {"verdict": verdict, "caveat": caveat, "passages": passages}


def test_two_of_three_and_made_up_numbers_are_dropped():
    ask, _ = fake([v("no", [1, 999]), v("no", [1]), v("yes", [2])])
    got = judge.judge("Can we call this a count of living trees?", PS, ask=ask)
    assert got["verdict"] == "no" and got["sure"]
    assert [p["n"] for p in got["passages"]] == [1]          # 999 dropped; [2] came only from the losing vote


def test_a_vote_without_proof_counts_half():
    ask, _ = fake([v("yes", [1]), v("no", []), v("no", [])])   # yes 1, no 0.5 + 0.5: tie, yes has proof
    got = judge.judge("Is a spaces-only street blank?", PS, ask=ask)
    assert got["verdict"] == "yes" and not got["sure"]


def test_caveat_is_the_majority_of_the_winning_votes():
    ask, _ = fake([v("yes", [1], True), v("yes", [2], True), v("no", [1], False)])
    got = judge.judge("Can I call it the trees of Dublin?", PS, ask=ask)
    assert got["verdict"] == "yes" and got["caveat"]


def test_broken_replies_are_not_votes():
    ask, _ = fake([{}, v("no", [1]), {"verdict": None}])
    assert judge.judge("Is it a census?", PS, ask=ask)["verdict"] == "no"
    ask, _ = fake([{}, {}, {}])
    got = judge.judge("Is it a census?", PS, ask=ask)
    assert got["verdict"] == "cannot_tell" and not got["sure"]


def test_listed_source_comes_first():
    ask, _ = fake([v("no", [1, 2])] * 3)
    got = judge.judge("Is it a census?", PS, listed=["SRC_000000000002"], ask=ask)
    assert [p["n"] for p in got["passages"]] == [2, 1]


def test_prompt_has_passages_facts_and_question():
    ask, seen = fake([v("no", [1])] * 3)
    judge.judge("Is it a census?", PS, facts=["DCC.json: 12 rows on Griffith Avenue"], ask=ask)
    assert len(seen) == 3
    assert all("[1] Not a census of living trees." in p and "12 rows on Griffith Avenue" in p
               and "Question: Is it a census?" in p for p in seen)