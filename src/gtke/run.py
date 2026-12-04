"""The runner: one Test row in -> one answer + evidence out. The whole path (3 Dec).

  family (Source_IDs -> card) -> parts (calculate? judge?) -> finder (conditions) -> which column (1 qwen call,
  closed menu of the card's columns) -> calculator -> judge (judge_lp: FIND + 3 one-token calls) -> compose
  (qwen writes, code checks every number) -> evidence by code.
Every qwen call goes through Guard: at most 12 per question (Zindi allows 15), and each call is logged.
A row that fails for any reason gets no prediction: the writer gives it the honest fallback. Never blank.
Run:  python -m gtke.run --family dublin-tree-inventories --out outputs/submission_2.md
"""

import argparse
import csv
import json
import traceback
from decimal import Decimal
import re
from pathlib import Path

from gtke import ask, asks, family, finder, judge_lp, llm, passages
from gtke.facts import evidence as fact_evidence, render
from gtke.compose import compose, fmt
from gtke.record_ops import RecordError, band_stat, count_rows, distinct_values, number_stat, parse_number, top_group
from gtke.submission import read_test_ids
from gtke.writer import FALLBACK, write_submission

MAX_CALLS = 12


class Guard:
    """Counts the qwen calls of ONE question and refuses the 13th (budget rule: our cap 12, Zindi's 15)."""

    def __init__(self, ask_json, top_tokens, limit=MAX_CALLS):
        self.calls, self.log, self.limit = 0, [], limit
        self._ask, self._top = ask_json, top_tokens

    def _tick(self, kind):
        if self.calls >= self.limit:
            raise RuntimeError(f"call cap {self.limit} reached")
        self.calls += 1
        self.log.append(kind)

    def ask(self, prompt, schema, **kw):
        self._tick("json")
        return self._ask(prompt, schema, **kw)

    def top(self, prompt):
        self._tick("one-token")
        return self._top(prompt)

    def choose(self, prompt, field, options):
        form = {"type": "object", "properties": {field: {"type": "string", "enum": list(options)}}, "required": [field]}
        return self.ask(prompt, form)[field]


def numeric(card, file, col):
    """True when the column is a band on the card, or at least half of its different values read as numbers."""
    if col in card.get("bands", {}).get(file, {}):
        return True
    vals = finder.values(card, file, col)[:200]
    good = 0
    for v in vals:
        try:
            parse_number(str(v))
            good += 1
        except RecordError:
            pass
    return bool(vals) and good * 2 >= len(vals)


def choose_column(question, card, files, guard, what, keep=None):
    """'file', 'column' picked by qwen from the card's described columns (1 call; none if only one option).
    keep(file, column) -> bool removes options that cannot work (e.g. text columns for a mean)."""
    options = {f"{f}:{c}": d for f in files for c, d in card["files"][f].get("columns", {}).items()
               if keep is None or keep(f, c)}
    if not options:
        raise ValueError(f"no column fits: {what}")
    if len(options) == 1:
        return next(iter(options)).split(":", 1)
    menu = "\n".join(f"{k}  ({v})" for k, v in options.items())
    got = guard.choose(f"Columns of the data files:\n{menu}\n\nQuestion: {question}\n\n"
                       f"Which ONE column holds the {what} the question asks about?\n"
                       "Reply as JSON. column: one name from the list above.", "column", list(options))
    return got.split(":", 1)


def _fact(fact, claim):
    notes = ("; " + "; ".join(fact.notes)) if fact.notes else ""
    return {"text": f"{fact.records.file}: {claim}{notes}", "evidence": fact.evidence(claim)}
    
    
    
def file_hint(question, card, files):
    """Keep only one file when the question names it: words from the card (file name, owner, date) that belong to
    ONE file only, e.g. DCC / Dublin / city / 2024 vs DLR / Laoghaire / county / 2019. No hint -> all files.
    Measured on 40 made-up Dublin questions: right 30, wrong 0, silent 10."""
    if len(files) < 2:
        return files
    marks = {f: set(finder.words(" ".join([Path(f).stem, card["files"][f].get("owner", ""),
                                            card["files"][f].get("date", "")])).split()) for f in files}
    own = {f: {w for w in m if len(w) >= 3 and not any(w in marks[g] for g in files if g != f)}
           for f, m in marks.items()}
    words = set(finder.words(question).split())
    hit = [f for f in files if words & own[f]]
    return hit if len(hit) == 1 else files


def calculate(question, card, way, guard):
    """The facts for the number part, as [{'text', 'evidence'}]."""
    by_file = {}
    for c in finder.conditions(question, card):
        by_file.setdefault(c["file"], []).append(c)
    data_files = [f for f, info in card["files"].items() if info.get("columns")]
    files = file_hint(question, card, list(by_file) or data_files)
    if way == "count":
        out = []
        for f in files:
            rec, conds = finder._records(f), by_file.get(f, [])
            fact = count_rows(rec, conds)
            if conds:
                total = count_rows(rec, []).value
                share = f" ({fmt(Decimal(fact.value) * 100 / total)}% of all records)" if total else ""
                claim = f"{fmt(fact.value)} records where {fact.where}, out of {fmt(total)} records in total{share}"
            else:
                claim = f"{fmt(fact.value)} records in total"
            out.append(_fact(fact, claim))
        return out
    number_way = way not in ("distinct", "top_group")
    file, col = choose_column(question, card, files, guard, "numbers" if number_way else "values",
                              keep=(lambda f, c: numeric(card, f, c)) if number_way else None)
    rec, conds = finder._records(file), by_file.get(file, [])
    if way == "distinct":
        fact = distinct_values(rec, col, conds)
        listed = f": {', '.join(fact.value)}" if len(fact.value) <= 10 else ""
        return [_fact(fact, f"{len(fact.value)} different {col} values{listed}")]
    if way == "top_group":
        which = "most" if ask.pick_direction(question, guard.choose) == "high" else "fewest"
        fact = top_group(rec, col, which, conds)
        return [_fact(fact, f"{which} rows by {col}: {' and '.join(fact.value['groups'])}, {fmt(fact.value['count'])} rows each")]
    band = card.get("bands", {}).get(file, {}).get(col)
    fact = band_stat(rec, col, way, band["lower_edge"], conds) if band else number_stat(rec, col, way, conds)
    return [_fact(fact, f"{way} of {col} = {fmt(fact.value)}")]


