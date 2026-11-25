"""Ian's idea (25 Nov): divide and conquer. qwen only divides a message into the things it wants; nothing else.
Step 1, on the 60 Gemini messages kept aside: is the number of pieces right? Single things must stay whole.

Run:  .venv/bin/python evals/divide.py
"""
import json
import random
import sys
import time

import lab

# Try 1 gave one piece to 56 of 60 messages: it said "it may be only one thing" first. Try 2 is below.
FIRST = """Someone sent us the message below. Don't answer it.

What do they want from us? It may be only one thing. Don't split one thing into pieces.
If they want more than one thing, copy each one on its own, in their own words.
If they believe or plan something and want to know if it is okay, that is one thing, together with its reason.
Leave out greetings and stories.

Message: {q}

Reply as JSON: a list called parts."""

PROMPT = """Read this message. Don't answer it, only list.

Write every question the person asks, and everything they want us to check.
Some messages have one, some have two or three. Use the person's own words.

Message: {q}

Reply as JSON: a list called parts."""
FORM = lab.obj(parts=lab.listing(lab.TEXT, 4))


def divide(q):
    return lab.as_json(lab.ask(PROMPT.replace("{q}", q), FORM)).get("parts", []) or [q]


def main():
    new = json.loads((lab.ROOT / "evals" / "train_gemini300.json").read_text())
    random.Random(7).shuffle(new)                       # the same 60 as in sorter_multi.py
    rows, t = [], time.time()
    for i, e in enumerate(new[:60], 1):
        rows.append(dict(id=e["id"], question=e["question"], jobs=e["jobs"], parts=divide(e["question"])))
        print(f"\r[{'#' * (i // 3):20}] {i}/60  {time.time() - t:.0f}s", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    (lab.ROOT / "outputs" / "divide60_try2.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    right = lambda r: len(r["parts"]) == len(r["jobs"])
    print(f"right number of pieces: {sum(map(right, rows))}/60   (pass: 48)")
    for n in (1, 2, 3):
        x = [r for r in rows if len(r["jobs"]) == n]
        print(f"  {n} thing(s): {sum(map(right, x))}/{len(x)} right   pieces given: "
              + ", ".join(f"{k}: {sum(len(r['parts']) == k for r in x)}" for k in (1, 2, 3, 4)))
    print("  one-thing messages left whole must be 18 of 22")


if __name__ == "__main__":
    main()
