"""Second call: "did the answer cover every part of the question?" (11 Dec).

The bigger-context baseline scored 0.1223. Here qwen sees the question, the excerpts and that answer, lists the parts
the answer missed, and writes 1-2 sentences for them. The answer itself is never rewritten; an addition is
appended only when code accepts it:
  - every number in it appears in the excerpts or the question (no invented numbers);
  - it does not open with Yes / No (it must not flip the verdict);
  - it is not a "the sources do not show it" sentence (that earns nothing and costs room).
Budget: 1 more call (at most 3 per question with the baseline's retry).
Run:  python -m gtke.coverage --answers outputs/baseline_big.json --out outputs/coverage.json
"""

import argparse
import csv
import json
import re
from pathlib import Path

from gtke import baseline
from gtke.llm import ask_json

CHECK = {"type": "object", "properties": {
    "parts_missing": {"type": "array", "maxItems": 4, "items": {"type": "string", "maxLength": 120}},
    "addition": {"type": "string", "maxLength": 300}}, "required": ["parts_missing", "addition"]}
NOTHING = re.compile(r"\b((do|does|did) not (\w+ )?(contain|show|state|provide|specify|include|mention|establish|"
                     r"clarify|confirm|indicate|give|list)|not (\w+ )?(provided|available|specified|stated|given|shown)|"
                     r"no (information|data|mention|details))\b", re.I)


def _words(text):
    return {w for w in re.findall(r"[a-zà-ÿ0-9%.,-]+", text.lower()) if len(w) > 3}


def check_prompt(row, excerpts, current):
    src = "\n".join(f"[{w}] {t}" for w, t in excerpts) or "(no readable excerpts)"
    return (f"QUESTION: {row['Question']}\nCONTEXT: {row.get('Context', '')}\n\nSOURCE EXCERPTS:\n{src}\n\n"
            f"CURRENT ANSWER: {current}\n\n"
            "List each part the question asks for (each number, yes/no, name, comparison, percentage). Check whether "
            "the CURRENT ANSWER already gives each one.\nReply as JSON. parts_missing: the parts it does not answer "
            "(empty list if every part is answered). addition: 1 or 2 short sentences that answer ONLY the missing "
            "parts from the excerpts; empty if nothing is missing or the excerpts do not show it. Do not repeat or "
            "contradict the current answer. Never invent a number.")


def _numbers(text):
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*\.?\d*", text)}


def accept(addition, missing, excerpts, row, current=""):
    """The addition, or '' when code rejects it (reason in the second value)."""
    a = " ".join(str(addition or "").split())
    if not a or not missing:
        return "", "nothing missing"
    if re.match(r"(yes|no)\b", a, re.I):
        return "", "opens with yes/no"
    if NOTHING.search(a):
        return "", "says the sources do not show it"
    words = _words(a)
    if words and len(words & _words(current)) >= 0.6 * len(words):
        return "", "repeats the answer"
    known = _numbers(" ".join(t for _, t in excerpts) + " " + row["Question"] + " " + row.get("Context", ""))
    extra = _numbers(a) - known
    if extra:
        return "", f"numbers not in the sources: {sorted(extra)[:3]}"
    return a, "added"


def check_one(row, man, guides, current, ask=None):
    ask = ask or ask_json
    ids = json.loads(row["Source_IDs"])
    extra = [g for g in guides.get(row.get("Case_ID", ""), []) if g not in ids]
    excerpts = baseline.top_chunks(row["Question"] + " " + row.get("Context", ""), baseline.chunks_for(ids + extra, man),
                                   top=16, max_chars=8000)
    excerpts = baseline.fit(row, excerpts, room=1800)
    reply = ask(check_prompt(row, excerpts, current), CHECK, num=350)
    missing = [str(m) for m in reply.get("parts_missing") or []]
    add, why = accept(reply.get("addition"), missing, excerpts, row, current)
    return {"missing": missing, "raw": str(reply.get("addition", ""))[:300], "addition": add, "why": why}


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--test", default="data/Test.csv")
    a.add_argument("--answers", default="outputs/baseline_big.json")
    a.add_argument("--out", default="outputs/coverage.json")
    a.add_argument("--limit", type=int, default=0)
    args = a.parse_args(argv)
    baseline.PROFILE[0] = False
    rows = list(csv.DictReader(open(args.test, encoding="utf-8-sig")))
    man = baseline.manifest()
    guides = baseline.guides_by_case(rows, man)
    answers = json.loads(Path(args.answers).read_text())
    out_path = Path(args.out)
    done = json.loads(out_path.read_text()) if out_path.exists() else {}       # resume after a stop
    new = 0
    for i, r in enumerate(rows, 1):
        if r["ID"] in done:
            continue
        try:
            done[r["ID"]] = check_one(r, man, guides, answers[r["ID"]]["answer"])
        except Exception as e:
            done[r["ID"]] = {"missing": [], "addition": "", "why": f"error {type(e).__name__}: {str(e)[:150]}"}
        new += 1
        out_path.write_text(json.dumps(done, indent=1, ensure_ascii=False))     # save after every question
        if i % 10 == 0:
            added = sum(bool(v["addition"]) for v in done.values())
            print(f"{len(done)}/{len(rows)} checked, {added} additions kept", flush=True)
        if args.limit and new >= args.limit:
            break
    print(f"{len(done)}/{len(rows)} checked, {sum(bool(v['addition']) for v in done.values())} additions kept", flush=True)


def build(answers_path, coverage_path, test_csv, out):
    """Answer + accepted addition; evidence untouched. Evidence is narrowed a little only if the file is too big."""
    from gtke.submission import read_test_ids
    from gtke.writer import write_submission
    answers, cov = json.loads(Path(answers_path).read_text()), json.loads(Path(coverage_path).read_text())
    last = None
    for width in (None, 230, 210, 190, 170, 150):
        preds = {}
        for k, v in answers.items():
            add = cov.get(k, {}).get("addition", "")
            ev = v["evidence"] if width is None else [e if len(e) <= width else e[:width - 3] + "..." for e in v["evidence"]]
            preds[k] = {"answer": (v["answer"] + " " + add).strip(), "evidence": ev}
        try:
            report, fallback = write_submission(preds, read_test_ids(test_csv), out)
            return report, fallback, width
        except ValueError as e:
            last = e
    raise last


if __name__ == "__main__":
    main()
