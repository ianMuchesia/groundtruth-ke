"""Which column to calculate on (3 Dec): qwen's closed-menu choice vs two rerankers, on 40 made-up Dublin questions.

Questions: outputs/columns40.json, written by a fresh helper that opened only the Dublin card (no Test questions;
file log checked). Each has the right "file:column". Rules fixed before the run:
  - The menu is built exactly like gtke.run: the files the finder's conditions point to (else all data files);
    for mean / max / min / range only columns that hold numbers or bands (gtke.run.numeric).
  - qwen: gtke.run.choose_column (1 call, JSON enum). Rerankers (0 calls): score each pair
    (question, "column: description") and take the highest.
  - Score: right file:column. Reported apart for number ways and group ways. Also: how often the right
    column was even in the menu (if not, nobody can get it).
Needs the Dublin data files: set GTKE_SOURCES to a folder with them (see evals/README.md).
Run:  GTKE_SOURCES=/content/dublin_sources python evals/column_colab.py
"""
import json
import sys

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
from sentence_transformers import CrossEncoder  # noqa: E402

from gtke import cards, finder, run  # noqa: E402

card = cards.load("dublin-tree-inventories")
items = json.loads((lab.ROOT / "outputs" / "columns40.json").read_text(encoding="utf-8"))
RERANKERS = {"ms-marco-MiniLM": CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2"),
             "bge-reranker-base": CrossEncoder("BAAI/bge-reranker-base")}


def menu(q, way):
    by_file = {}
    for c in finder.conditions(q, card):
        by_file.setdefault(c["file"], []).append(c)
    files = list(by_file) or [f for f, i in card["files"].items() if i.get("columns")]
    number = way not in ("distinct", "top_group")
    return files, {f"{f}:{c}": d for f in files for c, d in card["files"][f].get("columns", {}).items()
                   if not number or run.numeric(card, f, c)}


def qwen_pick(q, way, files):
    guard = run.Guard(lambda p, s, **kw: lab.as_json(lab.ask(p, s)), lambda p: [])
    number = way not in ("distinct", "top_group")
    f, c = run.choose_column(q, card, files, guard, "numbers" if number else "values",
                             keep=(lambda f, c: run.numeric(card, f, c)) if number else None)
    return f"{f}:{c}"


rows = []
for it in items:
    files, options = menu(it["q"], it["way"])
    got = {"qwen": qwen_pick(it["q"], it["way"], files) if options else None}
    for name, model in RERANKERS.items():
        keys = list(options)
        scores = model.predict([(it["q"], f"{k.split(':', 1)[1]}: {options[k]}") for k in keys]) if keys else []
        got[name] = keys[int(max(range(len(keys)), key=lambda i: scores[i]))] if keys else None
    rows.append((it, it["column"] in options, got))

methods = ["qwen"] + list(RERANKERS)
for name, pick in (("number ways", lambda w: w not in ("distinct", "top_group")),
                   ("group ways", lambda w: w in ("distinct", "top_group")), ("ALL", lambda w: True)):
    mine = [r for r in rows if pick(r[0]["way"])]
    print(f"{name:12} in menu {sum(r[1] for r in mine):>2}/{len(mine):<2}  " +
          "  ".join(f"{m} {sum(r[2][m] == r[0]['column'] for r in mine):>2}/{len(mine)}" for m in methods))
print("\nmistakes:")
for it, inmenu, got in rows:
    wrong = [m for m in methods if got[m] != it["column"]]
    if wrong:
        print(f"  want {it['column']:24} " + " ".join(f"{m}={got[m]}" for m in wrong) +
              ("" if inmenu else "  [NOT IN MENU]") + f" | {it['q'][:80]}")
