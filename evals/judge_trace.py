"""Show the whole journey of ONE judgement question through gtke.judge: what goes in, every prompt,
every qwen reply, what code drops, the vote count, the final verdict, the passages and the evidence lines.
Uses the real gtke.judge code; qwen replies come from evals/lab.ask (cached on disk).
Needs outputs/dublin_passages.json and outputs/judge40.json (not in git, made from competition files).
Run:  python evals/judge_trace.py 4          (question number 1 to 40 in judge40.json)
      add  full  to print the whole 86-passage library inside the prompt
"""
import json
import sys
from collections import Counter

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
from gtke import judge  # noqa: E402

n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
full = "full" in sys.argv
ps = json.loads((lab.ROOT / "outputs" / "dublin_passages.json").read_text(encoding="utf-8"))
it = json.loads((lab.ROOT / "outputs" / "judge40.json").read_text(encoding="utf-8"))[n - 1]
listed = ["SRC_a9426f7d7b10"]          # as if the question listed DCC.json in its Source_IDs


def line(title):
    print(f"\n{'=' * 8} {title} {'=' * (70 - len(title))}")


line("STEP 1  the question comes in")
print(f"question : {it['q']}")
print(f"facts    : {it.get('facts') or '(none)'}   <- in the real path these come from code (count_rows etc.)")
print(f"listed   : {listed}   <- the question's Source_IDs")
print(f"label    : verdict {it['verdict']!r}, passages {it['passages']}   <- the right answer, only for scoring")

line("STEP 2  the library (gtke.passages, code only)")
for doc in dict.fromkeys(p["source"] for p in ps):
    mine = [p["n"] for p in ps if p["source"] == doc]
    print(f"{doc:45} passages [{mine[0]}] to [{mine[-1]}]")
print(f"total {len(ps)} numbered passages, all of them go into the prompt")

calls = []


def ask(prompt, schema):
    reply = lab.ask(prompt, schema)
    calls.append((prompt, schema, reply))
    return lab.as_json(reply)


result = judge.judge(it["q"], ps, facts=it.get("facts", []), listed=listed, ask=ask)

for k, (prompt, schema, reply) in enumerate(calls, 1):
    line(f"STEP 3.{k}  qwen call {k} of 3: the prompt")
    lines = prompt.split("\n")
    if full or k == 1:
        shown = lines if full else lines[:5] + ["   ... passages [5] to [84] ...   (add 'full' to see all)"] + lines[len(ps) - 1:]
    else:
        start = next(i for i, x in enumerate(lines) if x.startswith("Answer the question the way"))
        shown = ["   ... library, facts and question exactly as in call 1 ..."] + lines[start:]
    print("\n".join(shown))
    print(f"\n-- the lock (schema) allows verdict = {schema['properties']['verdict']['enum']}")
    line(f"STEP 4.{k}  qwen's reply to call {k}")
    print(f"raw text : {reply.get('response')!r}")
    print(f"time     : {reply.get('seconds', 0):.1f} s (0 means it came from the cache)")

line("STEP 5  code checks each reply")
for k, (_, _, reply) in enumerate(calls, 1):
    r = lab.as_json(reply)
    nums = r.get("passages", [])
    bad = [x for x in nums if not (isinstance(x, int) and 1 <= x <= len(ps))]
    print(f"call {k}: verdict {r.get('verdict')!r}, caveat {r.get('caveat')}, passages {nums}" + (f"  -> dropped {bad} (no such passage)" if bad else "  -> all exist"))

line("STEP 6  the vote")
votes = Counter(lab.as_json(r).get("verdict") for _, _, r in calls)
print(f"count    : {dict(votes)}")
print(f"verdict  : {result['verdict']!r}   caveat: {result['caveat']}   sure: {result['sure']}")
print("(a yes / no vote with no passages counts half; sure = weight of the winner at least 2)")

line("STEP 7  passages kept (only from votes that agree with the verdict; listed sources first)")
for p in result["passages"]:
    print(f"[{p['n']}] {p['source']}, {p['where']}: {p['text']}")

line("STEP 8  evidence lines code would write")
for p in result["passages"]:
    print(f"{p['source'][:16]} | {p['source'][18:]}, {p['where']} | {p['text'][:90]}")

line("RESULT vs the right answer")
hit = set(p["n"] for p in result["passages"]) & set(it["passages"])
ok = (result["verdict"] in ("yes", "no") and result["caveat"]) if it["verdict"] == "partly" else result["verdict"] == it["verdict"]
print(f"verdict {result['verdict']!r} caveat {result['caveat']} vs label {it['verdict']!r}: {'RIGHT' if ok else 'WRONG'}")
print(f"passages {[p['n'] for p in result['passages']]} vs label {it['passages']}: {'hit' if hit else 'miss'}")
