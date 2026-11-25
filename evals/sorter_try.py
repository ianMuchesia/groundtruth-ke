"""The downloaded sorter (deberta-v3-base-zeroshot-v2.0-c, MIT, 0.37 GB): can it choose the job, or spot a claim?
It is not trained by us. The sentences and the 0.5 line were fixed before any score was seen.

Run:  outputs/setfit_env/bin/python evals/sorter_try.py
"""
import json
import os
import time

os.environ["HF_HUB_OFFLINE"] = "1"
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

import lab

NAME = "MoritzLaurer/deberta-v3-base-zeroshot-v2.0-c"
SAYS = {
    "look_up": "The person wants something that is already written in the file.",
    "count": "The person wants to know how many rows fit.",
    "repeats": "The person wants anything that appears more than once.",
    "missing": "The person wants what is in one list but not in the other.",
    "days": "The person wants to know how many days are between two dates.",
    "area": "The person wants to know how big a place is.",
    "distance": "The person wants to know how far apart two places are.",
    "add": "The person wants numbers added up.",
    "compare": "The person wants the gap between two numbers, as an amount or a percent.",
    "divide": "The person wants to know how much there is for each one.",
    "true_or_false": "The person wants to know if something is true, right, fair or safe to say.",
}
tok = AutoTokenizer.from_pretrained(NAME)
net = AutoModelForSequenceClassification.from_pretrained(NAME, dtype=torch.float32).eval()


def scores(text):
    with torch.no_grad():
        out = net(**tok([text] * len(SAYS), list(SAYS.values()), return_tensors="pt", padding=True, truncation=True)).logits
    yes = out.softmax(-1)[:, net.config.label2id["entailment"]].tolist()
    return dict(zip(SAYS, yes))


def model_parts(way, which):
    f = lab.ROOT / "outputs" / f"lab_{way}_{which}.json"
    return {r["name"]: r["parts"] for r in json.loads(f.read_text())}


def best(q, s, parts):                    # the one highest job
    return [(max(s, key=s.get), "highest")]


def over_half(q, s, parts):               # every job above 0.5, or the highest if none is
    return [(j, "over half") for j in s if s[j] > 0.5] or best(q, s, parts)


def fix_claims(q, s, parts):              # qwen's W3 answer, but the sorter decides if it is a claim
    others = [(j, w) for j, w in parts if j != "true_or_false"]
    if s["true_or_false"] > 0.5:
        return others + [("true_or_false", "the sorter said so")]
    return others or parts


def add_claims(q, s, parts):              # qwen's W3 answer, replaced by a claim only when claim is the sorter's highest
    return [("true_or_false", "highest")] if best(q, s, parts)[0][0] == "true_or_false" else parts


def resort(q, s, parts):                  # qwen's own W3 sentences, sorted by the sorter instead of by qwen
    return [(best(q, scores(w), parts)[0][0], w) for _, w in parts]


for name, way in dict(Z1=best, Z2=over_half, Z3=fix_claims, Z4=add_claims, Z5=resort).items():
    for which in ("train", "practice", "blind"):
        t, rows, saved = time.time(), [], model_parts("W3", which)
        for n, q, must, may in lab.questions(which):
            s = scores(q)
            parts = way(q, s, [tuple(p) for p in saved[n]])
            got = {j for j, _ in parts}
            rows.append(dict(name=n, must=must, got=sorted(got), parts=parts, ok=set(must) <= got <= set(must) | set(may),
                             has_all=set(must) <= got, first_ok=bool(parts) and parts[0][0] in must,
                             calls=0 if way in (best, over_half) else 3, tokens=0, claim=round(s["true_or_false"], 3)))
            top = sorted(s, key=s.get, reverse=True)[:3]
            print(f"{name} {n:4}{'ok   ' if rows[-1]['ok'] else 'WRONG'} want {'+'.join(must):22} got {'+'.join(got):22} "
                  + " ".join(f"{j}:{s[j]:.2f}" for j in top), flush=True)
        claims = [r for r in rows if "true_or_false" in r["must"]]
        print(f"=== {name} {which}: exact {sum(r['ok'] for r in rows)}/{len(rows)}   first is right "
              f"{sum(r['first_ok'] for r in rows)}   claims the sorter marks over 0.5: "
              f"{sum(r['claim'] > .5 for r in claims)}/{len(claims)}   false alarms "
              f"{sum(r['claim'] > .5 for r in rows if r not in claims)}/{len(rows) - len(claims)}   {time.time() - t:.0f}s\n", flush=True)
        (lab.ROOT / "outputs" / f"lab_{name}_{which}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
