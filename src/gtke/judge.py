"""Judgement parts (architecture D4), version 2 (2 Dec).

qwen gets the question, the facts code computed, and the family's numbered passages (gtke.passages).
v1 asked "is it supported?" with 4 verdicts and got 22/40: qwen almost never said 'partly', and it read
"we do X, ok?" questions the wrong way. v2:
  - asks for the ANSWER to the question: yes / no / cannot_tell,
  - 'partly' is a separate box: caveat = true when the answer needs a 'but' that a passage states,
  - a yes / no vote that cites no passage counts half (an answer with no proof is weak).
Asked 3 times, each verdict in each position once (W3, 3 calls). Code then:
  - ignores a broken reply (no verdict), and drops passage numbers that do not exist,
  - puts passages from the question's own Source_IDs first, then guide / metadata lines (O4, 17 Nov).
"""

from collections import defaultdict

from gtke import llm
from gtke.passages import numbered

VERDICTS = {
    "yes": "the passages say yes: it is right, allowed or true",
    "no": "the passages say no: it is wrong, not allowed, or outside what the data covers",
    "cannot_tell": "the passages and facts do not answer it",
}
ORDERS = [("yes", "no", "cannot_tell"), ("cannot_tell", "yes", "no"), ("no", "cannot_tell", "yes")]


def _prompt(question, ps, facts, order):
    menu = "\n".join(f"{v:12} {VERDICTS[v]}" for v in order)
    fact_lines = "\n".join(f"- {f}" for f in facts) or "- (none)"
    return (f"Numbered passages from the documents of a dataset:\n{numbered(ps)}\n\n"
            f"Facts computed from the data:\n{fact_lines}\n\n"
            f"Question: {question}\n\n"
            f"Answer the question the way the passages and facts answer it.\n{menu}\n\n"
            "Reply as JSON.\n"
            "verdict: one word from the list above.\n"
            "caveat: true if the answer needs a 'but' that a passage states (a limit, a condition or a scope note), "
            "else false.\n"
            "passages: the numbers of the 1 to 3 passages that show the answer.")


def _schema(order):
    return {"type": "object",
            "properties": {"verdict": {"type": "string", "enum": list(order)},
                           "caveat": {"type": "boolean"},
                           "passages": {"type": "array", "items": {"type": "integer"}}},
            "required": ["verdict", "caveat", "passages"]}


def judge(question, ps, facts=(), listed=(), ask=None):
    """{'verdict': yes/no/cannot_tell, 'caveat': bool, 'sure': bool, 'passages': [passage dicts]}.
    listed: the question's Source_IDs, e.g. ['SRC_a9426f7d7b10']. ask: the qwen door; tests pass a fake."""
    ask = ask or llm.ask_json
    valid = {p["n"]: p for p in ps}
    votes = []
    for order in ORDERS:
        reply = ask(_prompt(question, ps, facts, order), _schema(order))
        if reply.get("verdict") not in VERDICTS:
            continue                                            # a broken reply is not a vote
        nums = [n for n in reply.get("passages", []) if isinstance(n, int) and n in valid][:3]
        votes.append((reply["verdict"], bool(reply.get("caveat")), nums))
    if not votes:
        return {"verdict": "cannot_tell", "caveat": False, "sure": False, "passages": []}
    weight = defaultdict(float)
    for v, _, nums in votes:
        weight[v] += 1 if (nums or v == "cannot_tell") else 0.5
    has_proof = {v: any(ns for vv, _, ns in votes if vv == v) for v in weight}
    verdict = max(weight, key=lambda v: (weight[v], has_proof[v]))    # a tie goes to the verdict with proof
    mine = [x for x in votes if x[0] == verdict]
    caveat = sum(c for _, c, _ in mine) * 2 > len(mine)
    cited = sorted({n for _, _, ns in mine for n in ns},
                   key=lambda n: (valid[n]["source"][:16] not in listed, n))
    return {"verdict": verdict, "caveat": caveat, "sure": weight[verdict] >= 2, "passages": [valid[n] for n in cited]}