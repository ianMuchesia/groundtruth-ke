"""DL-004: the model reads the 9 Train questions in small steps. It does not answer them.

Run:  .venv/bin/python evals/read_train9.py
"""
import csv
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "read_train9.json"
URL = os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/generate"

MENU = ["look_up", "count", "repeats", "missing", "days", "area", "distance", "add", "compare", "divide", "true_or_false"]


PROMPTS = {
    "report": """Read the question and the note. Don't answer anything.
Should we use the numbers as they appear on the page, or the full numbers stored in the file?
How many decimal places should we give?
If they don't say, write "not said".

Question: {q}
Note: {c}""",

    "about": """Read the question. Don't answer it.
What is being measured or counted?
Which places, groups or things is the person asking about?

Question: {q}""",

    "do": """Someone asked the question below. Don't answer it.
Choose the ONE main job we must do to answer it. Choose only one.


look_up        Find something that is already written in the file.
count          Count how many there are.
repeats        Find anything that appears more than once.
missing        Find what is in one list but not in the other.
days           Work out how many days are between two dates.
area           Work out how big a place is.
distance       Work out how far apart two places are.
add            Add numbers together.
compare        Compare two numbers.
divide         Work out how much there is for each one.
true_or_false  Say if something a person said is true.

Question: {q}""",


    "say": """Read the question. Don't answer it.
We are going to compare two numbers. How should we say the answer?

number     Like "10 bob more"
percent    Like "25% more"
both

Question: {q}""",
}


def choice(*options):
    return {"type": "string", "enum": list(options)}


def form(**boxes):
    return {"type": "object", "properties": boxes, "required": list(boxes)}


FORMS = {
    "report": form(numbers=choice("as they appear", "full stored numbers", "not said"),
                   decimals=choice("0", "1", "2", "3", "4", "not said")),
    "about": form(measured={"type": "string"}, asking_about={"type": "array", "items": {"type": "string"}}),
    "do": form(steps={"type": "array", "items": choice(*MENU), "minItems": 1, "maxItems": 1}),

    "say": form(say=choice("number", "percent", "both")),
}

SHOWS = {"report": "how to report", "about": "what is it about", "do": "what do we do", "say": "how to say it"}

# The right answers, written before the run. "do" must be there; "ok_too" may be there; anything else is wrong.
# A box that is left out is not marked.
RIGHT = {
    "06ffb5b9": dict(do=["area"], codes=["1912/A1"], files=["zones-2026-06-23.geojson"],
                     things=[["1912/A1"]], numbers="not said", decimals="2"),
    "0840316b": dict(do=["true_or_false"], years=["2022"], things=[["metropolitan"], ["non-metropolitan"]],

                     numbers="as they appear", decimals="2"),
    "0b7af6de": dict(do=["compare"], ok_too=["check"], say="both", years=["2023", "2024"],
                     things=[["metropolitan"]], numbers="full stored numbers", decimals="2"),
    "1bbb3964": dict(do=["missing", "repeats"], files=["csv", "geopackage"]),
    "1d78cef6": dict(do=["look_up", "days"], codes=["TPO453"], files=["trees-dataset-2026-06-23.csv"]),
    "2e0fb2b9": dict(do=["compare"], say="percent", years=["2019", "2025"],
                     things=[["London"], ["rest of England", "England outside London"]],
                     numbers="as they appear", decimals="2"),
    "3d9a1704": dict(do=["compare"], say="percent", years=["2024"], things=[["Helsinki"], ["Espoo"]],
                     numbers="full stored numbers", decimals="2"),
    "41108499": dict(do=["divide"], ok_too=["look_up"], years=["2025"], things=[["England"]],
                     numbers="as they appear"),
    "4abd19dd": dict(do=["compare"], say="both", years=["2023", "2024"],
                     things=[["Helsinki"], ["Espoo"], ["Vantaa"]], numbers="full stored numbers", decimals="2"),
}


def code_first(question):
    """Years, file names and codes that are written in the question. No model."""
    names = re.findall(r"[\w-]+\.(?:csv|geojson|json|gpkg|gml|xlsx|xls|ods|pdf|tif|laz|zip)\b", question, re.I)
    rest = question
    for n in names:
        rest = rest.replace(n, " ")
    kinds = re.findall(r"\b(?:csv|geojson|geopackage|xlsx|ods|pdf|shapefile)\b", rest, re.I)
    codes = [w for w in re.findall(r"[A-Za-z0-9]+(?:/[A-Za-z0-9]+)*", rest)
             if re.search(r"\d", w) and re.search(r"[A-Za-z]", w)]
    for c in codes:
        rest = rest.replace(c, " ")
    years = re.findall(r"\b(?:19|20)\d\d\b", rest)
    return {"years": sorted(set(years)), "files": names + [k.lower() for k in kinds], "codes": codes}


