"""Judgement parts (architecture D4): is what the question wants to say supported by the documents?

qwen gets the question, the facts code computed, and the family's numbered passages (gtke.passages).
It returns a verdict and the numbers of 1 to 3 passages. Asked 3 times with the verdicts in a different
order (W3, 3 calls); the verdict 2 of 3 agree on is kept. Code then:
  - drops passage numbers that do not exist (qwen cannot invent a source),
  - puts passages from the question's own Source_IDs first, then guide / metadata lines
    (O4, 17 Nov: cite the listed file for the data, and the guide line for scope or caveat).
"""

from collections import Counter

from gtke import llm
from gtke.passages import numbered

VERDICTS = {
    "yes": "the documents and facts support it",
    "no": "the documents show it is wrong, or outside what the data covers",
    "partly": "true only in part, or only with a caveat that must be said",
    "cannot_tell": "the documents and facts do not say",
}
ORDERS = [("yes", "no", "partly", "cannot_tell"), ("cannot_tell", "partly", "no", "yes"),
          ("no", "yes", "cannot_tell", "partly")]


def _prompt(question, ps, facts, order):
    menu = "\n".join(f"{v:12} {VERDICTS[v]}" for v in order)
    fact_lines = "\n".join(f"- {f}" for f in facts) or "- (none)"
    return (f"Numbered passages from the documents of a dataset:\n{numbered(ps)}\n\n"
            f"Facts computed from the data:\n{fact_lines}\n\n"
            f"Question: {question}\n\n"
            f"Is what the question asks about supported?\n{menu}\n\n"
            "Reply as JSON. verdict: one word from the list above. "
            "passages: the numbers of the 1 to 3 passages your verdict rests on.")


def _schema(order):
    return {"type": "object",
            "properties": {"verdict": {"type": "string", "enum": list(order)},
                           "passages": {"type": "array", "items": {"type": "integer"}}},
            "required": ["verdict", "passages"]}


def judge(question, ps, facts=(), listed=(), ask=None):
    """{'verdict': ..., 'sure': True/False, 'passages': [passage dicts]}.
    listed: the question's Source_IDs, e.g. ['SRC_a9426f7d7b10']. ask: the qwen door; tests pass a fake."""
    ask = ask or llm.ask_json
    valid = {p["n"]: p for p in ps}
    votes = []
    for order in ORDERS:
        reply = ask(_prompt(question, ps, facts, order), _schema(order))
        nums = [n for n in reply.get("passages", []) if isinstance(n, int) and n in valid][:3]
        votes.append((reply.get("verdict"), nums))
    verdict, n_agree = Counter(v for v, _ in votes).most_common(1)[0]
    if n_agree < 2:
        verdict = votes[0][0]
    cited = sorted({n for v, ns in votes if v == verdict for n in ns},
                   key=lambda n: (valid[n]["source"][:16] not in listed, n))
    return {"verdict": verdict, "sure": n_agree >= 2, "passages": [valid[n] for n in cited]}