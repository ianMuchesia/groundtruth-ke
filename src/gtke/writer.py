"""Submission writer (S0 step 2).

Turns a dictionary of answers into the exact Markdown file Zindi expects,
then checks it with the validator before saving. It refuses to save a file
the validator would reject.

predictions looks like:
    {
        "<question ID>": {
            "answer": "Total consumption rose by 1,964.06 GWh, or 8.07%.",
            "evidence": ["SRC_d0ba40e73d2c | Paakaupunkiseudun...xlsx, sheet Tulokset, cells Z9, AA9 | totals 2023 and 2024"],
        },
        ...
    }

Make the all-fallback probe file (submission 1) from the project root:
    python -m gtke.writer --test data/Test.csv --out outputs/submission_fallback.md
"""


import sys
from pathlib import Path

from gtke.submission import read_test_ids, validate

# Honest answer for questions the system cannot answer yet. Never blank (blank scores 0 and may break the file).
FALLBACK = "The supplied sources could not be analysed for this question by the current system version."


def clean_answer(text):
    """Make an answer safe for the file format.

    - Windows line endings become plain newlines.
    - A line starting with '#' would look like a heading (a new question, or a second
      '### Evidence'). We put a backslash in front: in Markdown '\\#' means a plain '#'
      character, so the words stay the same but it is no longer a heading.
    """
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    lines = []
    for line in text.split("\n"):
        if line.startswith("#"):
            line = "\\" + line
        lines.append(line)
    return "\n".join(lines)





def clean_evidence(item):
    """Make one evidence item a single line: collapse newlines/tabs/extra spaces, drop a leading '- '."""
    item = " ".join(str(item).split())
    if item.startswith("- "):
        item = item[2:]
    return item


def build_text(predictions, test_ids, fill_missing=True):
    """Build the whole submission text. Returns (text, list_of_IDs_that_got_the_fallback)."""
    unknown = set(predictions) - set(test_ids)
    if unknown:
        raise ValueError(f"{len(unknown)} prediction(s) for IDs not in Test.csv, e.g. {sorted(unknown)[:3]}")

    parts = ["# Submission\n"]
    used_fallback = []
    for qid in test_ids:  # always Test.csv order
        item = predictions.get(qid)
        if item is None:
            if not fill_missing:
                raise ValueError(f"no prediction for {qid}")
            item = {"answer": FALLBACK, "evidence": []}
        answer = clean_answer(item.get("answer", ""))
        if not answer:
            answer = FALLBACK
        if answer == FALLBACK:
            used_fallback.append(qid)
        evidence = [clean_evidence(e) for e in item.get("evidence", []) if e and str(e).strip()]
        parts.append(
            f"\n## {qid}\n\n{answer}\n\n### Evidence\n" + "".join(f"- {e}\n" for e in evidence)
        )
    return "".join(parts), used_fallback


def write_submission(predictions, test_ids, out_path, fill_missing=True):
    """Build, validate, and save. Raises ValueError instead of saving an invalid file."""
    text, used_fallback = build_text(predictions, test_ids, fill_missing)
    raw = text.encode("utf-8")  # UTF-8 without BOM; only '\n' line endings
    report = validate(raw, test_ids)
    if not report.ok:
        raise ValueError("refusing to write an invalid submission:\n" + "\n".join(report.errors[:10]))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(raw)
    return report, used_fallback


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="Write an all-fallback submission (the format/size probe).")
    p.add_argument("--test", default="data/Test.csv")
    p.add_argument("--out", default="outputs/submission_fallback.md")
    args = p.parse_args(argv)

    test_ids = read_test_ids(args.test)
    report, used_fallback = write_submission({}, test_ids, args.out)
    size = Path(args.out).stat().st_size
    print(f"Wrote {args.out}: {len(test_ids)} questions, {len(used_fallback)} fallback answers, {size:,} bytes")
    print(f"Validator: {len(report.errors)} errors, {len(report.warnings)} warnings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
