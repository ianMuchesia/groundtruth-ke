"""SetFit (MiniLM, 220 blind examples, same settings as setfit_try.py) as the claim finder on top of qwen's answer.
F3: claim -> added to the other jobs; no claim -> claim taken out.   F4: claim -> only the claim; else qwen as it was.
F6: claim -> only the claim, unless qwen already listed it (then qwen stays). Thought of AFTER seeing M4 break B28.

Laptop:  HF_HUB_OFFLINE=1 outputs/setfit_env/bin/python evals/setfit_claims.py
Colab:   BASE=google/embeddinggemma-2 SEED=0 python evals/setfit_claims.py
"""
import json
import os

import torch
from datasets import Dataset
from setfit import SetFitModel, Trainer, TrainingArguments

import lab

BASE, SEED = os.environ.get("BASE", "sentence-transformers/all-MiniLM-L6-v2"), int(os.environ.get("SEED", 0))
PRE = "task: classification | query: " if "gemma" in BASE else ""
TAG = "" if "MiniLM" in BASE and SEED == 0 else f"{BASE.split('/')[-1][:5]}s{SEED}"
SETS = [x for x in ("train", "practice", "blind") if x != "train" or (lab.ROOT / "data" / "Train.csv").exists()]
ex = json.loads((lab.ROOT / "evals" / "setfit_examples.json").read_text())
model = SetFitModel.from_pretrained(BASE, device="cuda" if torch.cuda.is_available() else "cpu")
model.model_body.float()
print("base:", BASE, "  on:", model.model_body.device, "  seed", SEED, flush=True)
Trainer(model=model, train_dataset=Dataset.from_dict({"text": [PRE + e["question"] for e in ex], "label": [e["job"] for e in ex]}),
        args=TrainingArguments(batch_size=int(os.environ.get("BATCH", 16)), num_epochs=1, num_iterations=10, seed=SEED, report_to="none",
                               output_dir=str(lab.ROOT / "outputs" / "setfit_out"), save_strategy="no")).train()
said = {}
for which in SETS:
    qs = lab.questions(which)
    said[which] = dict(zip([q[0] for q in qs], [str(x) for x in model.predict([PRE + q[1] for q in qs])]))
(lab.ROOT / "outputs" / f"setfit_said{TAG}.json").write_text(json.dumps(said, indent=1))

for which in SETS:
    qs = lab.questions(which)
    print(f"the label alone, {which}: main job right {sum(said[which][q[0]] in q[2] for q in qs)}/{len(qs)}")
for base in ("W3", "S1"):
    for rule in ("F3", "F4", "F6"):
        for which in said:
            b = {r["name"]: r for r in json.loads((lab.ROOT / "outputs" / f"lab_{base}_{which}.json").read_text())}
            rows = []
            for n, q, must, may in lab.questions(which):
                parts = b[n]["parts"]
                others = [p for p in parts if p[0] != "true_or_false"]
                claim, qwen_too = said[which][n] == "true_or_false", len(others) < len(parts)
                if rule == "F3":
                    parts = others + [["true_or_false", "found"]] if claim else others or parts
                elif claim and not (rule == "F6" and qwen_too):
                    parts = [["true_or_false", "found"]]
                got = {p[0] for p in parts}
                rows.append(dict(name=n, must=must, got=sorted(got), parts=parts, claim=claim, calls=b[n]["calls"], tokens=0,
                                 ok=set(must) <= got <= set(must) | set(may), has_all=set(must) <= got, first_ok=parts[0][0] in must))
            c = [r["claim"] for r in rows if "true_or_false" in r["must"]]
            f = [r["claim"] for r in rows if "true_or_false" not in r["must"]]
            print(f"=== {rule}on{base} {which}: exact {sum(r['ok'] for r in rows)}/{len(rows)}   claims found {sum(c)}/{len(c)}"
                  f"   false alarms {sum(f)}/{len(f)}", flush=True)
            (lab.ROOT / "outputs" / f"lab_{rule}on{base}{TAG}_{which}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
