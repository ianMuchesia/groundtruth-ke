"""Submission validator (S0 step 1).

Checks a Markdown submission file before it is uploaded to Zindi, so a broken
file never wastes one of our 22 uploads.

Expected layout (from SampleSubmission.md):

    # Submission

    ## <question ID>

    <answer text>

    ### Evidence
    - SOURCE_ID | locator | supported claim

Run from the project root:
    python -m gtke.submission data/SampleSubmission.md --test data/Test.csv
    
"""

import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path

MAX_BYTES = 250_000    # hard limit we enforce (a participant reported 256 KiB; unconfirmed)
WARN_BYTES = 230_000   # warn when getting close
PLACEHOLDER = "Write your answer here."
BOM = b"\xef\xbb\xbf"



@dataclass
class Report:
    errors: list = field(default_factory=list)    # file must NOT be uploaded
    warnings: list = field(default_factory=list)  # uploadable, but look at these

    @property
    def ok(self):
        return not self.errors


def read_test_ids(test_csv_path):
    """Question IDs from Test.csv, in file order."""
    with open(test_csv_path, encoding="utf-8", newline="") as f:
        return [row["ID"] for row in csv.DictReader(f)]
    
    
    

def split_blocks(text):
    """Split the file into (question_id, lines) pairs, one per '## ' heading.

    Only lines starting with exactly '## ' (two hashes and a space) start a block.
    '# Submission' and '### Evidence' do not, because their third character is
    not a space.
    """
    blocks = []
    for line in text.split("\n"):
        if line.startswith("## "):
            blocks.append((line[3:].strip(), []))
        elif blocks:
            blocks[-1][1].append(line)
    return blocks





def check_block(qid, lines, report):
    """Check one question's answer and evidence."""
    evidence_headings = [i for i, line in enumerate(lines) if line.strip() == "### Evidence"]
    if len(evidence_headings) != 1:
        report.errors.append(f"{qid}: expected exactly one '### Evidence' heading, found {len(evidence_headings)}")
        return
    cut = evidence_headings[0]

    answer = "\n".join(lines[:cut]).strip()
    if not answer:
        report.errors.append(f"{qid}: blank answer")
    elif answer == PLACEHOLDER:
        report.warnings.append(f"{qid}: answer is still the template placeholder")

    items = [line for line in lines[cut + 1:] if line.strip()]
    if not items:
        report.warnings.append(f"{qid}: no evidence lines")
    for line in items:
        if not line.startswith("- "):
            # A line that is not a new '- ' item means an evidence item was broken over two lines.
            report.errors.append(f"{qid}: evidence line does not start with '- ' (multi-line evidence?): {line[:60]!r}")
            
            
            
            
            
            
            
def validate(raw, expected_ids, max_bytes=MAX_BYTES, warn_bytes=WARN_BYTES):
    """Validate submission file bytes against the expected Test IDs. Returns a Report."""
    report = Report()

    # --- whole-file checks ------------------------------------------------
    size = len(raw)
    if size > max_bytes:
        report.errors.append(f"file is {size:,} bytes, over the {max_bytes:,} limit")
    elif size > warn_bytes:
        report.warnings.append(f"file is {size:,} bytes, close to the {max_bytes:,} limit")
    if raw.startswith(BOM):
        report.errors.append("file starts with a UTF-8 BOM; save as UTF-8 without BOM")
        raw = raw[len(BOM):]
    if b"\r" in raw:
        report.errors.append("file contains Windows line endings (\\r); use LF (\\n) only")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        report.errors.append(f"file is not valid UTF-8: {e}")
        return report
    text = text.replace("\r", "")

    if not text.startswith("# Submission"):
        report.errors.append("first line must be '# Submission'")

    # --- ID checks --------------------------------------------------------
    blocks = split_blocks(text)
    found = [qid for qid, _ in blocks]
    expected_set = set(expected_ids)

    seen = set()
    for qid in found:
        if qid in seen:
            report.errors.append(f"{qid}: duplicate ID")
        seen.add(qid)
    for qid in found:
        if qid not in expected_set:
            report.errors.append(f"{qid!r}: unknown ID (not in Test.csv); possibly a '## ' line inside an answer")
    for qid in expected_ids:
        if qid not in seen:
            report.errors.append(f"{qid}: missing ID")

    # Order only makes sense when the set of IDs is right.
    if set(found) == expected_set and len(found) == len(expected_ids) and found != list(expected_ids):
        first_bad = next(i for i, (a, b) in enumerate(zip(found, expected_ids)) if a != b)
        report.errors.append(f"IDs not in Test.csv order (first difference at position {first_bad + 1})")

    # --- per-question checks ---------------------------------------------
    for qid, lines in blocks:
        check_block(qid, lines, report)

    return report




def validate_file(submission_path, test_csv_path):
    raw = Path(submission_path).read_bytes()
    return validate(raw, read_test_ids(test_csv_path))


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="Validate a Zindi submission file.")
    p.add_argument("submission")
    p.add_argument("--test", default="data/Test.csv")
    args = p.parse_args(argv)

    report = validate_file(args.submission, args.test)
    for w in report.warnings[:20]:
        print("WARNING:", w)
    if len(report.warnings) > 20:
        print(f"... and {len(report.warnings) - 20} more warnings")
    for e in report.errors:
        print("ERROR:", e)
    print(f"\n{len(report.errors)} errors, {len(report.warnings)} warnings ->",
          "OK to upload" if report.ok else "DO NOT UPLOAD")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())