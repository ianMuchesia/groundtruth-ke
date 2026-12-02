"""Show the whole journey of ONE judgement question through gtke.judge: what goes in, every prompt in full,
every qwen reply, what code does in between, and the final verdict, passages and evidence lines.
Uses the real gtke.judge code; qwen replies come from evals/lab.ask (cached on disk).
Needs outputs/dublin_passages.json and the question file (not in git, made from competition files).
Run:  python evals/judge_trace.py 12 judge40b.json        (question number, file; defaults 4, judge40.json)
      add  short  to print the 86-passage library only once in shortened form
"""
import json
import sys

import lab

sys.path.insert(0, str(lab.ROOT / "src"))
from gtke import judge  # noqa: E402

args = [a for a in sys.argv[1:] if a != "short"]
n = int(args[0]) if args else 4
FILE = args[1] if len(args) > 1 else "judge40.json"
short = "short" in sys.argv
ps = json.loads((lab.ROOT / "outputs" / "dublin_passages.json").read_text(encoding="utf-8"))
it = json.loads((lab.ROOT / "outputs" / FILE).read_text(encoding="utf-8"))[n - 1]
listed = ["SRC_a9426f7d7b10"]          # as if the question listed DCC.json in its Source_IDs


def line(title):
    print(f"\n{'=' * 8} {title} {'=' * max(4, 70 - len(title))}")


line(f"STEP 1  the question comes in (judge version {judge.VERSION})")
print(f"question : {it['q']}")
print(f"facts    : {it.get('facts') or '(none)'}   <- in the real path these come from code (count_rows etc.)")
print(f"listed   : {listed}   <- the question's Source_IDs")
print(f"label    : verdict {it['verdict']!r}, passages {it['passages']}   <- the right answer, only for scoring")

line("STEP 2  the library (gtke.passages, code only)")
for doc in dict.fromkeys(p["source"] for p in ps):
    mine = [p["n"] for p in ps if p["source"] == doc]
    print(f"{doc:45} passages [{mine[0]}] to [{mine[-1]}]")

calls = []


def ask(prompt, schema):
    reply = lab.ask(prompt, schema)
    calls.append((prompt, schema, reply))
    return lab.as_json(reply)


result = judge.judge(it["q"], ps, facts=it.get("facts", []), listed=listed, ask=ask)

for k, (prompt, schema, reply) in enumerate(calls, 1):
    job = "FIND" if "passages" in schema["properties"] else "DECIDE"
    line(f"STEP 3.{k}  qwen call {k} of {len(calls)} ({job}): the prompt, in full")
    lines = prompt.split("\n")
    if short and job == "FIND":
        lines = lines[:4] + [f"   (passages [4] to [{len(ps) - 1}] as in the library)"] + lines[len(ps) + 1:]
    print("\n".join(lines))
    print(f"\n-- the lock (schema): {json.dumps(schema['properties'])}")
    print(f"-- qwen's reply: {reply.get('response')!r}   ({reply.get('seconds', 0):.1f} s; 0 = from the cache)")

line("STEP 4  what code did with the replies")
print(f"passages kept (exist, at most 3, listed sources first): {[p['n'] for p in result['passages']]}")
decides = [lab.as_json(r).get("verdict") for _, s, r in calls if "verdict" in s["properties"]]
print(f"decide votes: {decides} -> " + ("they agree" if result["sure"] else "they disagree (or none) -> cannot_tell, not sure"))
print(f"verdict: {result['verdict']!r}   sure: {result['sure']}")

line("STEP 5  evidence lines code would write")
for p in result["passages"]:
    print(f"{p['source'][:16]} | {p['source'][18:]}, {p['where']} | {p['text'][:90]}")

line("RESULT vs the right answer")
ok = result["verdict"] in ("yes", "no") if it["verdict"] == "partly" else result["verdict"] == it["verdict"]
hit = set(p["n"] for p in result["passages"]) & set(it["passages"])
print(f"verdict {result['verdict']!r} vs label {it['verdict']!r}: {'RIGHT' if ok else 'WRONG'}")
print(f"passages {[p['n'] for p in result['passages']]} vs label {it['passages']}: {'hit' if hit else 'miss'}")
