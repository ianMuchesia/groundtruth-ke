"""Ian's idea (2 Dec, night): rules are of two kinds. STATEMENTS say what the data is ("not a census of living
trees"); INSTRUCTIONS say what to do ("average only records with a band"). NLI fits statements only.
Hybrid DECIDE, rules fixed BEFORE the run:
  1. FIND as gtke.judge (cached).
  2. Each found rule is tagged by code (spaCy grammar, 0 qwen calls; a qwen call per rule would be charged in
     full to every question, O9): metadata 'field: value' = statement; a sentence whose main verb is a bare
     command with no subject ("Calculate before rounding.") = instruction; else statement. Known misses on
     Dublin: Count / Average / Report / Attribute read as nouns (about 5 of 46 text rules).
  3. If at least one found rule is a statement: qwen's rewrite (cached, from judge_nli.py) is scored by the
     NLI cross-encoder against the STATEMENT rules only. If max(E, C) >= 0.8 (strong; NLI is overconfident,
     so higher than 0.5): C > E -> no, else yes.
  4. Otherwise: the calibrated logprob verdict (gtke.judge_lp, cached).
Reported against logprob alone on the same questions: STRICT, and how many questions NLI changed (right / wrong).
Colab: pip has spaCy; first run  python -m spacy download en_core_web_sm
Run:   python evals/judge_hybrid.py judge40c.json judge40b.json judge40.json
"""
import json
import sys

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
import spacy  # noqa: E402
from sentence_transformers import CrossEncoder  # noqa: E402

from gtke import judge_lp  # noqa: E402

FILES = [a for a in sys.argv[1:] if a.endswith(".json")] or ["judge40c.json"]
STRONG = 0.8
ps = json.loads((lab.ROOT / "outputs" / "dublin_passages.json").read_text(encoding="utf-8"))
nlp = spacy.load("en_core_web_sm")
nli = CrossEncoder("cross-encoder/nli-deberta-v3-base")
COL = {v.lower(): k for k, v in nli.model.config.id2label.items()}
CLAIM_SCHEMA = {"type": "object", "properties": {"claim": {"type": "string"}, "opposite": {"type": "string"}},
                "required": ["claim", "opposite"]}


def kind(p):
    if p["source"].endswith(".json"):
        return "statement"
    d = nlp(p["text"])
    root = next(t for t in d if t.dep_ == "ROOT")
    has_subj = any(c.dep_ in ("nsubj", "nsubjpass", "expl") for c in root.children)
    if (root.tag_ == "VB" and not has_subj) or (d[0].tag_ == "VB" and d[0].dep_ == "ROOT"):
        return "instruction"
    return "statement"


KIND = {p["n"]: kind(p) for p in ps}


def claim(q, facts):                   # word for word the judge_nli.py prompt, so it comes from the cache
    fact_lines = "\n".join(f"- {f}" for f in facts) or "- (none)"
    prompt = (f"Question: {q}\n\nFacts computed from the data:\n{fact_lines}\n\n"
              "Rewrite what the question asks as ONE plain statement that could be true or false.\n"
              "Do not answer it. Do not add anything that is not in the question or the facts.\n"
              "Example: 'We removed X too, that matches the rule, right?' -> claim: 'Removing X matches the rule.'"
              " opposite: 'Removing X does not match the rule.'\n"
              "Reply as JSON. claim: the statement. opposite: the same statement made untrue.")
    return lab.as_json(lab.ask(prompt, CLAIM_SCHEMA)).get("claim", q)


def ask(prompt, schema):
    return lab.as_json(lab.ask(prompt, schema))


def top(prompt):
    r = lab.ask(prompt, num=1, top=20)
    return [(t["token"], t["logprob"]) for t in (r.get("logprobs") or [{}])[0].get("top_logprobs", [])]


def right(label, verdict):
    return verdict in ("yes", "no") if label == "partly" else verdict == label


print("rule kinds on Dublin:", {k: list(KIND.values()).count(k) for k in ("statement", "instruction")})
for FILE in FILES:
    items = json.loads((lab.ROOT / "outputs" / FILE).read_text(encoding="utf-8"))
    rows = []
    for it in items:
        facts = it.get("facts", [])
        lp = judge_lp.judge_lp(it["q"], ps, facts=facts, ask=ask, top=top)
        stmts = [p for p in lp["passages"] if KIND[p["n"]] == "statement"]
        verdict, used = lp["verdict"], "logprob"
        if stmts:
            c = claim(it["q"], facts)
            probs = nli.predict([(p["text"], c) for p in stmts], apply_softmax=True)
            e = float(max(r[COL["entailment"]] for r in probs))
            k = float(max(r[COL["contradiction"]] for r in probs))
            if max(e, k) >= STRONG:
                verdict, used = ("no" if k > e else "yes"), "nli"
        rows.append((it, lp["verdict"], verdict, used))

    strict = [r for r in rows if r[0]["verdict"] != "partly"]
    changed = [r for r in rows if r[1] != r[2]]
    print(f"\n##### {FILE}")
    print(f"STRICT logprob alone {sum(right(r[0]['verdict'], r[1]) for r in strict):>3}/30")
    print(f"STRICT hybrid        {sum(right(r[0]['verdict'], r[2]) for r in strict):>3}/30")
    print(f"NLI used on {sum(r[3] == 'nli' for r in rows)}/40; it changed {len(changed)} verdicts: "
          f"{sum(right(r[0]['verdict'], r[2]) for r in changed)} now right, "
          f"{sum(right(r[0]['verdict'], r[1]) for r in changed)} were right before")
    for it, before, after, _ in changed:
        print(f"  want {it['verdict']:11} logprob {before:11} -> hybrid {after:11} | {it['q'][:90]}")
