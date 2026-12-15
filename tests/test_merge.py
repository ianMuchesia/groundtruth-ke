from gtke import merge


def test_code_facts_lead_and_guessed_numbers_are_dropped():
    base = {"answer": "No, the files cannot prove that. There are about 500 trees. The inventory is a historic record.",
            "evidence": ["SRC_000000000002 | Guide.md, line 3 | historic record"]}
    ours = {"answer": "x", "evidence": ["SRC_000000000001 | trees.json, field Street | 412 records"]}
    got = merge.merge_one(base, ours, ["trees.json: 412 records where Street is 'Oak Road'."])
    assert got["answer"] == ("412 records where Street is 'Oak Road'. No, the files cannot prove that. "
                             "The inventory is a historic record.")        # '500' was a guess: dropped
    assert got["evidence"][0].startswith("SRC_000000000001") and len(got["evidence"]) == 2
