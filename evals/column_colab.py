"""Which column to calculate on (3 Dec): qwen vs the mini reranker vs a split, with and without the file hint.

Questions: outputs/columns40.json (seen: the methods below were chosen after looking at its first run) and
outputs/columns40b.json (fresh, by another helper that opened only the card and the first set; DECIDES).
First run on columns40 (3 Dec): qwen 31/40 (numbers 19/20, groups 12/20), ms-marco 27/40 (groups 15/20),
bge-reranker-base 20/40 (dropped).
Methods, fixed before the run on columns40b:
  qwen   gtke.run.choose_column (1 call, closed menu; number ways see only number / band columns)
  mini   cross-encoder/ms-marco-MiniLM-L-6-v2 scores (question, "column: description"), highest wins (0 calls)
  split  number ways -> qwen, group ways (distinct, top_group) -> mini
  +hint  the menu keeps only one file when the question uses words that belong to that file only
         (from the card: file name, owner, date). Same code as gtke.run.file_hint.
Score: right file:column; also how often the right column was in the menu at all.
Run:  GTKE_SOURCES=/content/dublin_sources python evals/column_colab.py columns40b.json columns40.json
"""
import json
import sys
from pathlib import Path

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
from sentence_transformers import CrossEncoder  # noqa: E402

from gtke import cards, finder, run  # noqa: E402

card = cards.load("dublin-tree-inventories")
FILES = [a for a in sys.argv[1:] if a.endswith(".json")] or ["columns40b.json"]
mini = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
GROUP = ("distinct", "top_group")


def hint(q, files):
    if len(files) < 2:
        return files
    marks = {f: set(finder.words(" ".join([Path(f).stem, card["files"][f].get("owner", ""),
                                            card["files"][f].get("date", "")])).split()) for f in files}
    own = {f: {w for w in m if len(w) >= 3 and not any(w in marks[g] for g in files if g != f)} for f, m in marks.items()}
    words = set(finder.words(q).split())
    hit = [f for f in files if words & own[f]]
    return hit if len(hit) == 1 else files


def menu(q, way, use_hint):
    by_file = {}
    for c in finder.conditions(q, card):
        by_file.setdefault(c["file"], []).append(c)
    files = list(by_file) or [f for f, i in card["files"].items() if i.get("columns")]
    if use_hint:
        files = hint(q, files)
    number = way not in GROUP
    return files, {f"{f}:{c}": d for f in files for c, d in card["files"][f].get("columns", {}).items()
                   if not number or run.numeric(card, f, c)}


def by_qwen(q, way, files):
    guard = run.Guard(lambda p, s, **kw: lab.as_json(lab.ask(p, s)), lambda p: [])
    number = way not in GROUP
    f, c = run.choose_column(q, card, files, guard, "numbers" if number else "values",
                             keep=(lambda f, c: run.numeric(card, f, c)) if number else None)
    return f"{f}:{c}"


def by_mini(q, options):
    keys = list(options)
    scores = mini.predict([(q, f"{k.split(':', 1)[1]}: {options[k]}") for k in keys])
    return keys[max(range(len(keys)), key=lambda i: scores[i])]


METHODS = ["qwen", "mini", "split", "qwen+hint", "mini+hint", "split+hint"]
for FILE in FILES:
    items = json.loads((lab.ROOT / "outputs" / FILE).read_text(encoding="utf-8"))
    rows = []
    for it in items:
        got, inmenu = {}, {}
        for use_hint in (False, True):
            tag = "+hint" if use_hint else ""
            files, options = menu(it["q"], it["way"], use_hint)
            inmenu[tag] = it["column"] in options
            q_pick = by_qwen(it["q"], it["way"], files) if options else None
            m_pick = by_mini(it["q"], options) if options else None
            got["qwen" + tag], got["mini" + tag] = q_pick, m_pick
            got["split" + tag] = m_pick if it["way"] in GROUP else q_pick
        rows.append((it, inmenu, got))

    print(f"\n##### {FILE}")
    for name, pick in (("number ways", lambda w: w not in GROUP), ("group ways", lambda w: w in GROUP),
                       ("ALL", lambda w: True)):
        mine = [r for r in rows if pick(r[0]["way"])]
        print(f"{name:12} in menu {sum(r[1]['']  for r in mine):>2} / +hint {sum(r[1]['+hint'] for r in mine):>2} of {len(mine)}")
        print("             " + "  ".join(f"{m} {sum(r[2][m] == r[0]['column'] for r in mine):>2}" for m in METHODS))
    print("\nmistakes of split+hint:")
    for it, inmenu, got in rows:
        if got["split+hint"] != it["column"]:
            print(f"  want {it['column']:24} got {got['split+hint']}" + ("" if inmenu["+hint"] else "  [NOT IN MENU]")
                  + f" | {it['q'][:80]}")
