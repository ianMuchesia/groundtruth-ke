"""Which DIRECTION does the question want: high (most, biggest, highest, latest) or low (fewest, smallest, lowest,
earliest)? Needed by top_group (most / fewest); max / min questions are used as extra test material. 30 Nov.
Questions: evals/direction87.json = every max, min and top_group question of ways_gemini120 + ways_chatgpt120
(made up, no Test). max -> high, min -> low, top_group labelled by hand (12 low, 17 high).
Known two-way ones: 'oldest' is high for an age column but low for a date column; the writers differ there.
Rules written before the run:
  C  qwen3.5:2b, 3 calls, keep what 2 of 3 say: options (high, low), (low, high), and (high, low) with other words.
  D  SetFit (MiniLM, same settings as ways_colab.py), cross-writer: trained on Gemini's, tested on ChatGPT's,
     and the other way round, so every question is judged by a model that never saw its writer.
Pass mark (DL-006 follow-up): 90% or more -> pick_direction() goes into gtke.ask.
Colab:  python evals/direction.py          (needs ollama serving qwen3.5:2b and setfit)
"""
import json
from collections import Counter

import lab

rows = json.loads((lab.ROOT / "evals" / "direction87.json").read_text(encoding="utf-8"))
qs, want, writer = [r["q"] for r in rows], [r["side"] for r in rows], [r["writer"] for r in rows]

WORDS = [
    {"high": "the one with the MOST, or the biggest / highest / longest / latest value",
     "low": "the one with the FEWEST, or the smallest / lowest / shortest / earliest value"},
    {"high": "the top one: the largest amount or the greatest value",
     "low": "the bottom one: the smallest amount or the least value"},
]
ASKS = [(("high", "low"), WORDS[0]), (("low", "high"), WORDS[0]), (("high", "low"), WORDS[1])]


def one(q, order, words):
    menu = "\n".join(f"{o:5} {words[o]}" for o in order)
    r = lab.ask(f"A question asks for one end of a list, sorted by size or by how many.\n\n{menu}\n\n"
                f"Question: {q}\n\nWhich end does it want? Reply as JSON. side: one word from the list above.",
                lab.obj(side={"type": "string", "enum": list(order)}))
    return lab.as_json(r).get("side", "high")


got = {"C": []}
for q in qs:
    said = [one(q, o, w) for o, w in ASKS]
    got["C"].append(Counter(said).most_common(1)[0][0])

import torch  # noqa: E402
from datasets import Dataset  # noqa: E402
from setfit import SetFitModel, Trainer, TrainingArguments  # noqa: E402

got["D"] = [None] * len(qs)
for train_on in ("gemini", "chatgpt"):
    tr = [i for i, w in enumerate(writer) if w == train_on]
    te = [i for i, w in enumerate(writer) if w != train_on]
    model = SetFitModel.from_pretrained("sentence-transformers/all-MiniLM-L6-v2",
                                        device="cuda" if torch.cuda.is_available() else "cpu")
    Trainer(model=model, train_dataset=Dataset.from_dict({"text": [qs[i] for i in tr], "label": [want[i] for i in tr]}),
            args=TrainingArguments(batch_size=16, num_epochs=1, num_iterations=10, seed=0, report_to="none",
                                   output_dir=str(lab.ROOT / "outputs" / "setfit_out"), save_strategy="no")).train()
    for i, p in zip(te, model.predict([qs[i] for i in te])):
        got["D"][i] = str(p)

ways = [r["way"] for r in rows]
print(f"{'part':22}" + "".join(f"{k:>9}" for k in got))
for name, idx in [("top_group", [i for i, w in enumerate(ways) if w == "top_group"]),
                  ("max / min", [i for i, w in enumerate(ways) if w != "top_group"]),
                  ("Gemini's", [i for i, w in enumerate(writer) if w == "gemini"]),
                  ("ChatGPT's", [i for i, w in enumerate(writer) if w == "chatgpt"]),
                  ("ALL", list(range(len(qs))))]:
    print(f"{name:22}" + "".join(f"{sum(got[k][i] == want[i] for i in idx):>6}/{len(idx):<2}" for k in got))
for k in got:
    print(f"\n{k} mistakes:")
    for q, w, g, way in zip(qs, want, got[k], ways):
        if g != w:
            print(f"  want {w:4} got {g:4} ({way:9}) {q}")
(lab.ROOT / "outputs" / "direction_said.json").write_text(json.dumps(got, indent=1))
