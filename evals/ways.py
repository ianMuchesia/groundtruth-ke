"""How to pick the WAY to calculate (count, distinct, mean, max, min, range, top_group, other), 30 Nov.
Questions: evals/ways_gemini120.json (written by Gemini, no Dublin, no Test; half avoid the obvious words).
Rules written before the run:
  A  word list: gtke.ask.way(). No answer (None) counts as 'other'. It has no top_group, by design.
  B  MiniLM (all-MiniLM-L6-v2) sentence vectors + logistic regression, 5-fold: each question is judged by a
     model that never saw it. Same folds for every run (seed 0).
  B1 the same vectors, 1 nearest neighbour (closest question in the other folds).
This is Gemini's style only: a second batch from another writer is the real test.
Run:  HF_HUB_OFFLINE=1 outputs/setfit_env/bin/python evals/ways.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gtke import ask  # noqa: E402

FILE = sys.argv[1] if len(sys.argv) > 1 else "ways_gemini120.json"
data = json.loads((ROOT / "evals" / FILE).read_text(encoding="utf-8"))
qs, want = [d["q"] for d in data], [d["way"] for d in data]
labels = sorted(set(want))

got = {"A": [ask.way(q) or "other" for q in qs]}

from sentence_transformers import SentenceTransformer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.model_selection import StratifiedKFold, cross_val_predict  # noqa: E402
from sklearn.neighbors import KNeighborsClassifier  # noqa: E402

vec = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2").encode(qs, normalize_embeddings=True)
folds = StratifiedKFold(5, shuffle=True, random_state=0)
got["B"] = list(cross_val_predict(LogisticRegression(max_iter=2000, C=10), vec, want, cv=folds))
got["B1"] = list(cross_val_predict(KNeighborsClassifier(1, metric="cosine"), vec, want, cv=folds))

print(f"{'way':10}" + "".join(f"{k:>8}" for k in got))
for lab in labels:
    idx = [i for i, w in enumerate(want) if w == lab]
    print(f"{lab:10}" + "".join(f"{sum(got[k][i] == lab for i in idx):>5}/{len(idx):<2}" for k in got))
print(f"{'ALL':10}" + "".join(f"{sum(g == w for g, w in zip(got[k], want)):>5}/{len(want):<2}" for k in got))
for k in got:
    print(f"\n{k} wrong:", Counter(f"{w}->{g}" for g, w in zip(got[k], want) if g != w).most_common(8))
print("\nB mistakes:")
for q, w, g in zip(qs, want, got["B"]):
    if g != w:
        print(f"  want {w:9} got {g:9} {q}")
