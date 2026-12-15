"""Can qwen say how a question uses each value the finder found (is / is not / unused), and give number checks?
20 made-up questions, right answers written before the run (30 Nov). Pass: 17 of 20, everything in a row right.

Run:  .venv/bin/python evals/conditions.py
"""
import json
import sys

import lab

KINDS = ["more than", "less than", "equal to", "empty", "not empty"]
PROMPT = """Question: {q}

We found these values in the files. For each one, say how the question uses it:
  is       the person wants only rows with this value
  is not   the person wants to leave rows with this value out
  unused   it is not really part of the question
{found}
Some questions also need a number check or an empty check on a column. These columns can take one:
{columns}
Kinds of check: more than, less than, equal to, empty, not empty.

Don't answer the question. Reply as JSON.
found: a list with one word for each value above, in the same order
checks: a list; for each check give column, kind and number (0 if there is no number). Empty list if none."""


ONE = """Question: {q}

Does the person want: rows where {col} is {val}?
  is       yes, only rows where {col} is {val}
  is not   no, they want to leave out rows where {col} is {val}
  unused   {val} is not really part of what they ask

Don't answer the question. Reply as JSON.
use: is, is not or unused"""
CHECKS = """Question: {q}

Does the question need a number check or an empty check on one of these columns?
{columns}
Kinds of check: more than, less than, equal to, empty, not empty.

Don't answer the question. Reply as JSON.
checks: a list; for each check give column, kind and number (0 if there is no number). Empty list if none."""


def ask(q, found, columns):
    """Try 2 (30 Nov): one small question per found value, and one for the checks. Try 1 was one list, 4/20."""
    use = [lab.as_json(lab.ask(ONE.format(q=q, col=col, val=val),
                               lab.obj(use={"type": "string", "enum": ["is", "is not", "unused"]}))).get("use")
           for col, val, _ in found]
    form = lab.obj(checks={"type": "array", "maxItems": 3, "items": lab.obj(
        column={"type": "string", "enum": list(columns)}, kind={"type": "string", "enum": KINDS}, number={"type": "number"})})
    got = lab.as_json(lab.ask(CHECKS.format(q=q, columns="\n".join(f"  {c}: {d}" for c, d in columns.items())), form))
    return {"found": use, "checks": got.get("checks", [])}


def ask_list(q, found, columns):
    lines = "\n".join(f"{i}. {col}: {val}" for i, (col, val, _) in enumerate(found, 1)) or "(none found)"
    form = lab.obj(found={"type": "array", "items": {"type": "string", "enum": ["is", "is not", "unused"]},
                          "minItems": len(found), "maxItems": len(found)},
                   checks={"type": "array", "maxItems": 3, "items": lab.obj(
                       column={"type": "string", "enum": list(columns)}, kind={"type": "string", "enum": KINDS},
                       number={"type": "number"})})
    text = PROMPT.format(q=q, found=lines, columns="\n".join(f"  {c}: {d}" for c, d in columns.items()))
    return lab.as_json(lab.ask(text, form))


def main():
    data = json.loads((lab.ROOT / "evals" / "conditions20.json").read_text())
    right, rows = 0, []
    for i, (name, q, found, checks) in enumerate(data["questions"], 1):
        got = ask(q, found, data["columns"])
        want_checks = sorted((c, k, n) for c, k, n in checks)
        got_checks = sorted((c["column"], c["kind"], c["number"] if c["kind"] not in ("empty", "not empty") else None)
                            for c in got.get("checks", []))
        ok_found = got.get("found") == [f[2] for f in found]
        ok_checks = [(c, k, None if n is None else float(n)) for c, k, n in want_checks] == \
                    [(c, k, None if n is None else float(n)) for c, k, n in got_checks]
        right += ok_found and ok_checks
        rows.append(dict(name=name, ok=ok_found and ok_checks, want=[f[2] for f in found], got=got.get("found"),
                         want_checks=want_checks, got_checks=got_checks))
        print(f"{name:4} {'ok   ' if ok_found and ok_checks else 'WRONG'} found want {[f[2] for f in found]} got {got.get('found')}"
              f" | checks want {want_checks} got {got_checks}", flush=True)
        print(f"\r[{'#' * i}{' ' * (20 - i)}] {i}/20", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    (lab.ROOT / "outputs" / "conditions20_try2.json").write_text(json.dumps(rows, indent=1))
    print(f"\nright: {right}/20   (pass: 17)")


if __name__ == "__main__":
    main()