def answer_row(row, card, ask_json=None, top_tokens=None):
    """({'answer', 'evidence'}, log) for one Test row of a family that has a card."""
    guard = Guard(ask_json or llm.ask_json, top_tokens or llm.top_tokens)
    q = row["Question"]
    p = ask.parts(q)
    facts, notes = [], []
    if p["calculate"]:
        try:
            facts = calculate(q, card, p["way"], guard)
        except (RecordError, KeyError, ValueError) as e:
            notes.append(f"calculate failed: {e}")
    judgement = None
    if p["judge"]:
        judgement = judge_lp.judge_lp(q, passages.passages(card), facts=[f["text"] for f in facts],
                                      listed=json.loads(row["Source_IDs"]), ask=guard.ask, top=guard.top)
    question = q + (f"\n(Context: {row['Context']})" if row.get("Context") else "")
    out = compose(question, facts, judgement, guard.ask)
    log = {"parts": p, "facts": [f["text"] for f in facts], "notes": notes, "by": out["by"], "calls": guard.calls,
           "call_log": guard.log, "judge": judgement and {"verdict": judgement["verdict"], "sure": judgement["sure"]}}
    return {"answer": out["answer"], "evidence": out["evidence"]}, log


VERDICT_WORDS = False   # 3 Dec: firm Yes/No off: on real multi-part questions the judge's verdicts were often
                        # wrong (e.g. "Yes" to a silent data change). The answer states the found rules instead.


def judgement_sentence(j):
    """The judgement part, written by code from the judge's verdict and the rule it found (DL-007, DL-009)."""
    if not j or not j["passages"]:
        return "The supplied documents do not establish this."
    rule = " ".join(f"\"{p['text'].rstrip('.')}.\"" for p in j["passages"][:2])     # top 2 rules: FIND's first pick can miss
    if not VERDICT_WORDS:
        return f"The documentation states: {rule}"
    if j["sure"] and j["verdict"] == "yes":
        return f"Yes: the documentation states: {rule}"
    if j["sure"] and j["verdict"] == "no":
        return f"No: the documentation states: {rule}"
    return f"The documentation states: {rule}"


def answer_row_d(row, card, ask_json=None, top_tokens=None):
    """Plan D (DL-009): every sub-ask computed by code (asks.py), number sentences written by code, judgement by
    judge_lp + a code-written sentence. Nothing to compute or judge -> the honest fallback line (no old path)."""
    q = row["Question"]
    facts, judge_texts, plog = asks.answer_parts(q, card)
    if not facts and not judge_texts:              # nothing we can compute or judge: say so, never guess a number
        return {"answer": FALLBACK, "evidence": []}, {"plan": "nothing", "asks": plog, "facts": [], "calls": 0, "by": "none"}
    guard = Guard(ask_json or llm.ask_json, top_tokens or llm.top_tokens)
    sentences = [render(f).split(": ", 1)[-1] for f in facts]
    lines = [fact_evidence(f) for f in facts]
    j = None
    if judge_texts:
        j = judge_lp.judge_lp(q, passages.passages(card), facts=[render(f) for f in facts],
                              listed=json.loads(row["Source_IDs"]), ask=guard.ask, top=guard.top)
        sentences.append(judgement_sentence(j))
        lines += [f"{p['source'][:16]} | {p['source'][18:]}, {p['where']} | {p['text'][:150]}" for p in j["passages"]]
    answer = " ".join(s[0].upper() + s[1:] if s else s for s in sentences)
    log = {"plan": "d", "asks": plog, "facts": [render(f) for f in facts], "calls": guard.calls, "call_log": guard.log,
           "by": "code", "judge": j and {"verdict": j["verdict"], "sure": j["sure"]}}
    return {"answer": answer, "evidence": lines}, log


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--test", default="data/Test.csv")
    a.add_argument("--out", default="outputs/submission.md")
    a.add_argument("--family", default=None, help="only this card's family (others get the fallback)")
    a.add_argument("--limit", type=int, default=0, help="stop after this many answered rows (0 = all)")
    args = a.parse_args(argv)
    rows = list(csv.DictReader(open(args.test, encoding="utf-8-sig")))
    preds, logs = {}, {}
    for r in rows:
        card = family.card_for(r["Source_IDs"])
        if card is None or (args.family and card["family"] != args.family):
            continue
        try:
            pred, log = answer_row_d(r, card)
            preds[r["ID"]] = pred
        except Exception:
            log = {"error": traceback.format_exc(limit=4)}
        logs[r["ID"]] = log
        print(f"{len(logs):>3} {r['ID'][:8]} calls {log.get('calls', '-'):>2} by {log.get('by', 'ERROR')}", flush=True)
        if args.limit and len(logs) >= args.limit:
            break
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).with_suffix(".log.json").write_text(json.dumps(logs, indent=1, default=str), encoding="utf-8")
    report, fallback = write_submission(preds, read_test_ids(args.test), args.out)
    print(f"answered {len(preds)}, errors {sum('error' in l for l in logs.values())}, "
          f"fallback {len(fallback)}; saved {args.out}")


if __name__ == "__main__":
    main()