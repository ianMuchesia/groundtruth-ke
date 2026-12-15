"""DECIDE by log-probability instead of a generated pick (2 Dec, from an Opus review, design #1).

FIND is unchanged (gtke.judge FIND call; cached after judge_colab runs). Then, for each of 3 option orders
(each verdict first once), qwen sees the 3 found rules + facts + question and writes ONE token after
"Answer:". No JSON schema (it would distort the odds). We read top_logprobs of that token and add up the
probability of each label word: yes / no / unclear (= cannot_tell). The 3 orders are averaged.
Calibration (Zhao et al. 2021): the same prompts with the question "N/A" show qwen's built-in lean; it is
measured once per set (averaged over all its questions, so it costs 0 calls at answer time) and divided out.
Rules fixed BEFORE the run:
  verdict = the label with the highest averaged (raw or calibrated) probability.
  sure = that probability >= 0.5.
  order flip rate = share of questions where the 3 orders do not all give the same top label (raw).
  Scoring as judge_colab.py: STRICT on yes / no / cannot_tell labels; partly counts right on yes or no.
Baseline on judge40c: v3.2 reason STRICT 19/30. Sets of 30 have about +-5 questions of noise.
Cost per question at answer time: FIND 1 call + 3 calls of 1 generated token.
Run (ollama serving qwen3.5:2b):  python evals/judge_logprob.py judge40c.json judge40b.json judge40.json
"""
import json
import math
import sys
from collections import Counter

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
from gtke import judge  # noqa: E402
from gtke.passages import numbered  # noqa: E402

FILES = [a for a in sys.argv[1:] if a.endswith(".json")] or ["judge40c.json"]
ps = json.loads((lab.ROOT / "outputs" / "dublin_passages.json").read_text(encoding="utf-8"))
valid = {p["n"]: p for p in ps}
WORDS = {"yes": "the rules say yes: it is right, allowed or true",
         "no": "the rules say no: it is wrong, not allowed, or outside what the data covers",
         "unclear": "the rules above do not answer it"}
ORDERS = [("yes", "no", "unclear"), ("no", "unclear", "yes"), ("unclear", "yes", "no")]
LABELS = ("yes", "no", "cannot_tell")


def found(q, facts):
    r = lab.as_json(lab.ask(judge.find_prompt(q, ps, facts), judge.FIND_SCHEMA))
    return list(dict.fromkeys(n for n in r.get("passages", []) if isinstance(n, int) and n in valid))[:3]


def odds(rules, facts, q, order):
    """{yes, no, cannot_tell: probability} from the first answer token, renormalised over the three."""
    menu = "\n".join(f"{w:8} {WORDS[w]}" for w in order)
    fact_lines = "\n".join(f"- {f}" for f in facts) or "- (none)"
    prompt = (f"Rules from the documents of a dataset:\n{numbered(rules) or '(none)'}\n\n"
              f"Facts computed from the data:\n{fact_lines}\n\nQuestion: {q}\n\n"
              f"Using only the rules above, answer with one word.\n{menu}\n\nAnswer:")
    r = lab.ask(prompt, num=1, top=20)
    got = {"yes": 0.0, "no": 0.0, "cannot_tell": 0.0}
    for t in (r.get("logprobs") or [{}])[0].get("top_logprobs", []):
        w = t["token"].strip().lower()
        key = "yes" if w.startswith("yes") else "no" if w in ("no", "no.") else "cannot_tell" if w.startswith("un") else None
        if key:
            got[key] += math.exp(t["logprob"])
    total = sum(got.values()) or 1.0
    return {k: v / total for k, v in got.items()}


def average(dicts):
    return {k: sum(d[k] for d in dicts) / len(dicts) for k in LABELS}


def top(d):
    return max(LABELS, key=lambda k: d[k])


def right(label, verdict):
    return verdict in ("yes", "no") if label == "partly" else verdict == label


for FILE in FILES:
    items = json.loads((lab.ROOT / "outputs" / FILE).read_text(encoding="utf-8"))
    rows, empty = [], []
    for it in items:
        facts = it.get("facts", [])
        rules = [valid[n] for n in found(it["q"], facts)]
        per_order = [odds(rules, facts, it["q"], o) for o in ORDERS]
        rows.append({"q": it["q"], "label": it["verdict"], "raw": average(per_order),
                     "flip": len({top(d) for d in per_order}) > 1})
        empty.append(average([odds(rules, [], "N/A", o) for o in ORDERS]))
    lean = average(empty)                                            # qwen's built-in lean on this set
    for r in rows:
        c = {k: r["raw"][k] / max(lean[k], 1e-6) for k in LABELS}
        s = sum(c.values())
        r["cal"] = {k: v / s for k, v in c.items()}

    print(f"\n##### {FILE}   built-in lean on 'N/A': " + ", ".join(f"{k} {v:.2f}" for k, v in lean.items()))
    print(f"{'label':12}{'raw':>10}{'calibrated':>14}")
    for lab_ in ("yes", "no", "cannot_tell", "partly"):
        mine = [r for r in rows if r["label"] == lab_]
        print(f"{lab_:12}" + "".join(f"{sum(right(lab_, top(r[k])) for r in mine):>7}/{len(mine):<2}" + "   "
                                     for k in ("raw", "cal")))
    strict = [r for r in rows if r["label"] != "partly"]
    for k in ("raw", "cal"):
        ok = sum(right(r["label"], top(r[k])) for r in strict)
        sure = sum(right(r["label"], top(r[k])) and r[k][top(r[k])] >= 0.5 for r in strict)
        print(f"STRICT {k:4} {ok:>3}/30   SURE (prob >= 0.5) {sure:>3}/30   said: {dict(Counter(top(r[k]) for r in rows))}")
    print(f"order flip rate (raw): {sum(r['flip'] for r in rows)}/{len(rows)}")
    print("\nmistakes (calibrated):")
    for r in rows:
        if not right(r["label"], top(r["cal"])):
            print(f"  want {r['label']:11} got {top(r['cal']):11} " +
                  " ".join(f"{k[:2]} {r['cal'][k]:.2f}" for k in LABELS) + f" | {r['q'][:100]}")
    (lab.ROOT / "outputs" / f"judge_logprob_{FILE}").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
