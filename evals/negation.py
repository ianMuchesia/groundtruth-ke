"""Two ways to tell is / is not / unused WITHOUT qwen (30 Nov), on the same 20 made-up questions (evals/conditions20.json).
Rules written before the run:
  B  NegEx-style code (Chapman et al. 2001): a negation word up to 5 words before the value, or 'aside'/'excluded'
     up to 3 words after it, in the same part of the sentence ('but', ';', '?' and '.' end the reach). Else 'is'.
     It cannot see 'unused'.
  C  the downloaded fact-check sorter (deberta-v3-base-zeroshot-v2.0-c, MIT), premise = the question:
     h1 "The person wants to leave out the ones where {col} is {val}."  h2 "The person asks about {col} {val}."
     h1 above 0.5 -> is not; else h2 above 0.5 -> is; else unused.
Run:  outputs/setfit_env/bin/python evals/negation.py
"""
import json
import os
import re

os.environ["HF_HUB_OFFLINE"] = "1"
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = json.load(open(os.path.join(ROOT, "evals", "conditions20.json")))
BEFORE = ["not", "no", "without", "except", "excluding", "other than", "apart from", "besides", "aside from", "never",
          "leaving", "ignoring", "not counting", "but not", "minus", "leave out"]
AFTER = ["aside", "excluded", "left out"]
STOP = re.compile(r"\bbut\b(?! not)|[;?.]")


def negex(q, val):
    low = q.lower()
    i = low.find(val.lower())
    if i < 0:
        return "is"
    before = STOP.split(low[:i])[-1].split()[-5:]
    after = STOP.split(low[i + len(val):])[0].split()[:3]
    b, a = " ".join(before), " ".join(after)
    if any(re.search(rf"\b{t}\b", b) for t in BEFORE) or any(re.search(rf"\b{t}\b", a) for t in AFTER):
        return "is not"
    return "is"


NAME = "MoritzLaurer/deberta-v3-base-zeroshot-v2.0-c"
tok = AutoTokenizer.from_pretrained(NAME)
net = AutoModelForSequenceClassification.from_pretrained(NAME, dtype=torch.float32).eval()
YES = net.config.label2id["entailment"]


def follows(premise, hyp):
    with torch.no_grad():
        return net(**tok(premise, hyp, return_tensors="pt")).logits.softmax(-1)[0, YES].item()


def nli(q, col, val):
    if follows(q, f"The person wants to leave out the ones where {col} is {val}.") > 0.5:
        return "is not"
    return "is" if follows(q, f"The person asks about {col} {val}.") > 0.5 else "unused"


score = {"B": [0, 0, 0, 0], "C": [0, 0, 0, 0]}          # right on plain, plain total, right on 'not' ones, 'not' total
for name, q, found, _ in data["questions"]:
    want = [f[2] for f in found]
    has_not = "is not" in want or "unused" in want
    for k, f in (("B", lambda c, v: negex(q, v)), ("C", lambda c, v: nli(q, c, v))):
        got = [f(c, v) for c, v, _ in found]
        ok = got == want
        score[k][2 if has_not else 0] += ok
        score[k][3 if has_not else 1] += 1
        print(f"{k} {name:4} {'ok   ' if ok else 'WRONG'} want {want} got {got}")
for k, (a, b, c, d) in score.items():
    print(f"=== {k}: plain questions {a}/{b}   questions with not/unused {c}/{d}   all {a + c}/{b + d}")
