"""DL-004: list the separate things the person wants, then choose one job for each.

Run:  .venv/bin/python evals/read_parts.py practice
The exam is for when the prompts are final:  .venv/bin/python evals/read_parts.py exam
"""
import json
import sys
import time
import urllib.error

from read_30 import FORMS, PROMPTS, ROOT, Bar, ask, choose_job, form

PROMPTS["list"] = """Read the question. Don't answer it.
List the separate things the person wants to know.
Most questions want only one thing, some want two or three.
Units, rounding and file names are not separate things.

Question: {q}

Reply as JSON with one box.
things: a list, one short sentence for each thing"""
FORMS["list"] = form(things={"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 4})


def read_question(model, question):
    """([(thing, job, the model's own sentence), ...], number of calls)"""
    things = ask(model, "list", {"Question": question, "Context": ""})[0].get("things") or [question]
    calls, parts = 1, []
    for thing in things:
        # One thing: ask exactly as before. More: show the whole question, then point at this part.
        text = question if len(things) == 1 else f"{question}\nLook only at this part: {thing}"
        job, why = choose_job(model, text)
        calls += 1 if why.startswith("is_it_ok") else 2
        parts.append((thing, job, why))
    return parts, calls


def main(part, model):
    questions = json.loads((ROOT / "evals" / "questions30.json").read_text(encoding="utf-8"))[part]
    out = ROOT / "outputs" / f"parts_{part}_{time.strftime('%m%d_%H%M%S')}.json"
    out.parent.mkdir(exist_ok=True)
    bar, results = Bar(len(questions)), []
    try:
        for name, question, right in questions:
            bar.step(name)
            parts, calls = read_question(model, question)
            bar.done += 1
            want, got = set(right.split(", ")), {job for _, job, _ in parts}
            ok = got == want
            bar.print(f"\n{'OK   ' if ok else 'WRONG'} {name}  {question}")
            for thing, job, why in parts:
                bar.print(f"        {job:14} <- {thing}   [{why}]")
            if not ok:
                bar.print(f"        wanted {', '.join(sorted(want))}"
                          + (f"   MISSED {', '.join(sorted(want - got))}" if want - got else "")
                          + (f"   EXTRA {', '.join(sorted(got - want))}" if got - want else ""))
            results.append({"name": name, "question": question, "right": sorted(want), "parts": parts, "ok": ok,
                            "missed": sorted(want - got), "extra": sorted(got - want), "calls": calls})
            out.write_text(json.dumps({"model": model, "prompts": {k: PROMPTS[k] for k in ("list", "kind", "do")},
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
    one = [r for r in results if len(r["right"]) == 1]
    two = [r for r in results if len(r["right"]) > 1]
    print(f"\nOne-job questions     {sum(r['ok'] for r in one)}/{len(one)} right,"
          f"  cut into too many: {sum(len(r['parts']) > 1 for r in one)}")
    print(f"Two-job questions     {sum(r['ok'] for r in two)}/{len(two)} right,"
          f"  listed only one thing: {sum(len(r['parts']) == 1 for r in two)}")
    print(f"All                   {sum(r['ok'] for r in results)}/{len(results)}"
          f"   missed a job: {sum(bool(r['missed']) for r in results)}   added a job: {sum(bool(r['extra']) for r in results)}")
    print(f"Most calls for one question: {max(r['calls'] for r in results)}   {seconds:.0f} seconds. Saved in {out}")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("practice", "exam"):
        sys.exit("Say which one: practice or exam")
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "qwen3.5:2b")
