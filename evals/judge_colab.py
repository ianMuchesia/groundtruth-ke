"""Piece 3 (2 Dec): qwen as the judge for judgement parts (gtke.judge, W3 = 3 calls), on 40 made-up Dublin questions.

Questions: outputs/judge40.json, written by a fresh helper that opened ONLY the numbered Dublin passages
(no Test questions; its file log is checked). Passages: outputs/dublin_passages.json (gtke.passages on the card).
Both are made from competition files, so they are NOT in git: they come from Drive (see evals/README.md).
Rules written before the run:
  - verdict right = qwen's 2-of-3 verdict equals the label. Baseline: always one verdict = 10/40.
  - passage hit (yes / no / partly only) = at least one labelled passage among the cited ones.
  - pass mark: 28/40 (70%) verdicts AND passage hit on 70% of the 30 that have passages.
Colab:  python evals/judge_colab.py
"""
import json
import sys
from collections import Counter

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
from gtke import judge  # noqa: E402

ps = json.loads((lab.ROOT / "outputs" / "dublin_passages.json").read_text(encoding="utf-8"))
items = json.loads((lab.ROOT / "outputs" / "judge40.json").read_text(encoding="utf-8"))


def ask(prompt, schema):
    return lab.as_json(lab.ask(prompt, schema))          # same settings as gtke.llm, cached on disk


rows = []
for it in items:
    got = judge.judge(it["q"], ps, facts=it.get("facts", []), ask=ask)
    cited = [p["n"] for p in got["passages"]]
    hit = bool(set(cited) & set(it["passages"])) if it["verdict"] != "cannot_tell" else None
    rows.append((it, got["verdict"], got["sure"], cited, hit))

print(f"{'verdict':12}{'right':>8}{'passage hit':>14}")
for v in judge.VERDICTS:
    mine = [r for r in rows if r[0]["verdict"] == v]
    hits = [r[4] for r in mine if r[4] is not None]
    print(f"{v:12}{sum(r[1] == v for r in mine):>5}/{len(mine):<2}" + (f"{sum(hits):>11}/{len(hits)}" if hits else ""))
right = sum(r[1] == r[0]["verdict"] for r in rows)
hits = [r[4] for r in rows if r[4] is not None]
print(f"{'ALL':12}{right:>5}/{len(rows):<2}{sum(hits):>11}/{len(hits)}")
print(f"not sure (all 3 votes differ): {sum(not r[2] for r in rows)}")
print("qwen said:", dict(Counter(r[1] for r in rows)))
print("\nmistakes:")
for it, v, sure, cited, hit in rows:
    if v != it["verdict"] or hit is False:
        print(f"  want {it['verdict']:11} got {v:11} cited {cited} (label {it['passages']}) {it['q']}")
