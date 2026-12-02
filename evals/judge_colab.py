"""Judge test (gtke.judge) on made-up Dublin judgement questions. Runs on a GPU (Colab / Kaggle).

Questions: outputs/judge40.json, judge40b.json, judge40c.json, each written by a fresh helper that opened ONLY
the numbered Dublin passages (and earlier batches); file logs checked. Passages: outputs/dublin_passages.json.
All are made from competition files, so they are NOT in git: they come from Drive / a private Kaggle dataset.

History (2 Dec):
  v1  one call, 4 verdicts + passages:                       judge40 22/40 verdicts, 26/30 passages
  v2  one call, verdict + caveat + passages:                  judge40 29/40, 19/30;  judge40b 24/40, 11/30
  v3  call 1 finds 3 passages, calls 2-3 decide from only those (one job per call).
Rules for v3, written before the v3 run:
  - passage hit = at least one labelled passage among call 1's picks (labels yes / no / partly).
  - verdict, strict = on the 30 yes / no / cannot_tell labels, the verdict equals the label.
  - verdict, partly = label partly counts right when the verdict is yes or no (v3 has no caveat box; the
    answer sentence carries the 'but'). Reported apart, never mixed into the strict score.
  - pass mark on judge40c (never seen before the run): strict 21/30 (70%) and passage hit 21/30.
  - judge40 and judge40b were looked at while designing v3: their scores are flattered.
  v3 on judge40c: FIND 25/30 (passed), DECIDE strict 16/30; the two decide calls disagreed on 21 of 40
  (the trace showed qwen flipping with the option order: guessing).
  v3.1 adds two ways to make DECIDE think, compared on judge40c (now a tuning set, flattered):
  reason = qwen writes 'rule' and 'did' boxes before the verdict; think = qwen's thinking mode on.
  Pick the best of plain / reason / think by STRICT, then move on to joining the path (time box, 2 Dec).
  v3.2 adds yesno = DECIDE picks only yes / no ("no" = the rules do not support it).
  Extra rules written before the v3.2 run:
  - yesno: a cannot_tell label counts right when the verdict is "no" (not supported, O10 13 Nov).
  - SURE = right AND the two decide calls agreed. In v3 plain, cannot_tell scored 10/10 mostly because the
    calls disagreed, which is not a real decision; SURE removes that. Pick the style by SURE, then STRICT.
Run:  python evals/judge_colab.py judge40c.json plain reason think yesno
"""
import json
import sys
from collections import Counter

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
from gtke import judge  # noqa: E402

args = sys.argv[1:]
FILE = next((a for a in args if a.endswith(".json")), "judge40c.json")
STYLES = [a for a in args if a in ("plain", "reason", "think", "yesno")] or ["plain"]
ps = json.loads((lab.ROOT / "outputs" / "dublin_passages.json").read_text(encoding="utf-8"))
items = json.loads((lab.ROOT / "outputs" / FILE).read_text(encoding="utf-8"))


def ask(prompt, schema, think=False):                   # same settings as gtke.llm.ask_json, cached on disk
    return lab.as_json(lab.ask(prompt, schema, think=think, num=2500 if think else 300))


def run(style):


    rows = []
    for it in items:
        got = judge.judge(it["q"], ps, facts=it.get("facts", []), ask=ask,
                          reason=style == "reason", think=style == "think", two=style == "yesno")
        picked = [p["n"] for p in got["passages"]]
        hit = bool(set(picked) & set(it["passages"])) if it["verdict"] != "cannot_tell" else None
        if it["verdict"] == "partly":
            ok = got["verdict"] in ("yes", "no")
        elif it["verdict"] == "cannot_tell" and style == "yesno":
            ok = got["verdict"] == "no"
        else:
            ok = got["verdict"] == it["verdict"]
        rows.append((it, got, ok, picked, hit))

    print(f"\n##### file {FILE}, judge version {judge.VERSION}, style {style}")
    print(f"{'label':12}{'right':>8}{'passage hit':>14}")
    for lab_ in ("yes", "no", "cannot_tell", "partly"):
        mine = [r for r in rows if r[0]["verdict"] == lab_]
        hits = [r[4] for r in mine if r[4] is not None]
        print(f"{lab_:12}{sum(r[2] for r in mine):>5}/{len(mine):<2}" + (f"{sum(hits):>11}/{len(hits)}" if hits else ""))
    strict = [r for r in rows if r[0]["verdict"] != "partly"]
    hits = [r[4] for r in rows if r[4] is not None]
    print(f"{'STRICT':12}{sum(r[2] for r in strict):>5}/{len(strict):<2}   (yes / no / cannot_tell only)")
    print(f"{'SURE':12}{sum(r[2] and r[1]['sure'] for r in strict):>5}/{len(strict):<2}   (strict, and the two calls agreed)")
    print(f"{'PASSAGES':12}{sum(hits):>5}/{len(hits):<2}")
    print(f"not sure (the two decide calls disagreed): {sum(not r[1]['sure'] for r in rows)}")
    print("qwen said:", dict(Counter(r[1]["verdict"] for r in rows)))
    print("\nmistakes:")
    for it, got, ok, picked, hit in rows:
        if not ok or hit is False:
            print(f"  want {it['verdict']:11} got {got['verdict']:11}{'' if got['sure'] else ' (not sure)':11}"
                  f" found {picked} (label {it['passages']}) {it['q']}")


for style in STYLES:
    run(style)
