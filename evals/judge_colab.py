"""Piece 3 (2 Dec): qwen as the judge for judgement parts (gtke.judge, W3 = 3 calls), on 40 made-up Dublin questions.

Questions: outputs/judge40.json, written by a fresh helper that opened ONLY the numbered Dublin passages
(no Test questions; its file log is checked). Passages: outputs/dublin_passages.json (gtke.passages on the card).
Both are made from competition files, so they are NOT in git: they come from Drive (see evals/README.md).
Rules written before the run (v1, 2 Dec: 22/40 verdicts, 26/30 passages):
  - verdict right = qwen's 2-of-3 verdict equals the label. Baseline: always one verdict = 10/40.
  v2 (judge v2: verdicts yes / no / cannot_tell + a caveat box), rules written before the v2 run:
  - label yes, no, cannot_tell: right when the verdict equals it (caveat not scored).
  - label partly: right when the verdict is yes or no AND caveat is true.
  - judge40.json is the set v2 was designed on, so its score is flattered; the final check is a fresh set
    (outputs/judge40b.json, another fresh helper): python evals/judge_colab.py judge40b.json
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
FILE = sys.argv[1] if len(sys.argv) > 1 else "judge40.json"
items = json.loads((lab.ROOT / "outputs" / FILE).read_text(encoding="utf-8"))
LABELS = ("yes", "no", "partly", "cannot_tell")


def right(label, got):
    if label == "partly":
        return got["verdict"] in ("yes", "no") and got["caveat"]
    return got["verdict"] == label


def ask(prompt, schema):
    return lab.as_json(lab.ask(prompt, schema))          # same settings as gtke.llm, cached on disk


rows = []
for it in items:
    got = judge.judge(it["q"], ps, facts=it.get("facts", []), ask=ask)
    cited = [p["n"] for p in got["passages"]]
    hit = bool(set(cited) & set(it["passages"])) if it["verdict"] != "cannot_tell" else None
    rows.append((it, got, right(it["verdict"], got), cited, hit))

print(f"{'label':12}{'right':>8}{'passage hit':>14}")
for lab_ in LABELS:
    mine = [r for r in rows if r[0]["verdict"] == lab_]
    hits = [r[4] for r in mine if r[4] is not None]
    print(f"{lab_:12}{sum(r[2] for r in mine):>5}/{len(mine):<2}" + (f"{sum(hits):>11}/{len(hits)}" if hits else ""))
hits = [r[4] for r in rows if r[4] is not None]
print(f"{'ALL':12}{sum(r[2] for r in rows):>5}/{len(rows):<2}{sum(hits):>11}/{len(hits)}")
print(f"not sure: {sum(not r[1]['sure'] for r in rows)}")
print("qwen said:", dict(Counter((r[1]["verdict"], r[1]["caveat"]) for r in rows)))
print("\nmistakes:")
for it, got, ok, cited, hit in rows:
    if not ok or hit is False:
        said = got["verdict"] + (" +caveat" if got["caveat"] else "")
        print(f"  want {it['verdict']:11} got {said:19} cited {cited} (label {it['passages']}) {it['q']}")
