"""Judgement parts (architecture D4), version 3 (2 Dec): ONE job per qwen call.

History: v1 (one call: 4 verdicts + passages) 22/40; v2 (one call: verdict + caveat + passages) 24/40 and
passages 11/30 on a fresh set. A 2B model given 86 passages and three jobs at once loses focus. v3, 3 calls:
  call 1  FIND:   all numbered passages + facts + question -> the 3 passages most about it (no verdict).
  call 2  DECIDE: only those passages + facts + question -> yes / no / cannot_tell.
  call 3  DECIDE again, the options in reverse order (catches 'picks the first option').
Code: drops passage numbers that do not exist; if calls 2 and 3 disagree, the verdict is cannot_tell and
not sure; passages from the question's own Source_IDs come first in the evidence (O4, 17 Nov).
"""

from gtke import llm
from gtke.passages import numbered

VERSION = 3
VERDICTS = {
    "yes": "the rules say yes: it is right, allowed or true",
    "no": "the rules say no: it is wrong, not allowed, or outside what the data covers",
    "cannot_tell": "the rules above do not answer it",
}
ORDERS = [("yes", "no", "cannot_tell"), ("cannot_tell", "no", "yes")]
FIND_SCHEMA = {"type": "object", "properties": {"passages": {"type": "array", "items": {"type": "integer"}}},
               "required": ["passages"]}


def _facts(facts):
    return "\n".join(f"- {f}" for f in facts) or "- (none)"


def find_prompt(question, ps, facts):
    return (f"Numbered passages from the documents of a dataset:\n{numbered(ps)}\n\n"
            f"Facts computed from the data:\n{_facts(facts)}\n\n"
            f"Question: {question}\n\n"
            "Which passages are about this question?\n"
            "Reply as JSON. passages: the numbers of the 3 passages most about it, most important first.")


def decide_prompt(question, chosen, facts, order):
    menu = "\n".join(f"{v:12} {VERDICTS[v]}" for v in order)
    return (f"Rules from the documents of a dataset:\n{numbered(chosen)}\n\n"
            f"Facts computed from the data:\n{_facts(facts)}\n\n"
            f"Question: {question}\n\n"
            f"Using only the rules above, what is the answer?\n{menu}\n\n"
            "Reply as JSON. verdict: one word from the list above.")


def decide_schema(order):
    return {"type": "object", "properties": {"verdict": {"type": "string", "enum": list(order)}},
            "required": ["verdict"]}


def judge(question, ps, facts=(), listed=(), ask=None):
    """{'verdict': yes/no/cannot_tell, 'sure': bool, 'passages': [passage dicts]}.
    listed: the question's Source_IDs, e.g. ['SRC_a9426f7d7b10']. ask: the qwen door; tests pass a fake."""
    ask = ask or llm.ask_json
    valid = {p["n"]: p for p in ps}
    picked = ask(find_prompt(question, ps, facts), FIND_SCHEMA).get("passages", [])
    nums = list(dict.fromkeys(n for n in picked if isinstance(n, int) and n in valid))[:3]
    if not nums:                                                  # nothing found: no decide calls
        return {"verdict": "cannot_tell", "sure": False, "passages": []}
    chosen = [valid[n] for n in nums]
    said = [ask(decide_prompt(question, chosen, facts, order), decide_schema(order)).get("verdict")
            for order in ORDERS]
    sure = said[0] == said[1] and said[0] in VERDICTS
    cited = sorted(nums, key=lambda n: (valid[n]["source"][:16] not in listed, nums.index(n)))
    return {"verdict": said[0] if sure else "cannot_tell", "sure": sure, "passages": [valid[n] for n in cited]}