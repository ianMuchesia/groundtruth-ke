"""Experiments for DL-004 (24 Nov): which way of asking makes the model choose the right jobs?
It never opens the exam questions. Replies are cached in outputs/lab/, so nothing is asked twice.

Run:  .venv/bin/python evals/lab.py A1 A3 ...        (add a set name to limit it: train or practice)
"""
import csv
import hashlib
import json
import random
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "outputs" / "lab"
MODEL = "qwen3.5:2b"

JOBS = {
    "look_up": "Find something that is already written in the file.",
    "count": "Go through a list and count the rows that fit.",
    "repeats": "Find anything that appears more than once.",
    "missing": "Find what is in one list but not in the other.",
    "days": "Work out how many days are between two dates.",
    "area": "Work out how big a place is.",
    "distance": "Work out how far apart two places are.",
    "add": "Add up numbers that are already written in the file.",
    "compare": "Find the gap between two numbers, as an amount or a percent.",
    "divide": "Work out how much there is for each one.",
    "true_or_false": "Say if something is true, fair or okay to say.",
}


def menu(jobs=JOBS):
    return "\n".join(f"{j:14} {t}" for j, t in jobs.items())


# ---------------------------------------------------------------- questions and marks
# must: every one of these. may: allowed, not needed. Anything else is an extra. Same marks as read_train9.py,
# except that questions 4 and 5 now need BOTH their jobs.
TRAIN = {
    "06ffb5b9": (["area"], []), "0840316b": (["true_or_false"], []), "0b7af6de": (["compare"], ["true_or_false"]),
    "1bbb3964": (["missing", "repeats"], []), "1d78cef6": (["look_up", "days"], []), "2e0fb2b9": (["compare"], []),
    "3d9a1704": (["compare"], []), "41108499": (["divide"], ["look_up"]), "4abd19dd": (["compare"], []),
}


def questions(which):
    if which == "train":
        rows = csv.DictReader(open(ROOT / "data" / "Train.csv", encoding="utf-8-sig"))
        return [(f"T{n}", r["Question"], *TRAIN[r["ID"][:8]]) for n, r in enumerate(rows, 1)]
    if which == "train_note":                         # the same Train questions, with their Context shown
        rows = csv.DictReader(open(ROOT / "data" / "Train.csv", encoding="utf-8-sig"))
        return [(f"N{n}", r["Question"] + "\nNote: " + r["Context"], *TRAIN[r["ID"][:8]]) for n, r in enumerate(rows, 1)]
    if which == "blind":
        return [tuple(r) for r in json.loads((ROOT / "evals" / "blind40.json").read_text(encoding="utf-8"))]
    rows = json.loads((ROOT / "evals" / "questions30.json").read_text(encoding="utf-8"))["practice"]
    return [(name, q, right.split(", "), []) for name, q, right in rows]


