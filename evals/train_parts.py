"""Train the "has a judgement part?" classifier for the path (2 Dec, night). SetFit on MiniLM, yes / no.

Examples (no Test, no Train): evals/setfit_examples.json (220; yes = job true_or_false) and
evals/train_gemini300.json (300; yes = true_or_false among its jobs), minus 60 Gemini ones kept aside (seed 0).
Checked on questions it never trained on, rules fixed before the run:
  - aside60: the 60 Gemini questions kept aside (both kinds).
  - blind40: the 40 blind questions of 24 Nov (yes = true_or_false among the right jobs).
  - judge120: outputs/judge40*.json, every one has a judgement part -> should be "yes" (recall).
  - ways232 minus 'other': count / mean / max ... questions, no judgement part -> should be "no" (false alarms).
    ('other' ways questions are left out: some of them are yes/no questions.)
Pass mark: recall >= 90% on judge120, false alarms <= 10% on ways.
Saves outputs/models/parts_setfit/ (MiniLM body + model_head.pkl), loaded at run time like the way picker.
Colab:  !pip -q install setfit==1.2.0 scikit-learn==1.9.1
        !python evals/train_parts.py
"""
import json
import random
from pathlib import Path

import joblib
import torch
from datasets import Dataset
from sentence_transformers import SentenceTransformer
from setfit import SetFitModel, Trainer, TrainingArguments

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "models" / "parts_setfit"
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))

old = [(e["question"], int(e["job"] == "true_or_false")) for e in load("evals/setfit_examples.json")]
gem = [(e["question"], int("true_or_false" in e["jobs"])) for e in load("evals/train_gemini300.json")]
random.Random(0).shuffle(gem)
aside, gem = gem[:60], gem[60:]
train = old + gem
print(f"train {len(train)} ({sum(y for _, y in train)} with a judgement part), aside {len(aside)}")

model = SetFitModel.from_pretrained("sentence-transformers/all-MiniLM-L6-v2",
                                    device="cuda" if torch.cuda.is_available() else "cpu")
Trainer(model=model, train_dataset=Dataset.from_dict({"text": [q for q, _ in train], "label": [y for _, y in train]}),
        args=TrainingArguments(batch_size=16, num_epochs=1, num_iterations=10, seed=0, report_to="none",
                               output_dir=str(ROOT / "outputs" / "setfit_out"), save_strategy="no")).train()
model.save_pretrained(str(OUT))
body, head = SentenceTransformer(str(OUT), device="cpu"), joblib.load(OUT / "model_head.pkl")
said = lambda qs: [int(p) for p in head.predict(body.encode(qs))]


def report(name, pairs):
    got = said([q for q, _ in pairs])
    yes = [g for g, (_, y) in zip(got, pairs) if y == 1]
    no = [g for g, (_, y) in zip(got, pairs) if y == 0]
    print(f"{name:10} judgement found {sum(yes):>3}/{len(yes):<3}  false alarms {sum(no):>3}/{len(no):<3}")
    return [q for g, (q, y) in zip(got, pairs) if g != y]


report("aside60", aside)
report("blind40", [(b[1], int("true_or_false" in b[2])) for b in load("evals/blind40.json")])
judge = []
for f in ("judge40.json", "judge40b.json", "judge40c.json"):
    p = ROOT / "outputs" / f
    if p.exists():
        judge += [(it["q"], 1) for it in json.loads(p.read_text(encoding="utf-8"))]
miss = report("judge120", judge) if judge else []
ways = [(w["q"], 0) for f in ("evals/ways_gemini120.json", "evals/ways_chatgpt120.json") for w in load(f) if w["way"] != "other"]
alarms = report("ways", ways)
print("\njudge questions missed:", *miss[:10], sep="\n  ")
print("\nfalse alarms on calculation questions:", *alarms[:10], sep="\n  ")
print(f"\nsaved to {OUT}")