class Bar:
    """A line that keeps moving, so you can see it is alive."""

    def __init__(self, total):
        self.total, self.done, self.t0, self.label, self.on = total, 0, time.time(), "starting", True
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._tick, daemon=True)
        self.thread.start()

    def _draw(self):
        full = round(24 * self.done / self.total)
        now = time.time() - self.t0
        left = f"about {now / self.done * (self.total - self.done):.0f}s left" if self.done else "loading the model"
        sys.stdout.write(f"\r\033[K[{'#' * full}{'.' * (24 - full)}] {self.done}/{self.total}  {self.label}  "
                         f"{now:.0f}s, {left}")
        sys.stdout.flush()

    def _tick(self):
        while self.on:
            with self.lock:
                self._draw()
            time.sleep(0.5)

    def step(self, label):
        self.label = label

    def print(self, text):
        with self.lock:
            sys.stdout.write("\r\033[K" + text + "\n")
            self._draw()

    def close(self):
        self.on = False
        self.thread.join()
        sys.stdout.write("\r\033[K")


def ask(model, step, row):
    prompt = PROMPTS[step].format(q=row["Question"], c=row["Context"])
    body = {"model": model, "prompt": prompt, "stream": False, "think": False, "format": FORMS[step],
            "options": {"temperature": 0, "seed": 0, "num_predict": 250}}
    request = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    reply = json.loads(urllib.request.urlopen(request, timeout=600).read())
    try:
        return json.loads(reply["response"]), reply.get("eval_count", 0)
    except json.JSONDecodeError:
        return {}, reply.get("eval_count", 0)


def mark(got, right):
    """{box: True/False} for every box we have a right answer for."""
    m = {}
    for box in ("years", "files", "codes"):
        if box in right:
            m[box] = {x.lower() for x in right[box]} == {x.lower() for x in got[box]}
    if "things" in right:
        said = " | ".join(got.get("asking_about", [])).lower()
        m["things"] = all(any(n.lower() in said for n in names) for names in right["things"])
    for box in ("numbers", "decimals"):
        if box in right:
            m[box] = got.get(box) == right[box]
    steps = set(got.get("steps", []))
    m["do"] = bool(steps) and steps <= set(right["do"])

    if "say" in right:
        m["say"] = got.get("say") == right["say"]
    return m


def main(model):
    rows = [r for r in csv.DictReader(open(ROOT / "data" / "Train.csv", encoding="utf-8-sig")) if r["ID"][:8] in RIGHT]
    bar, results = Bar(4 * len(rows)), []
    try:
        for n, row in enumerate(rows, 1):
            got, calls, words = code_first(row["Question"]), 0, 0
            for step in ("report", "about", "do", "say"):
                bar.step(f"Q{n}: {SHOWS[step]}")
                if step != "say" or "compare" in got.get("steps", []):
                    answer, used = ask(model, step, row)
                    got.update(answer)
                    calls, words = calls + 1, words + used
                bar.done += 1
            right = RIGHT[row["ID"][:8]]
            marks = mark(got, right)
            wrong = [box for box, good in marks.items() if not good]
            bar.print(f"\nQ{n}. {row['Question'][:110]}...")
            bar.print(f"   model: {', '.join(got.get('steps', []))}   say: {got.get('say', '-')}   "
                      f"about: {got.get('measured', '?')} / {got.get('asking_about', [])}")
            bar.print(f"   we wanted: {', '.join(right['do'])}   say: {right.get('say', '-')}   "
                      + ("ALL RIGHT" if not wrong else "WRONG: " + ", ".join(wrong)))
            results.append({"id": row["ID"], "question": row["Question"], "got": got, "right": right, "marks": marks,
                            "calls": calls, "tokens": words})
            OUT.parent.mkdir(exist_ok=True)
            OUT.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    except urllib.error.URLError as e:
        bar.close()
        sys.exit(f"Can't reach Ollama or the model '{model}' ({e}). Is it running? Try: ollama list")
    except KeyboardInterrupt:
        bar.close()
        print(f"Stopped. {len(results)} questions are saved in {OUT}")
        return
    seconds = time.time() - bar.t0
    bar.close()
    print("\nBOX        RIGHT")
    for box in ("years", "files", "codes", "things", "numbers", "decimals", "do", "say"):
        marks = [r["marks"][box] for r in results if box in r["marks"]]
        print(f"{box:10} {sum(marks)}/{len(marks)}")
    print(f"\n{sum(r['calls'] for r in results)} calls, {seconds:.0f} seconds. Saved in {OUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "qwen3.5:2b")
