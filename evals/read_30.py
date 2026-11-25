"""DL-004: can the model choose the right job? Our own 30 questions: 10 practice, 20 exam.

Run:  .venv/bin/python evals/read_30.py practice
The exam is for when the prompt is final:  .venv/bin/python evals/read_30.py exam
"""
import json
import sys
import time
import urllib.error

from read_train9 import FORMS, MENU, PROMPTS, ROOT, Bar, ask, choice, form

# Step 1: is it a claim to check? This is asked first, on its own.
PROMPTS["kind"] = """Read what the person is asking. Don't answer it.

tell_me    They want us to find something out and give it to them.
is_it_ok   They want to know if something is true, fair or okay to say.

Question: {q}

Reply as JSON with two boxes.
want: one short sentence, what does the person want from us?
kind: tell_me or is_it_ok"""
FORMS["kind"] = form(want={"type": "string"}, kind=choice("tell_me", "is_it_ok"))


# Step 2: the menu, now without true_or_false.
JOBS = [job for job in MENU if job != "true_or_false"]
lines = PROMPTS["do"].splitlines()
PROMPTS["do"] = "\n".join(line for line in lines if not line.startswith("true_or_false"))
PROMPTS["do"] = PROMPTS["do"].replace(
    "Choose the ONE main job we must do to answer it. Choose only one.",
    "First write one short sentence: how would you work out the answer?\nThen choose the ONE main job. Choose only one.")
PROMPTS["do"] += """

Reply as JSON with two boxes.
plan: your short sentence
job: one word from the list above"""
for old, new in [("Count how many there are.", "Go through a list and count the rows that fit."),
                 ("Add numbers together.", "Add up numbers that are already written in the file."),
                 ("Compare two numbers.", "Find the gap between two numbers, as an amount or a percent.")]:
    PROMPTS["do"] = PROMPTS["do"].replace(old, new)

FORMS["do"] = form(plan={"type": "string"}, job=choice(*JOBS))



def choose_job(model, question):
    """(the job, what the first prompt said)"""
    row = {"Question": question, "Context": ""}
    first = ask(model, "kind", row)[0]
    kind = first.get("kind", "nothing")
    if kind == "is_it_ok":
        return "true_or_false", kind + " | " + first.get("want", "")

    answer = ask(model, "do", row)[0]
    return answer.get("job", "nothing"), kind + " | " + answer.get("plan", "")



def main(part, model):
    questions = json.loads((ROOT / "evals" / "questions30.json").read_text(encoding="utf-8"))[part]
    out = ROOT / "outputs" / f"read30_{part}_{time.strftime('%m%d_%H%M%S')}.json"
    out.parent.mkdir(exist_ok=True)
    bar, results = Bar(len(questions)), []
    try:
        for name, question, right in questions:
            bar.step(name)
            said, kind = choose_job(model, question)
            bar.done += 1
            results.append({"name": name, "question": question, "right": right, "kind": kind, "said": said,
                            "ok": said == right})
            bar.print(f"{'OK   ' if said == right else 'WRONG'} {name:4} {question[:70]:70}  {kind} -> {said}"
                      + ("" if said == right else f", we wanted {right}"))
            out.write_text(json.dumps({"model": model, "prompts": {"kind": PROMPTS["kind"], "do": PROMPTS["do"]},
                                       "results": results}, indent=1, ensure_ascii=False), encoding="utf-8")
    except urllib.error.URLError as e:
        bar.close()
        sys.exit(f"Can't reach Ollama or the model '{model}' ({e}). Is it running? Try: ollama list")
    except KeyboardInterrupt:
        bar.close()
        print("Stopped early.")
        return
    seconds = time.time() - bar.t0
    bar.close()
    print("\nJOB            RIGHT   TIMES SAID")
    jobs = sorted({r["right"] for r in results} | {r["said"] for r in results})
    for job in jobs:
        wanted = [r for r in results if r["right"] == job]
        said = sum(r["said"] == job for r in results)
        print(f"{job:14} {sum(r['ok'] for r in wanted)}/{len(wanted)}     {said}")
    print(f"\nSCORE {sum(r['ok'] for r in results)}/{len(results)}   {seconds:.0f} seconds. Saved in {out}")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("practice", "exam"):
        sys.exit("Say which one: practice or exam")
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "qwen3.5:2b")
