"""Split a question into the separate things it asks for (3 Dec): EXTRACT, don't judge.

The November test (evals/divide.py) asked qwen "how many things do they want?" and it gave one piece to 56 of 60
messages. Here qwen only COPIES each requested thing word for word, and code keeps only copies that are really in
the question. Questions: outputs/parts40.json, by a fresh helper that opened only the Dublin card (no Test);
each has its gold parts (exact substrings). 10 ask one thing, 15 two, 10 three, 5 four.
Methods, fixed before the run:
  sentences  spaCy cuts sentences; keeps those that ask (end with "?", or the main verb is a bare command with
             no subject, e.g. "Give ..."); each kept sentence is one part. 0 calls.
  extract    qwen copies every separate requested thing from the whole question (1 call).
  both       spaCy sentences first; qwen extracts inside each asking sentence (1 call per asking sentence).
Code keeps a qwen piece only if at least 80% of its words appear in the question (it copied, not invented).
Score (one-to-one matching): a gold part is found when one piece covers at least 60% of its words and no other
gold part already took that piece. recall = gold parts found; extra = pieces that matched no gold part;
exact = questions where every gold part is found and there are no extra pieces.
Run:  python evals/split_colab.py
"""
import json
import re
import sys

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
import spacy  # noqa: E402

nlp = spacy.load("en_core_web_sm")
items = json.loads((lab.ROOT / "outputs" / "parts40.json").read_text(encoding="utf-8"))
PARTS_SCHEMA = {"type": "object", "properties": {"parts": {"type": "array", "items": {"type": "string"}}},
                "required": ["parts"]}
PROMPT = ("Message: {q}\n\n"
          "Copy out, word for word, every separate thing this message asks us to give, find or say.\n"
          "One item per thing. If it asks for two numbers in one phrase (\"both means\", \"the count and its "
          "percentage\"), copy each as its own item. Do not answer. Do not copy background that asks nothing.\n"
          "Reply as JSON. parts: the copied items.")


def words(t):
    return re.findall(r"[a-z0-9]+", t.lower())


def asking_sentences(q):
    out = []
    for s in nlp(q).sents:
        text = s.text.strip()
        root = s.root
        has_subj = any(c.dep_ in ("nsubj", "nsubjpass", "expl") for c in root.children)
        if text.endswith("?") or (root.tag_ == "VB" and not has_subj) or (s[0].tag_ == "VB"):
            out.append(text)
    return out or [q]


def extract(text):
    got = lab.as_json(lab.ask(PROMPT.format(q=text), PARTS_SCHEMA)).get("parts", [])
    qw = set(words(text))
    return [p for p in got if isinstance(p, str) and words(p)
            and sum(w in qw for w in words(p)) >= 0.8 * len(words(p))]


def score(gold, pieces):
    used, found = set(), 0
    for g in gold:
        gw = set(words(g))
        best = max(((len(gw & set(words(p))) / len(gw), i) for i, p in enumerate(pieces) if i not in used),
                   default=(0, None))
        if best[0] >= 0.6:
            used.add(best[1])
            found += 1
    return found, len(pieces) - len(used)


methods = {"sentences": lambda q: (asking_sentences(q), 0),
           "extract": lambda q: (extract(q), 1),
           "both": lambda q: (lambda ss: ([p for s in ss for p in (extract(s) or [s])], len(ss)))(asking_sentences(q))}
res = {m: [] for m in methods}
for it in items:
    for m, f in methods.items():
        pieces, calls = f(it["q"])
        found, extra = score(it["parts"], pieces)
        res[m].append((len(it["parts"]), found, extra, calls, pieces))

print(f"{'method':10} {'recall':>12} {'extra':>6} {'exact':>7} {'calls':>6}   exact by number of parts (1/2/3/4)")
for m, rows in res.items():
    gold = sum(r[0] for r in rows)
    by_n = [sum(r[1] == r[0] and r[2] == 0 for r in rows if r[0] == n) for n in (1, 2, 3, 4)]
    tot_n = [sum(r[0] == n for r in rows) for n in (1, 2, 3, 4)]
    print(f"{m:10} {sum(r[1] for r in rows):>5}/{gold:<6} {sum(r[2] for r in rows):>6} "
          f"{sum(r[1] == r[0] and r[2] == 0 for r in rows):>4}/40 {sum(r[3] for r in rows):>6}   "
          + " ".join(f"{a}/{b}" for a, b in zip(by_n, tot_n)))
print("\nexamples where 'both' is not exact:")
for it, r in zip(items, res["both"]):
    if not (r[1] == r[0] and r[2] == 0):
        print(f"  gold {it['parts']}\n   got {r[4]}")