# ---------------------------------------------------------------- the model
def ask(prompt, form=None, think=False, num=300, top=0, model=MODEL, temperature=0, seed=0):
    body = {"model": model, "prompt": prompt, "stream": False, "think": think,
            "options": {"temperature": temperature, "seed": seed, "num_predict": num, "num_ctx": 8192}}
    if form:
        body["format"] = form
    if top:
        body.update(logprobs=True, top_logprobs=top)
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest() + ".json")
    if not f.exists():
        t = time.time()
        req = urllib.request.Request("http://localhost:11434/api/generate", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        reply = json.loads(urllib.request.urlopen(req, timeout=3000).read())
        reply.pop("context", None)
        reply["seconds"] = time.time() - t
        f.write_text(json.dumps({"body": body, "reply": reply}))
    return json.loads(f.read_text())["reply"]


def as_json(reply):
    try:
        return json.loads(reply["response"])
    except json.JSONDecodeError:
        return {}


def obj(**boxes):
    return {"type": "object", "properties": boxes, "required": list(boxes)}


TEXT = {"type": "string"}
JOB = {"type": "string", "enum": list(JOBS)}


def listing(item, most=3):
    return {"type": "array", "items": item, "minItems": 1, "maxItems": most}


# ---------------------------------------------------------------- ways of asking: each returns [(job, why)], calls, tokens
def parts_prompt(extra="", how=True):
    boxes = "they_want: a few words, what the person wants\n" + ("how: one short sentence, how to get it\n" if how else "")
    return f"""These are the jobs we can do:

{menu()}

Read the question. Don't answer it.
For each separate answer the person is asking for, say which ONE job gives that answer.
Most questions ask for one answer. Some ask for two or three.
{extra}
Question: {{q}}

Reply as JSON: a list called answers. For each answer:
{boxes}job: one word from the list above"""


def one_call(prompt, form):
    def run(q):
        r = ask(prompt.replace("{q}", q), form)
        a = as_json(r).get("answers", [])
        return [(p["job"], p.get("how") or p.get("they_want", "")) for p in a], 1, r.get("eval_count", 0)
    return run


ITEM = obj(they_want=TEXT, how=TEXT, job=JOB)
A1 = one_call(parts_prompt(), obj(answers=listing(ITEM)))
A2 = one_call(parts_prompt(how=False), obj(answers=listing(obj(they_want=TEXT, job=JOB))))
A3 = one_call(parts_prompt("First write how many answers the person is asking for."),
              obj(how_many={"type": "integer", "minimum": 1, "maximum": 3}, answers=listing(ITEM)))


def first_word(prompt):
    """Probability of each job as the first thing the model writes."""
    r = ask(prompt, num=1, top=20)
    top = {t["token"].strip().lower(): t["logprob"] for t in reversed(r["logprobs"][0]["top_logprobs"])}
    floor = min(top.values()) - 1
    return {j: max([lp for t, lp in top.items() if t and (j.startswith(t) or j.split("_")[0] == t)] or [floor])
            for j in JOBS}


PICK = f"""These are the jobs we can do:

{menu()}

Which ONE job answers this question? Reply with only the job's name.

Question: {{q}}

Job:"""


def B1(q):
    p = first_word(PICK.replace("{q}", q))
    best = sorted(p, key=p.get, reverse=True)
    return [(best[0], " ".join(f"{j}:{p[j]:.1f}" for j in best[:3]))], 1, 1


def B2(q):
    """B1, with the model's own favourite taken off (measured once, on an empty question)."""
    base = first_word(PICK.replace("{q}", "..."))
    p = first_word(PICK.replace("{q}", q))
    s = {j: p[j] - base[j] for j in JOBS}
    best = sorted(s, key=s.get, reverse=True)
    return [(best[0], " ".join(f"{j}:{s[j]:.1f}" for j in best[:3]))], 1, 1


def thinking(room):
    """Let it think first."""
    def run(q):
        r = ask(parts_prompt(how=False).replace("{q}", q), obj(answers=listing(obj(they_want=TEXT, job=JOB))),
                think=True, num=room)
        a = as_json(r).get("answers", [])
        return [(p["job"], p["they_want"]) for p in a], 1, r.get("eval_count", 0)
    return run


T1 = thinking(1500)                                # too little room: 22 of 25 never got to answer
T2 = thinking(5000)                                # for a GPU


# ---------------------------------------------------------------- second batch (after Opus's advice, 24 Nov)
def named(jobs, extra="", boxes=("they_want", "how"), most=3):
    """Like A1, with our own job names and order. jobs: [(name shown, canonical job, description)]"""
    back = {n: j for n, j, _ in jobs}
    explain = {"they_want": "they_want: a few words, what the person wants", "how": "how: one short sentence, how to get it"}
    prompt = ("These are the jobs we can do:\n\n" + "\n".join(f"{n:14} {d}" for n, _, d in jobs)
              + "\n\nRead the question. Don't answer it.\n"
              "For each separate answer the person is asking for, say which ONE job gives that answer.\n"
              "Most questions ask for one answer. Some ask for two or three.\n" + (extra + "\n" if extra else "")
              + "\nQuestion: {q}\n\nReply as JSON: a list called answers. For each answer:\n"
              + "\n".join(explain[b] for b in boxes) + "\njob: one word from the list above")
    form = obj(answers=listing(obj(**{b: TEXT for b in boxes}, job={"type": "string", "enum": list(back)}), most))

    def run(q):
        r = ask(prompt.replace("{q}", q), form)
        a = as_json(r).get("answers", [])
        return [(back[p["job"]], p.get("how") or p.get("they_want", "")) for p in a], 1, r.get("eval_count", 0)
    return run


BASE = [(j, j, d) for j, d in JOBS.items()]
JUDGE = [("judge", "true_or_false", "Decide if something is true, right or safe to say.") if j == "true_or_false" else (n, j, d)
         for n, j, d in BASE]
NOSEP = "Reading the numbers that a calculation uses is part of that calculation, not a separate answer."

A4 = named(JUDGE)                                   # a plainer name for the claim job
A5 = named(JUDGE[-1:] + JUDGE[:-1])                 # claim job first: does the order matter?
A6 = named(JUDGE, NOSEP)                            # the rule for the answer key, said to the model
A7 = named(JUDGE[::-1])                             # menu upside down


FUNCTIONS = [
    ("find_value", "look_up", "find_value(what)                read something written in the file"),
    ("count_rows", "count", "count_rows(list, condition)     how many rows fit"),
    ("find_duplicates", "repeats", "find_duplicates(list)           what appears more than once"),
    ("only_in", "missing", "only_in(list, other_list)       what is in one list but not the other"),
    ("days_between", "days", "days_between(date, date)        days from one date to another"),
    ("area_of", "area", "area_of(place)                  how big a place is"),
    ("distance", "distance", "distance(place, place)          how far apart"),
    ("sum", "add", "sum(numbers)                    total of several numbers"),
    ("difference", "compare", "difference(number, number)      one number minus another"),
    ("percent", "compare", "percent(number, number)         one number as a percent of another, or its change"),
    ("average_per", "divide", "average_per(total, how_many)    total divided by how many"),
    ("check_claim", "true_or_false", "check_claim(statement)          is a statement true, or safe to say"),
]


def functions(q):
    """Tiny query language: the model writes calls, code reads the function name (and later the arguments)."""
    back = {n: j for n, j, _ in FUNCTIONS}
    prompt = ("These are our functions:\n\n" + "\n".join(d for _, _, d in FUNCTIONS)
              + "\n\nRead the question. Don't answer it. Write the function calls whose results the person wants to see.\n"
              "Usually one call is enough. Use more only if the person asks for more than one answer.\n\n"
              f"Question: {q}\n\nReply as JSON: a list called calls. For each call:\n"
              "function: the function's name\nwith: what goes in the brackets")
    r = ask(prompt, obj(calls=listing(obj(function={"type": "string", "enum": list(back)}, **{"with": TEXT}))))
    a = as_json(r).get("calls", [])
    return [(back[c["function"]], f"{c['function']}({c['with']})") for c in a], 1, r.get("eval_count", 0)


C1 = functions


def functions_flat(q):
    """The same, but each call is one free line, like code: count_rows(orders, made in 2013)"""
    back = {n: j for n, j, _ in FUNCTIONS}
    prompt = ("These are our functions:\n\n" + "\n".join(d for _, _, d in FUNCTIONS)
              + "\n\nRead the question. Don't answer it. Write the function calls whose results the person wants to see.\n"
              "Usually one call is enough. Use more only if the person asks for more than one answer.\n\n"
              f"Question: {q}\n\nReply as JSON: a list called calls, each one a line of text.")
    r = ask(prompt, obj(calls=listing(TEXT)))
    out = []
    for line in as_json(r).get("calls", []):
        m = re.match(r"\W*(\w+)", line)
        out.append((back.get(m.group(1) if m else "", "unknown"), line))
    return out, 1, r.get("eval_count", 0)


C2 = functions_flat

BLANKS = """Someone asked the question below. Don't answer it.
Write the sentence we would send back as the answer.
Put [ ] where each number, date, name, list or yes/no would go,
and inside the brackets say what goes there.

Question: {q}

Reply as JSON with one box.
answer: your sentence with [ ] blanks"""


def blanks(q):
    return re.findall(r"\[([^\]]+)\]", as_json(ask(BLANKS.replace("{q}", q), obj(answer=TEXT))).get("answer", ""))


def D1(q):
    """Opus's idea: a sentence with blanks, then one job for each blank (one call for each)."""
    out, found = [], blanks(q)[:4] or [q]
    for b in found:
        r = ask("These are the jobs we can do:\n\n" + menu() + f"\n\nQuestion: {q}\n\nWe need to find: {b}\n\n"
                "Which ONE job gives us that? Reply as JSON.\nhow: one short sentence, how to get it\n"
                "job: one word from the list above", obj(how=TEXT, job=JOB))
        out.append((as_json(r).get("job", "nothing"), f"[{b}] {as_json(r).get('how', '')}"))
    return out, 1 + len(found), 0


def vote(ways, need):
    """Ask in several menu orders and keep the jobs that at least `need` of them chose."""
    def run(q):
        answers = [w(q) for w in ways]
        said = [j for a, _, _ in answers for j in dict.fromkeys(j for j, _ in a)]
        kept = [j for j in dict.fromkeys(said) if said.count(j) >= need]
        why = {j: w for a, _, _ in answers for j, w in a}
        return [(j, why[j]) for j in kept] or answers[0][0], sum(c for _, c, _ in answers), sum(n for _, _, n in answers)
    return run


V1 = vote([A4, A5, A7], 2)                         # 3 calls: forward, claim first, upside down
V2 = vote([A5, A7], 1)                             # 2 calls: anything either of them chose
V3 = vote([A5, A7], 2)                             # 2 calls: only what both chose


# Ian's idea: shuffle the menu. Seeds 1 to 5, fixed before any score was seen; the same every run.
def shuffled(seed):
    jobs = list(JUDGE)
    random.Random(seed).shuffle(jobs)
    return named(jobs)


S1, S2, S3, S4, S5 = (shuffled(n) for n in range(1, 6))
W3 = vote([S1, S2, S3], 2)                         # 3 calls
W5 = vote([S1, S2, S3, S4, S5], 3)                 # 5 calls


# ---------------------------------------------------------------- third batch: overnight, 24 to 25 Nov
W5b = vote([S1, S2, S3, S4, S5], 2)                # 5 calls, only two need to agree
Y7 = vote([A4, A5, A7, S1, S2, S3, S4], 4)         # 7 calls: too many for the real thing, only to see the ceiling


def sentences(seed):
    """No job names at all: the model chooses a plain sentence instead of a code word."""
    jobs = [(d.rstrip("."), j, "") for _, j, d in JUDGE]
    random.Random(seed).shuffle(jobs)
    back = {n: j for n, j, _ in jobs}
    prompt = ("These are the things we can do:\n\n" + "\n".join("- " + n for n in back)
              + "\n\nRead the question. Don't answer it.\n"
              "For each separate answer the person is asking for, say which ONE of these gives that answer.\n"
              "Most questions ask for one answer. Some ask for two or three.\n\nQuestion: {q}\n\n"
              "Reply as JSON: a list called answers. For each answer:\n"
              "they_want: a few words, what the person wants\nhow: one short sentence, how to get it\n"
              "we_do: one of the lines above, copied exactly")
    form = obj(answers=listing(obj(they_want=TEXT, how=TEXT, we_do={"type": "string", "enum": list(back)})))

    def run(q):
        rep = ask(prompt.replace("{q}", q), form)
        return ([(back[p["we_do"]], p["how"]) for p in as_json(rep).get("answers", [])], 1, rep.get("eval_count", 0))
    return run


G1, G2, G3 = sentences(1), sentences(2), sentences(3)
GV = vote([G1, G2, G3], 2)

# A shop, not our files: shows the shape of a reply, with one-job, two-job and claim questions. Ian dislikes examples;
# this is measured so that we know, not because it is approved.
SHOP = """Some examples from a shop:
"How many customers paid by card?" -> count
"When did we open, and how many days ago is that?" -> look_up, days
"Is it fair to call us the cheapest in town?" -> judge
"What did rent and power come to?" -> add
"""
X1 = named(JUDGE, SHOP)
X5 = named(JUDGE[-1:] + JUDGE[:-1], SHOP)
X7 = named(JUDGE[::-1], SHOP)
XV = vote([X1, X5, X7], 2)


def warm(seed):
    """The same menu, but the model may vary its words (temperature 0.6, seed fixed)."""
    back = {n: j for n, j, _ in JUDGE}
    prompt = ("These are the jobs we can do:\n\n" + "\n".join(f"{n:14} {d}" for n, _, d in JUDGE[-1:] + JUDGE[:-1])
              + "\n\nRead the question. Don't answer it.\n"
              "For each separate answer the person is asking for, say which ONE job gives that answer.\n"
              "Most questions ask for one answer. Some ask for two or three.\n\nQuestion: {q}\n\n"
              "Reply as JSON: a list called answers. For each answer:\nthey_want: a few words, what the person wants\n"
              "how: one short sentence, how to get it\njob: one word from the list above")
    form = obj(answers=listing(obj(they_want=TEXT, how=TEXT, job={"type": "string", "enum": list(back)})))

    def run(q):
        rep = ask(prompt.replace("{q}", q), form, temperature=0.6, seed=seed)
        return [(back[p["job"]], p["how"]) for p in as_json(rep).get("answers", [])], 1, rep.get("eval_count", 0)
    return run


H1, H2, H3 = warm(1), warm(2), warm(3)
HV = vote([H1, H2, H3], 2)


# ---------------------------------------------------------------- what Opus suggested and we had not tried
def letters(seed, calibrate):
    """One letter for each job, scored by probability; the bias is measured on made-up word soup from our own topics."""
    jobs = list(JUDGE)
    random.Random(seed).shuffle(jobs)
    tag = {"ABCDEFGHIJK"[i]: job for i, (_, job, _) in enumerate(jobs)}
    head = ("These are the jobs we can do:\n\n" + "\n".join(f"{'ABCDEFGHIJK'[i]}) {d}" for i, (_, _, d) in enumerate(jobs))
            + "\n\nWhich ONE job answers this question? Reply with only its letter.\n\nQuestion: {q}\n\nLetter:")

    def score(q):
        rep = ask(head.replace("{q}", q), num=1, top=20)
        top = {}
        for x in rep["logprobs"][0]["top_logprobs"]:
            top.setdefault(x["token"].strip().upper(), x["logprob"])
        floor = min(top.values()) - 1
        return {job: top.get(letter, floor) for letter, job in tag.items()}

    def run(q):
        s, calls = score(q), 1
        if calibrate:
            soup = [score(x) for x in ("tree order bus energy zone city", "year file note place record name", "n/a")]
            s = {j: s[j] - sum(x[j] for x in soup) / len(soup) for j in s}
        best = sorted(s, key=s.get, reverse=True)
        return [(best[0], " ".join(f"{j}:{s[j]:.1f}" for j in best[:3]))], calls, 1
    return run


L1, L2, L3 = (letters(n, False) for n in (1, 2, 3))
L4, L5, L6 = (letters(n, True) for n in (1, 2, 3))


def K1(q):
    """Real tool calling: the way the model was trained to call functions."""
    tools = [{"type": "function", "function": {"name": n, "description": d.split(")", 1)[1].strip(), "parameters":
              {"type": "object", "properties": {"of": {"type": "string"}}, "required": ["of"]}}} for n, _, d in FUNCTIONS]
    back = {n: j for n, j, _ in FUNCTIONS}
    body = {"model": MODEL, "stream": False, "think": False, "tools": tools,
            "options": {"temperature": 0, "seed": 0, "num_predict": 300, "num_ctx": 8192},
            "messages": [{"role": "system", "content": "Call the functions whose results the person wants to see. Usually one "
                          "call is enough. Use more only if the person asks for more than one answer. Don't answer in words."},
                         {"role": "user", "content": q}]}
    f = CACHE / (hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest() + ".json")
    if not f.exists():
        req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        f.write_text(json.dumps({"body": body, "reply": json.loads(urllib.request.urlopen(req, timeout=3000).read())}))
    reply = json.loads(f.read_text())["reply"]
    calls = [c["function"] for c in reply["message"].get("tool_calls") or []]
    return [(back.get(c["name"], "unknown"), json.dumps(c["arguments"])[:60]) for c in calls], 1, reply.get("eval_count", 0)


# ---------------------------------------------------------------- claims: the biggest hole on the fresh 40 (24 Nov)
def gate(q, yes_first=True):
    """Ask only: does the person want our judgement?"""
    lines = ["judge      They want to know if something is true, right, fair or safe to say or do.",
             "find_out   They want us to find something in the files or work something out.",
             "both       They want both."]
    prompt = ("Read what the person is asking. Don't answer it.\n\n" + "\n".join(lines if yes_first else lines[::-1])
              + f"\n\nQuestion: {q}\n\nReply as JSON.\nwant: one short sentence, what does the person want?\n"
              "kind: judge, find_out or both")
    return as_json(ask(prompt, obj(want=TEXT, kind={"type": "string", "enum": ["judge", "find_out", "both"]}))).get("kind", "find_out")


def gated(way, only_if_both_orders=False):
    """judge -> just the claim; both -> the claim and the other jobs; find_out -> the other jobs."""
    def run(q):
        kinds = [gate(q), gate(q, False)] if only_if_both_orders else [gate(q)]
        kind = kinds[0] if len(set(kinds)) == 1 else "unsure"
        parts, calls, tokens = way(q)
        others = [p for p in parts if p[0] != "true_or_false"]
        if kind == "judge":
            parts = [("true_or_false", "the claim question said judge")]
        elif kind == "both":
            parts = [("true_or_false", "the claim question said both")] + others
        elif kind == "find_out" and others:
            parts = others
        return parts, calls + len(kinds), tokens
    return run


J1 = gated(A5)                                     # 2 calls
J2 = gated(A5, True)                               # 3 calls: the claim question in both orders
J3 = gated(V1)                                     # 4 calls
J4 = gated(V1, True)                               # 5 calls


WAYS = {k: v for k, v in list(globals().items()) if re.fullmatch(r"[A-Z]\d+[a-z]?|GV|XV|HV", k) and callable(v)}


def main(names):
    sets = [n for n in names if n in ("train", "practice", "blind", "train_note")] or ["train", "practice"]
    for way in [n for n in names if n in WAYS]:
        for which in sets:
            t, rows = time.time(), []
            for name, q, must, may in questions(which):
                parts, calls, tokens = WAYS[way](q)
                got = {j for j, _ in parts}
                ok = set(must) <= got <= set(must) | set(may)
                rows.append(dict(name=name, must=must, got=sorted(got), parts=parts, ok=ok, has_all=set(must) <= got,
                                 first_ok=bool(parts) and parts[0][0] in must, calls=calls, tokens=tokens))
                print(f"{way} {name:4}{'ok   ' if ok else 'WRONG'} want {'+'.join(must):22} got "
                      + " | ".join(f"{j} ({w[:60]})" for j, w in parts), flush=True)
            print(f"=== {way} {which}: exact {sum(r['ok'] for r in rows)}/{len(rows)}   "
                  f"has every job {sum(r['has_all'] for r in rows)}   first is right {sum(r['first_ok'] for r in rows)}   "
                  f"most calls {max(r['calls'] for r in rows)}   {time.time() - t:.0f}s\n", flush=True)
            (ROOT / "outputs" / f"lab_{way}_{which}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
