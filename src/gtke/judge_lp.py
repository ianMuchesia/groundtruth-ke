"""Judgement parts, log-probability version (version 4, night of 2 Dec). Kept beside gtke.judge for now.

FIND is the same as gtke.judge (1 call: the 3 numbered rules most about the question).
DECIDE (3 calls of ONE generated token): qwen sees the 3 rules + facts + question and writes one word after
"Answer:". We read the odds it gave yes / no / unclear, average 3 option orders (each first once), and divide
by LEAN, qwen's built-in lean when the question is empty ("N/A") (calibration, Zhao et al. 2021).
Firm verdict only when its probability is 0.5 or more; otherwise sure = False and the answer should state the
found rule with both halves. Measured (evals/judge_logprob.py): calibrated STRICT 22/30, 18/30, 23/30.
"""

import math

from gtke import judge, llm
from gtke.passages import numbered

VERSION = 4
LABELS = ("yes", "no", "cannot_tell")
WORDS = {"yes": "the rules say yes: it is right, allowed or true",
         "no": "the rules say no: it is wrong, not allowed, or outside what the data covers",
         "unclear": "the rules above do not answer it"}
ORDERS = [("yes", "no", "unclear"), ("no", "unclear", "yes"), ("unclear", "yes", "no")]
# qwen's lean on an empty question, measured on the Dublin documents only (no questions, no answers):
# yes 0.37 / 0.35 / 0.36, no 0.21 / 0.21 / 0.23, unclear 0.42 / 0.44 / 0.41 over three runs. Averaged here.
LEAN = {"yes": 0.36, "no": 0.22, "cannot_tell": 0.42}


def decide_prompt(question, rules, facts, order):
    menu = "\n".join(f"{w:8} {WORDS[w]}" for w in order)
    fact_lines = "\n".join(f"- {f}" for f in facts) or "- (none)"
    return (f"Rules from the documents of a dataset:\n{numbered(rules) or '(none)'}\n\n"
            f"Facts computed from the data:\n{fact_lines}\n\nQuestion: {question}\n\n"
            f"Using only the rules above, answer with one word.\n{menu}\n\nAnswer:")


def odds(tokens):
    """[(token, logprob)] -> {yes, no, cannot_tell: probability}, adding up the spellings of each word."""
    got = {k: 0.0 for k in LABELS}
    for tok, lp in tokens:
        w = tok.strip().lower()
        key = "yes" if w.startswith("yes") else "no" if w in ("no", "no.") else "cannot_tell" if w.startswith("un") else None
        if key:
            got[key] += math.exp(lp)
    total = sum(got.values()) or 1.0
    return {k: v / total for k, v in got.items()}


def judge_lp(question, ps, facts=(), listed=(), ask=None, top=None, lean=LEAN):
    """{'verdict', 'sure', 'probs', 'passages'}. ask: the JSON door for FIND (llm.ask_json);
    top: the one-token door for DECIDE (llm.top_tokens). Tests pass fakes for both."""
    ask, top = ask or llm.ask_json, top or llm.top_tokens
    valid = {p["n"]: p for p in ps}
    picked = ask(judge.find_prompt(question, ps, facts), judge.FIND_SCHEMA).get("passages", [])
    nums = list(dict.fromkeys(n for n in picked if isinstance(n, int) and n in valid))[:3]
    if not nums:
        return {"verdict": "cannot_tell", "sure": False, "probs": None, "passages": []}
    rules = [valid[n] for n in nums]
    per_order = [odds(top(decide_prompt(question, rules, facts, o))) for o in ORDERS]
    raw = {k: sum(d[k] for d in per_order) / len(per_order) for k in LABELS}
    cal = {k: raw[k] / max(lean[k], 1e-6) for k in LABELS}
    s = sum(cal.values()) or 1.0
    probs = {k: v / s for k, v in cal.items()}
    verdict = max(LABELS, key=lambda k: probs[k])
    cited = sorted(nums, key=lambda n: (valid[n]["source"][:16] not in listed, nums.index(n)))
    return {"verdict": verdict, "sure": probs[verdict] >= 0.5, "probs": probs, "passages": [valid[n] for n in cited]}