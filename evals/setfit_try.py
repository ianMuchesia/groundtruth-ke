"""A small trained classifier (SetFit) on 220 examples written blind by a separate agent.
Run with its own environment:  outputs/setfit_env/bin/python evals/setfit_try.py
"""
import json
import os
import sys
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
import numpy as np
from datasets import Dataset
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict

ROOT = Path(__file__).resolve().parents[1]
BASE = "sentence-transformers/all-MiniLM-L6-v2"          # Apache 2.0, already on the laptop
examples = json.loads((ROOT / "evals" / "setfit_examples.json").read_text())
labels = [x["job"] for x in examples]


def fresh():
    """Single-job questions from the fresh 40 and practice: (question, the model's own sentence, wanted, model's choice)"""
    out = []
    texts = {r[0]: r[1] for r in json.loads((ROOT / "evals" / "blind40.json").read_text())}
    texts.update({r[0]: r[1] for r in json.loads((ROOT / "evals" / "questions30.json").read_text())["practice"]})
    for which in ("practice", "blind"):
        f = ROOT / "outputs" / f"lab_A5_{which}.json"
        for r in json.loads(f.read_text()):
            if len(r["must"]) == 1:
                out.append((texts[r["name"]], r["parts"][0][1], r["must"][0], r["parts"][0][0]))
    return out


test = fresh()
model_right = sum(m == w for _, _, w, m in test)
print(f"{len(test)} one-job questions. The model's own first choice (A5): {model_right}/{len(test)}", flush=True)


def report(name, predict, column):
    said = list(predict([t[column] for t in test]))
    right = sum(s == t[2] for s, t in zip(said, test))
    claims = [(s, t) for s, t in zip(said, test) if t[2] == "true_or_false"]
    wrong_claims = sum(s == "true_or_false" != t[2] for s, t in zip(said, test))
    print(f"{name:52} {right}/{len(test)}   claims found {sum(s == 'true_or_false' for s, _ in claims)}/{len(claims)}"
          f"   false alarms {wrong_claims}", flush=True)


st = SentenceTransformer(BASE, device="cpu")
for column, field in ((0, "question"), (1, "how")):
    x = st.encode([e[field] for e in examples], normalize_embeddings=True)
    lr = LogisticRegression(max_iter=2000, C=10)
    cv = cross_val_predict(lr, x, labels, cv=5)
    print(f"\nTrained on '{field}' (5-fold check on its own examples: {np.mean(cv == np.array(labels)):.0%})", flush=True)
    lr.fit(x, labels)
    report(f"frozen MiniLM + simple classifier, on the {field}", lambda t: lr.predict(st.encode(t, normalize_embeddings=True)), column)

if "--no-setfit" not in sys.argv:
    from setfit import SetFitModel, Trainer, TrainingArguments
    for column, field in ((0, "question"), (1, "how")):
        t0 = time.time()
        try:
            data = Dataset.from_dict({"text": [e[field] for e in examples], "label": labels})
            model = SetFitModel.from_pretrained(BASE, device="cpu")
            Trainer(model=model, train_dataset=data, args=TrainingArguments(
                batch_size=16, num_epochs=1, num_iterations=10, seed=0, report_to="none",
                output_dir=str(ROOT / "outputs" / "setfit_out"), save_strategy="no")).train()
            report(f"SetFit, on the {field} ({time.time() - t0:.0f}s)", lambda t: [str(x) for x in model.predict(t)], column)
        except Exception as e:
            print(f"SetFit on the {field} failed: {type(e).__name__}: {str(e)[:300]}", flush=True)
