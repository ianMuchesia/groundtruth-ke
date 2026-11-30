"""The two stronger ways to pick the WAY to calculate, on GPU (Colab), 30 Nov. Same 120 Gemini questions as ways.py.
Rules written before the run:
  C  qwen3.5:2b, W3: the same 8-way menu in 3 fixed shuffled orders, one word each (JSON enum, temperature 0).
     Keep the way 2 of 3 agree on; if all 3 differ, take the first order's answer.
  D  SetFit (MiniLM fine-tuned, same settings as setfit_claims.py), 5-fold, same folds as ways.py:
     each question is judged by a model trained only on the other 4 folds.
Laptop results to beat (ways.py): A word list 64/120 (only 49 of 90 on the six calculating ways), B frozen MiniLM 59/120.
  X  (added after ways.py) D trained on ALL of ways_gemini120.json, tested on ways_chatgpt120.json: a different writer.
     C needs no training, so it simply runs on both files.
Colab:  python evals/ways_colab.py            (needs ollama serving qwen3.5:2b)
        python evals/ways_colab.py D X        (SetFit only)
"""
import json
import random
import sys
from collections import Counter

import lab

ONLY = sys.argv[1:] or ["C", "D", "X"]


def load(name):
    data = json.loads((lab.ROOT / "evals" / name).read_text(encoding="utf-8"))
    return [d["q"] for d in data], [d["way"] for d in data]


qs, want = load("ways_gemini120.json")
cq, cwant = load("ways_chatgpt120.json")

WAYS = {
    "count": "count the rows that fit",
    "distinct": "list the different values, or say how many different ones there are",
    "mean": "an average, or the typical / usual value",
    "max": "the single biggest, highest, longest or latest one",
    "min": "the single smallest, lowest, shortest or earliest one",
    "range": "the gap between the biggest and the smallest",
    "top_group": "which group (street, area, type...) has the most or the fewest things in it",
    "other": "none of these: yes/no, look up one record, a percent or share, something else",
}
ORDERS = [list(WAYS)] + [random.Random(s).sample(list(WAYS), len(WAYS)) for s in (1, 2)]
got = {}

if "C" in ONLY:
    def one(q, order):
        menu = "\n".join(f"{w:10} {WAYS[w]}" for w in order)
        r = lab.ask(f"How should the answer to this question be calculated from a data file?\n\n{menu}\n\n"
                    f"Question: {q}\n\nReply as JSON. way: one word from the list above.",
                    lab.obj(way={"type": "string", "enum": order}))
        return lab.as_json(r).get("way", "other")

    got["C"] = []
    for q in qs:
        said = [one(q, o) for o in ORDERS]
        top, n = Counter(said).most_common(1)[0]
        got["C"].append(top if n >= 2 else said[0])
    chat = []
    for q in cq:
        said = [one(q, o) for o in ORDERS]
        top, n = Counter(said).most_common(1)[0]
        chat.append(top if n >= 2 else said[0])
    print(f"C on ChatGPT's questions: {sum(g == w for g, w in zip(chat, cwant))}/{len(cwant)}")
    for q, w, g in zip(cq, cwant, chat):
        if g != w:
            print(f"  want {w:9} got {g:9} {q}")

if "D" in ONLY or "X" in ONLY:
    import torch
    from datasets import Dataset
    from setfit import SetFitModel, Trainer, TrainingArguments
    from sklearn.model_selection import StratifiedKFold


def setfit(texts, labels):
    model = SetFitModel.from_pretrained("sentence-transformers/all-MiniLM-L6-v2",
                                        device="cuda" if torch.cuda.is_available() else "cpu")
    Trainer(model=model, train_dataset=Dataset.from_dict({"text": texts, "label": labels}),
            args=TrainingArguments(batch_size=16, num_epochs=1, num_iterations=10, seed=0, report_to="none",
                                   output_dir=str(lab.ROOT / "outputs" / "setfit_out"), save_strategy="no")).train()
    return model


if "X" in ONLY:
    chat = [str(p) for p in setfit(qs, want).predict(cq)]
    print(f"D trained on Gemini, tested on ChatGPT: {sum(g == w for g, w in zip(chat, cwant))}/{len(cwant)}")
    for q, w, g in zip(cq, cwant, chat):
        if g != w:
            print(f"  want {w:9} got {g:9} {q}")

if "D" in ONLY:
    got["D"] = [None] * len(qs)
    for k, (tr, te) in enumerate(StratifiedKFold(5, shuffle=True, random_state=0).split(qs, want)):
        model = setfit([qs[i] for i in tr], [want[i] for i in tr])
        for i, p in zip(te, model.predict([qs[i] for i in te])):
            got["D"][i] = str(p)
        print(f"fold {k + 1}/5 done")

print(f"{'way':10}" + "".join(f"{k:>8}" for k in got))
for lab_ in sorted(WAYS):
    idx = [i for i, w in enumerate(want) if w == lab_]
    print(f"{lab_:10}" + "".join(f"{sum(got[k][i] == lab_ for i in idx):>5}/{len(idx):<2}" for k in got))
print(f"{'ALL':10}" + "".join(f"{sum(g == w for g, w in zip(got[k], want)):>5}/{len(want):<2}" for k in got))
for k in got:
    print(f"\n{k} mistakes:")
    for q, w, g in zip(qs, want, got[k]):
        if g != w:
            print(f"  want {w:9} got {g:9} {q}")
(lab.ROOT / "outputs" / "ways_colab_said.json").write_text(json.dumps(got, indent=1))
