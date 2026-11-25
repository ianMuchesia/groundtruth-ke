"""Ian's idea (25 Nov): a sorter that can choose several jobs. Each job gets its own score from 0 to 1 and is kept above a line.
Base: MiniLM (Apache 2.0). Examples: 300 from Gemini (orders made by code) and the 220 of 24 Nov. No Test, no Train.
The line is chosen on 60 of the 300, kept out of training, and only there. Ways A, B, C were fixed before any score:
  A  W3, and the sorter decides claims: claim -> the claim, plus W3's other jobs if the sorter also has them
  B  the sorter alone
  C  four votes (S1, S2, S3, sorter): two must agree; a claim needs only the sorter, or two menus

Run on the laptop:  HF_HUB_OFFLINE=1 outputs/setfit_env/bin/python evals/sorter_multi.py
On Colab:           python evals/sorter_multi.py 240:0 both:0 both:1 both:2      (examples:random start; a GPU is used if there is one)
Another base:       BASE=google/embeddinggemma-2 python evals/sorter_multi.py both:0
"""
import json
import os
import random
import sys
import time

import numpy as np
import torch
from datasets import Dataset
from setfit import SetFitModel, Trainer, TrainingArguments

import lab

BASE = os.environ.get("BASE", "sentence-transformers/all-MiniLM-L6-v2")
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
print("base:", BASE, "  on:", DEVICE, flush=True)
JOBS = list(lab.JOBS)
PRE = "task: classification | query: " if "gemma" in BASE else ""      # Gemma wants this before each text
row = lambda jobs: [int(j in jobs) for j in JOBS]
new = json.loads((lab.ROOT / "evals" / "train_gemini300.json").read_text())
old = [dict(question=e["question"], jobs=[e["job"]]) for e in json.loads((lab.ROOT / "evals" / "setfit_examples.json").read_text())]
random.Random(7).shuffle(new)
keep, aside = new[60:], new[:60]


def train(examples, seed):
    t = time.time()
    m = SetFitModel.from_pretrained(BASE, device=DEVICE, multi_target_strategy="one-vs-rest")
    m.model_body.float()                                # Gemma is stored in bfloat16, which a T4 handles badly
    Trainer(model=m, train_dataset=Dataset.from_dict({"text": [PRE + e["question"] for e in examples], "label": [row(e["jobs"]) for e in examples]}),
            args=TrainingArguments(batch_size=int(os.environ.get("BATCH", 16)), num_epochs=1, num_iterations=10, seed=seed, report_to="none",
                                   output_dir=str(lab.ROOT / "outputs" / "setfit_out"), save_strategy="no")).train()
    print(f"   trained on {len(examples)} in {time.time() - t:.0f}s", flush=True)
    return lambda texts: np.asarray(m.predict_proba([PRE + x for x in texts], as_numpy=True))


def choose(p, line):
    got = [JOBS[i] for i in range(len(JOBS)) if p[i] >= line]
    return got or [JOBS[int(np.argmax(p))]]


def exact(P, examples, line):
    return sum(set(choose(p, line)) == set(e["jobs"]) for p, e in zip(P, examples))


def vote(which, n, sorter, saved):
    menus = [{p[0] for p in saved[w][which][n]["parts"]} for w in ("S1", "S2", "S3")]
    out = [j for j in JOBS if sum(j in s for s in menus + [sorter]) >= 2]
    if "true_or_false" in sorter and "true_or_false" not in out:
        out.append("true_or_false")
    return out or sorted(menus[0])


SETS = [s for s in ("train", "practice", "blind") if s != "train" or (lab.ROOT / "data" / "Train.csv").exists()]
ROUNDS = {"100": keep[:100], "240": keep, "both": keep + old}
saved = {w: {s: {r["name"]: r for r in json.loads((lab.ROOT / "outputs" / f"lab_{w}_{s}.json").read_text())}
             for s in SETS} for w in ("S1", "S2", "S3", "W3")}
for r in sys.argv[1:] or ["100:0", "240:0", "both:0", "both:1", "both:2"]:
    name, seed = r.split(":")[0], int(r.split(":")[1])
    examples = ROUNDS[name]
    print(f"\n{name} examples, seed {seed}", flush=True)
    score = train(examples, seed)
    P = score([e["question"] for e in aside])
    lines = {x: exact(P, aside, x) for x in (.2, .3, .4, .5, .6, .7, .8)}
    line = max(lines, key=lambda x: (lines[x], -abs(x - .5)))
    print(f"   the 60 kept aside, all jobs exact, by line: {lines} -> line {line}", flush=True)
    for which in SETS:
        qs = lab.questions(which)
        P = score([q[1] for q in qs])
        ways = {"A": [], "B": [], "C": []}
        c, f = [], []
        for (n, q, must, may), p in zip(qs, P):
            s = choose(p, line)
            w3 = [x[0] for x in saved["W3"][which][n]["parts"]]
            a = ["true_or_false"] + [j for j in w3 if j in s and j != "true_or_false"] if "true_or_false" in s else w3
            (c if "true_or_false" in must else f).append("true_or_false" in s)
            for k, got in (("A", a), ("B", s), ("C", vote(which, n, set(s), saved))):
                got = list(dict.fromkeys(got))
                ways[k].append(dict(name=n, must=must, got=sorted(got), parts=[[j, ""] for j in got], calls=3 if k != "B" else 0, tokens=0,
                                    ok=set(must) <= set(got) <= set(must) | set(may), has_all=set(must) <= set(got),
                                    first_ok=JOBS[int(np.argmax(p))] in must if k == "B" else got[0] in must,
                                    scores={j: round(float(x), 2) for j, x in zip(JOBS, p)}))
        print(f"   {which:9}" + "   ".join(f"{k} {sum(r['ok'] for r in v)}/{len(v)}" for k, v in ways.items())
              + f"   claims found {sum(c)}/{len(c)}   false alarms {sum(f)}/{len(f)}", flush=True)
        for k, v in ways.items():
            tag = f"Q{k}{BASE.split('/')[-1][:5]}{name}s{seed}"
            (lab.ROOT / "outputs" / f"lab_{tag}_{which}.json").write_text(json.dumps(v, indent=1, ensure_ascii=False))
