"""Can an embedder choose the job from the model's own sentence? No model calls: it uses a saved run.

Run:  .venv/bin/python evals/embed_choice.py
      (or give it a saved run: evals/embed_choice.py outputs/read30_....json)
"""
import json
import sys

from sentence_transformers import SentenceTransformer

from read_30 import JOBS, PROMPTS, ROOT

path = sys.argv[1] if len(sys.argv) > 1 else sorted((ROOT / "outputs").glob("read30_practice_*.json"))[-1]
run = json.loads(open(path, encoding="utf-8").read())

# One card for each job: the same words the model saw on its menu.
menu = PROMPTS["do"].splitlines()
cards = [next(line for line in menu if line.startswith(job + " ")).split(None, 1)[1] for job in JOBS]

print(f"Reading {path}\nLoading EmbeddingGemma...")
embedder = SentenceTransformer("google/embeddinggemma-2", device="cpu")


def vectors(texts):
    return embedder.encode(texts, prompt_name="STS", normalize_embeddings=True)


card_vectors = vectors(cards)
model_right = embedder_right = total = 0
for r in run["results"]:
    kind, _, sentence = r["kind"].partition(" | ")
    if kind != "tell_me":
        continue
    closeness = card_vectors @ vectors([sentence])[0]
    order = sorted(range(len(JOBS)), key=lambda i: -closeness[i])
    first, second = order[0], order[1]
    total += 1
    model_right += r["said"] == r["right"]
    embedder_right += JOBS[first] == r["right"]
    print(f"\n{r['name']}  {sentence}")
    print(f"     wanted {r['right']}   model: {r['said']}   embedder: {JOBS[first]} {closeness[first]:.2f}"
          f" (then {JOBS[second]} {closeness[second]:.2f})   {'OK' if JOBS[first] == r['right'] else 'WRONG'}")

print(f"\nOn the same {total} sentences:  model {model_right}/{total}   embedder {embedder_right}/{total}")
