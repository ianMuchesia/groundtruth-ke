"""Judgement parts (architecture D4), version 3.2 (2 Dec): ONE job per qwen call.

History: v1 (one call: 4 verdicts + passages) 22/40; v2 (one call: verdict + caveat + passages) 24/40 and
passages 11/30 on a fresh set. A 2B model given 86 passages and three jobs at once loses focus.
v3 split the jobs: FIND 25/30 on a fresh set (passed), but DECIDE flipped with the option order (guessing).
v3.1 adds two ways to make DECIDE think first: reason (write the rule and the deed before the verdict)
and think (qwen's thinking mode). v3.2 adds two: only yes / no ("no" = the rules do not support it,
including when they do not say). 3 calls:
  call 1  FIND:   all numbered passages + facts + question -> the 3 passages most about it (no verdict).
  call 2  DECIDE: only those passages + facts + question -> the verdict.
  call 3  DECIDE again, the options in reverse order (catches 'picks the first option').
Code: drops passage numbers that do not exist; if calls 2 and 3 disagree, the verdict is cannot_tell and
not sure; passages from the question's own Source_IDs come first in the evidence (O4, 17 Nov).
"""

from gtke import llm
from gtke.passages import numbered

VERSION = 3.2
VERDICTS = {
    "yes": "the rules say yes: it is right, allowed or true",
    "no": "the rules say no: it is wrong, not allowed, or outside what the data covers",
    "cannot_tell": "the rules above do not answer it",
}
VERDICTS_TWO = {
    "yes": "the rules support it: it is right, allowed or true",
    "no": "the rules do not support it: it is wrong, not allowed, outside the data, or the rules do not say",
}
ORDERS = [("yes", "no", "cannot_tell"), ("cannot_tell", "no", "yes")]
ORDERS_TWO = [("yes", "no"), ("no", "yes")]
FIND_SCHEMA = {"type": "object", "properties": {"passages": {"type": "array", "items": {"type": "integer"}}},
               "required": ["passages"]}
REASON = ("rule: copy the few words of the rule above that matter most (or 'none').\n"
          "did: in a few words, what the question says was done or will be said.\n")


def _facts(facts):
    return "\n".join(f"- {f}" for f in facts) or "- (none)"


def find_prompt(question, ps, facts):
    return (f"Numbered passages from the documents of a dataset:\n{numbered(ps)}\n\n"
            f"Facts computed from the data:\n{_facts(facts)}\n\n"
            f"Question: {question}\n\n"
            "Which passages are about this question?\n"
            "Reply as JSON. passages: the numbers of the 3 passages most about it, most important first.")


def decide_prompt(question, chosen, facts, order, reason=False, two=False):
    words = VERDICTS_TWO if two else VERDICTS
    menu = "\n".join(f"{v:12} {words[v]}" for v in order)
    return (f"Rules from the documents of a dataset:\n{numbered(chosen)}\n\n"
            f"Facts computed from the data:\n{_facts(facts)}\n\n"
            f"Question: {question}\n\n"
            f"Using only the rules above, what is the answer?\n{menu}\n\n"
            "Reply as JSON.\n" + (REASON if reason else "") + "verdict: one word from the list above.")


def decide_schema(order, reason=False):
    props = {"rule": {"type": "string"}, "did": {"type": "string"}} if reason else {}
    props["verdict"] = {"type": "string", "enum": list(order)}          # last, so it comes after the reasoning
    return {"type": "object", "properties": props, "required": list(props)}


def judge(question, ps, facts=(), listed=(), ask=None, reason=False, think=False, two=False):
    """{'verdict': yes/no/cannot_tell, 'sure': bool, 'passages': [passage dicts]}.
    listed: the question's Source_IDs, e.g. ['SRC_a9426f7d7b10'].
    reason: qwen writes the rule and the deed before the verdict (DECIDE calls).
    think: qwen's thinking mode on, for the DECIDE calls only.
    two: DECIDE chooses only yes / no; cannot_tell then only means the two calls disagreed.
    ask: the qwen door (llm.ask_json); tests pass a fake."""
    ask = ask or llm.ask_json
    valid = {p["n"]: p for p in ps}
    picked = ask(find_prompt(question, ps, facts), FIND_SCHEMA).get("passages", [])
    nums = list(dict.fromkeys(n for n in picked if isinstance(n, int) and n in valid))[:3]
    if not nums:                                                  # nothing found: no decide calls
        return {"verdict": "cannot_tell", "sure": False, "passages": []}
    chosen = [valid[n] for n in nums]
    said = [ask(decide_prompt(question, chosen, facts, order, reason, two), decide_schema(order, reason),
                think=think).get("verdict") for order in (ORDERS_TWO if two else ORDERS)]
    sure = said[0] == said[1] and said[0] in (VERDICTS_TWO if two else VERDICTS)
    cited = sorted(nums, key=lambda n: (valid[n]["source"][:16] not in listed, nums.index(n)))
    return {"verdict": said[0] if sure else "cannot_tell", "sure": sure, "passages": [valid[n] for n in cited]}