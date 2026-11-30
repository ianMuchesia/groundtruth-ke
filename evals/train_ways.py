"""Train the way picker (DL-006) on Colab: SetFit on MiniLM, with BOTH batches of made-up questions
(ways_gemini120.json + ways_chatgpt120.json = 232; no Dublin, no Test). Same settings as ways_colab.py.

Saves outputs/models/ways_setfit/: the trained MiniLM body + model_head.pkl (scikit-learn).
At run time gtke.ask loads it with sentence-transformers + joblib only; setfit is needed just here.
The end of this script reloads the model THAT way and checks it gives the same answers.

Colab:  !pip -q install setfit==1.2.0 scikit-learn==1.9.1     (same scikit-learn as the laptop, so the head loads)
        !python evals/train_ways.py
"""
import json
from pathlib import Path

import joblib
import torch
from datasets import Dataset
from sentence_transformers import SentenceTransformer
from setfit import SetFitModel, Trainer, TrainingArguments

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "models" / "ways_setfit"
rows = []
for name in ("ways_gemini120.json", "ways_chatgpt120.json"):
    rows += json.loads((ROOT / "evals" / name).read_text(encoding="utf-8"))
qs, want = [r["q"] for r in rows], [r["way"] for r in rows]
print(f"{len(qs)} questions")

model = SetFitModel.from_pretrained("sentence-transformers/all-MiniLM-L6-v2",
                                    device="cuda" if torch.cuda.is_available() else "cpu")
Trainer(model=model, train_dataset=Dataset.from_dict({"text": qs, "label": want}),
        args=TrainingArguments(batch_size=16, num_epochs=1, num_iterations=10, seed=0, report_to="none",
                               output_dir=str(ROOT / "outputs" / "setfit_out"), save_strategy="no")).train()
model.save_pretrained(str(OUT))

said = [str(p) for p in model.predict(qs)]
body, head = SentenceTransformer(str(OUT), device="cpu"), joblib.load(OUT / "model_head.pkl")
again = [str(p) for p in head.predict(body.encode(qs))]
print(f"right on its own training questions: {sum(s == w for s, w in zip(said, want))}/{len(qs)} (not a test, a sanity check)")
print(f"reloaded like gtke does, same answers: {sum(s == a for s, a in zip(said, again))}/{len(qs)}")
print(f"saved to {OUT}")
