"""Two new DECIDE designs for the judge (2 Dec, from a ChatGPT review), tested side by side.

The idea: qwen stops judging. It only REWRITES the question as a plain statement (no "...right?"), plus its
opposite (1 call). A non-generative NLI cross-encoder (allowed, 0 budget) scores each found rule against each
statement: entailment / contradiction / neutral. Code turns the scores into the verdict.
  A  statement only:   C >= T and C > E -> no;  E >= T -> yes;  else cannot_tell
  B  statement + opposite:  Ep >= T and Ep > Eo -> yes;  Eo >= T or Cp >= T -> no;  else cannot_tell
  (E, C = highest entailment / contradiction over the rules; p = the statement, o = the opposite)
Rules fixed BEFORE the run: T = 0.5, no tuning. Rules come two ways, both reported:
  gold  = the labelled passages (tests DECIDE alone);  found = gtke.judge FIND call (the real path).
Scoring as judge_colab.py: STRICT on yes / no / cannot_tell labels; partly counts right on yes or no, apart.
NLI model: cross-encoder/nli-deberta-v3-base (Apache 2.0, ~184M parameters, 3 labels).
Baseline to beat on judge40c: judge v3.2 'reason' STRICT 19/30, SURE 18/30 or less.
Run (Colab/Kaggle, ollama serving qwen3.5:2b):  python evals/judge_nli.py judge40c.json judge40b.json judge40.json
"""
import json
import sys
from collections import Counter

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
from gtke import judge  # noqa: E402

T = 0.5
FILES = [a for a in sys.argv[1:] if a.endswith(".json")] or ["judge40c.json"]
ps = json.loads((lab.ROOT / "outputs" / "dublin_passages.json").read_text(encoding="utf-8"))
valid = {p["n"]: p for p in ps}

CLAIM_SCHEMA = {"type": "object", "properties": {"claim": {"type": "string"}, "opposite": {"type": "string"}},
                "required": ["claim", "opposite"]}


def claims(q, facts):
    """1 qwen call: the question as a plain statement, and its opposite. No judging."""
    fact_lines = "\n".join(f"- {f}" for f in facts) or "- (none)"
    prompt = (f"Question: {q}\n\nFacts computed from the data:\n{fact_lines}\n\n"
              "Rewrite what the question asks as ONE plain statement that could be true or false.\n"
              "Do not answer it. Do not add anything that is not in the question or the facts.\n"
              "Example: 'We removed X too, that matches the rule, right?' -> claim: 'Removing X matches the rule.'"
              " opposite: 'Removing X does not match the rule.'\n"
              "Reply as JSON. claim: the statement. opposite: the same statement made untrue.")
    r = lab.as_json(lab.ask(prompt, CLAIM_SCHEMA))
    return r.get("claim", q), r.get("opposite", "")


def found(q, facts):
    """The real path's FIND call (same prompt as gtke.judge, so it comes from the cache after judge_colab runs)."""
    r = lab.as_json(lab.ask(judge.find_prompt(q, ps, facts), judge.FIND_SCHEMA))
    nums = [n for n in r.get("passages", []) if isinstance(n, int) and n in valid]
    return list(dict.fromkeys(nums))[:3]


from sentence_transformers import CrossEncoder  # noqa: E402

nli = CrossEncoder("cross-encoder/nli-deberta-v3-base")
LABEL = {v.lower(): k for k, v in nli.model.config.id2label.items()}       # name -> column


def scores(premises, hypothesis):
    """Highest entailment and contradiction of the hypothesis over the premises (0 if no premises)."""
    if not premises or not hypothesis:
        return 0.0, 0.0
    probs = nli.predict([(p, hypothesis) for p in premises], apply_softmax=True)
    return float(max(r[LABEL["entailment"]] for r in probs)), float(max(r[LABEL["contradiction"]] for r in probs))


def decide_a(ep, cp):
    if cp >= T and cp > ep:
        return "no"
    return "yes" if ep >= T else "cannot_tell"


def decide_b(ep, cp, eo):
    if ep >= T and ep > eo:
        return "yes"
    return "no" if (eo >= T or cp >= T) else "cannot_tell"


def right(label, verdict):
    return verdict in ("yes", "no") if label == "partly" else verdict == label


for FILE in FILES:
    items = json.loads((lab.ROOT / "outputs" / FILE).read_text(encoding="utf-8"))
    rows = []
    for it in items:
        facts = it.get("facts", [])
        claim, opposite = claims(it["q"], facts)
        out = {"q": it["q"], "label": it["verdict"], "claim": claim, "opposite": opposite}
        for src, nums in (("gold", [n for n in it["passages"] if n in valid]), ("found", found(it["q"], facts))):
            prem = [valid[n]["text"] for n in nums]
            ep, cp = scores(prem, claim)
            eo, _ = scores(prem, opposite)
            out[src] = {"nums": nums, "E": round(ep, 3), "C": round(cp, 3), "Eopp": round(eo, 3),
                        "A": decide_a(ep, cp), "B": decide_b(ep, cp, eo)}
        rows.append(out)

    print(f"\n##### {FILE}   (T = {T}; baseline on judge40c: v3.2 reason STRICT 19/30)")
    print(f"{'label':12}" + "".join(f"{k:>12}" for k in ("gold A", "gold B", "found A", "found B")))
    for lab_ in ("yes", "no", "cannot_tell", "partly"):
        mine = [r for r in rows if r["label"] == lab_]
        print(f"{lab_:12}" + "".join(f"{sum(right(lab_, r[s][d]) for r in mine):>9}/{len(mine):<2}"
                                     for s, d in (("gold", "A"), ("gold", "B"), ("found", "A"), ("found", "B"))))
    strict = [r for r in rows if r["label"] != "partly"]
    print(f"{'STRICT':12}" + "".join(f"{sum(right(r['label'], r[s][d]) for r in strict):>9}/{len(strict):<2}"
                                     for s, d in (("gold", "A"), ("gold", "B"), ("found", "A"), ("found", "B"))))
    for s, d in (("found", "A"), ("found", "B")):
        print(f"said ({s} {d}):", dict(Counter(r[s][d] for r in rows)))
    print("\nfirst 8 rewrites (check: same meaning, nothing added, no answer):")
    for r in rows[:8]:
        print(f"  Q: {r['q'][:100]}\n     claim: {r['claim']}\n     opposite: {r['opposite']}")
    print("\nmistakes (found B):")
    for r in rows:
        if not right(r["label"], r["found"]["B"]):
            f = r["found"]
            print(f"  want {r['label']:11} got {f['B']:11} E {f['E']:.2f} C {f['C']:.2f} Eopp {f['Eopp']:.2f} "
                  f"rules {f['nums']} | {r['claim']}")
    (lab.ROOT / "outputs" / f"judge_nli_{FILE}").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
