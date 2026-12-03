"""Steps 7-9 of the path: qwen writes the answer from what code computed; code checks every number; code writes
the evidence. 1 qwen call, plus 1 retry only if a number is wrong (architecture D6).

facts: [{'text': 'DCC.json: 412 records with Street GRIFFITH AVENUE or Griffith Avenue', 'evidence': 'SRC_.. | ..'}]
judgement: the dict from gtke.judge_lp (verdict, sure, passages), or None when the question has no judgement part.
Every number in qwen's answer must appear in the facts, the question or the found rules. Wrong twice ->
an answer written by code. Unsure judge -> qwen must not say yes or no, only what the rule states (DL-007).
"""

import re
from decimal import Decimal, InvalidOperation

from gtke import llm

NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
ANSWER_SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}


def fmt(v):
    """How numbers are written in answers (Analysis.md, Dublin: counts as integers, means to two decimals)."""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, (float, Decimal)):
        return f"{Decimal(str(v)).quantize(Decimal('0.01')):,}"
    return str(v)


def numbers(text):
    """{Decimal} of every number in a text: '1,941' and '1941' are the same; '8.10' and '8.1' too."""
    out = set()
    for n in NUMBER.findall(text or ""):
        try:
            out.add(Decimal(n.replace(",", "").rstrip(".")))
        except InvalidOperation:
            pass
    return out


def wrong_numbers(answer, allowed_texts):
    allowed = set().union(*(numbers(t) for t in allowed_texts)) if allowed_texts else set()
    return sorted(str(n) for n in numbers(answer) - allowed)


def _judgement_line(j):
    if j is None:
        return ""
    if not j["passages"] or j["verdict"] == "cannot_tell":
        return "Judgement part: the documents do not establish it. Say the supplied documents do not establish it.\n"
    if not j["sure"]:
        return "Judgement part: the rules do not settle it clearly. Do NOT say yes or no; say what the rule states.\n"
    return f"Judgement part: the rules answer it with: {j['verdict']}. Say so, and give the rule's reason.\n"


def prompt(question, facts, judgement):
    fact_lines = "\n".join(f"- {f['text']}" for f in facts) or "- (none)"
    rules = "\n".join(f"- {p['text']}" for p in (judgement or {}).get("passages", [])) or "- (none)"
    return (f"Question: {question}\n\nFacts computed from the data:\n{fact_lines}\n\n"
            f"Rules from the documents:\n{rules}\n\n{_judgement_line(judgement)}"
            "Write the answer for the person who asked, in 1 to 3 short sentences.\n"
            "Use ONLY the facts and rules above. Copy every number exactly as written in the facts. Add no other numbers.\n"
            "Reply as JSON. answer: the sentences.")


def by_code(facts, judgement):
    """The plain answer when qwen keeps getting numbers wrong."""
    parts = [f["text"].split(": ", 1)[-1].rstrip(".") + "." for f in facts]
    if judgement and judgement["passages"]:
        parts.append("The documentation states: " + judgement["passages"][0]["text"])
    return " ".join(parts) or "The supplied sources do not establish an answer to this question."


def evidence_lines(facts, judgement):
    lines = [f["evidence"] for f in facts if f.get("evidence")]
    for p in (judgement or {}).get("passages", []):
        lines.append(f"{p['source'][:16]} | {p['source'][18:]}, {p['where']} | {p['text'][:150]}")
    return lines


def compose(question, facts, judgement=None, ask=None):
    """{'answer', 'evidence', 'by': 'qwen' / 'qwen-retry' / 'code', 'wrong': [numbers qwen got wrong]}."""
    ask = ask or llm.ask_json
    if not facts and not (judgement or {}).get("passages"):          # nothing to write from: no qwen call
        return {"answer": by_code(facts, judgement), "evidence": [], "by": "nothing", "wrong": []}
    allowed = [question] + [f["text"] for f in facts] + [p["text"] for p in (judgement or {}).get("passages", [])]
    p = prompt(question, facts, judgement)
    wrong = []
    for by in ("qwen", "qwen-retry"):
        answer = ask(p, ANSWER_SCHEMA).get("answer", "").strip()
        wrong = wrong_numbers(answer, allowed)
        if answer and not wrong:
            return {"answer": answer, "evidence": evidence_lines(facts, judgement), "by": by, "wrong": []}
        p += f"\n\nYour last answer used numbers that are not in the facts: {', '.join(wrong) or 'none'}. Fix it."
    return {"answer": by_code(facts, judgement), "evidence": evidence_lines(facts, judgement), "by": "code", "wrong": wrong}