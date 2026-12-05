"""Day-2 file of the A/B test (4 Dec): the baseline for every question, plus our code facts where plan D has them.

For a question plan D answered with facts (submission_4 log, plan "d"):
  answer   = our fact sentences (numbers written by code)
             + the baseline's sentences that carry no number outside our facts (its Yes / No and reason;
               a baseline sentence with any other number is dropped, so a guessed number never sits next to a
               computed one)
  evidence = our evidence lines first, then the baseline's, at most 5.
Every other question keeps the baseline answer as it is.
Run:  python -m gtke.merge --baseline outputs/baseline.json --plan-d outputs/submission_4 --out outputs/submission_merged.md
"""

import argparse
import json
import re

from gtke.compose import numbers
from gtke.submission import read_test_ids
from gtke.writer import write_submission

SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def _blocks(md):
    out = {}
    for qid, body in re.findall(r"\n## (\S+)\n(.*?)(?=\n## |\Z)", md, re.S):
        ans, _, ev = body.partition("### Evidence")
        out[qid] = {"answer": ans.strip(), "evidence": [l[2:].strip() for l in ev.strip().splitlines() if l.startswith("- ")]}
    return out


def _shorter(text, limit=600):
    """Whole sentences up to about `limit` characters (never cut mid-sentence; at least one sentence)."""
    out = []
    for sent in SENT.split(text):
        if out and len(" ".join(out + [sent])) > limit:
            break
        out.append(sent)
    return " ".join(out)


def merge_one(base, ours, fact_texts):
    facts = [f.split(": ", 1)[-1] for f in fact_texts]
    allowed = set().union(*(numbers(f) for f in facts)) if facts else set()
    keep = [s for s in SENT.split(base["answer"]) if s.strip() and numbers(s) <= allowed]
    fact_part = " ".join(f[0].upper() + f[1:] for f in facts)
    answer = " ".join([fact_part] + keep).strip()
    evidence = [e if len(e) <= 200 else e[:197] + "..." for e in dict.fromkeys(ours["evidence"] + base["evidence"])][:3]
    return {"answer": answer, "evidence": evidence}


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--baseline", default="outputs/baseline.json")
    a.add_argument("--plan-d", default="outputs/submission_4", help="path without .md / .log.json")
    a.add_argument("--test", default="data/Test.csv")
    a.add_argument("--out", default="outputs/submission_merged.md")
    args = a.parse_args(argv)
    base = json.load(open(args.baseline, encoding="utf-8"))
    ours = _blocks(open(args.plan_d + ".md", encoding="utf-8").read())
    log = json.load(open(args.plan_d + ".log.json", encoding="utf-8"))
    preds, merged = {}, 0
    for qid in read_test_ids(args.test):
        b = {"answer": base[qid]["answer"],
             "evidence": [e if len(e) <= 200 else e[:197] + "..." for e in base[qid]["evidence"]][:3]}
        l = log.get(qid, {})
        if l.get("plan") == "d" and l.get("facts"):
            preds[qid] = merge_one(b, ours[qid], l["facts"])
            merged += 1
        else:                                      # baseline only: 2 evidence lines keep the file under the size limit
            preds[qid] = {"answer": _shorter(b["answer"]),
                          "evidence": [e if len(e) <= 150 else e[:147] + "..." for e in b["evidence"]][:2]}
    report, fallback = write_submission(preds, read_test_ids(args.test), args.out)
    print(f"{args.out}: valid {report.ok}; merged with code facts {merged}; fallback lines {len(fallback)}")


if __name__ == "__main__":
    main()
