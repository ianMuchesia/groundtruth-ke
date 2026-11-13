"""Tests for the submission validator (S0 step 1).

The validator must accept a good file and reject 10 kinds of broken file.
The fault tests use 3 made-up IDs, so they need no Test data.
Run from the project root:  pytest -q tests/test_submission.py
"""
from pathlib import Path

import pytest

from gtke.submission import read_test_ids, validate, validate_file

IDS = ["id-aaa", "id-bbb", "id-ccc"]



def good_text(ids=IDS):
    """A small, valid submission for the given IDs."""
    parts = ["# Submission\n"]
    for qid in ids:
        parts.append(f"\n## {qid}\n\nThe answer for {qid} is 42.\n\n### Evidence\n- SRC_000000000000 | file.csv, row 1 | the value\n")
    return "".join(parts)


def check(text_or_bytes, ids=IDS, **kw):
    raw = text_or_bytes if isinstance(text_or_bytes, bytes) else text_or_bytes.encode("utf-8")
    return validate(raw, ids, **kw)











# ---- the good case ----------------------------------------------------------

def test_good_file_passes():
    report = check(good_text())
    assert report.ok, report.errors


def test_real_sample_submission_structure_passes():
    root = Path(__file__).resolve().parents[1]
    sample, test_csv = root / "data/SampleSubmission.md", root / "data/Test.csv"
    if not sample.exists() or not test_csv.exists():
        pytest.skip("competition data not present")
    report = validate_file(sample, test_csv)
    assert report.ok, report.errors[:5]
    assert len(read_test_ids(test_csv)) == 600
    # The sample still has placeholder answers, which are warnings, not errors.
    assert any("placeholder" in w for w in report.warnings)
    
    
    
    
    
    
    
# ---- the 10 seeded faults --------------------------------------------------

def test_fault_missing_id():
    report = check(good_text(["id-aaa", "id-ccc"]))
    assert any("missing ID" in e for e in report.errors)


def test_fault_duplicate_id():
    report = check(good_text(["id-aaa", "id-bbb", "id-bbb", "id-ccc"]))
    assert any("duplicate ID" in e for e in report.errors)


def test_fault_wrong_order():
    report = check(good_text(["id-bbb", "id-aaa", "id-ccc"]))
    assert any("not in Test.csv order" in e for e in report.errors)


def test_fault_blank_answer():
    text = good_text().replace("The answer for id-bbb is 42.", "")
    report = check(text)
    assert any("id-bbb: blank answer" in e for e in report.errors)


def test_fault_heading_inside_answer():
    text = good_text().replace("The answer for id-bbb is 42.", "The answer is:\n## 42")
    report = check(text)
    assert not report.ok
    assert any("unknown ID" in e for e in report.errors)


def test_fault_multiline_evidence():
    text = good_text().replace("| the value\n", "| the value\ncontinues on a second line\n", 1)
    report = check(text)
    assert any("multi-line evidence" in e for e in report.errors)


def test_fault_bom():
    report = check(b"\xef\xbb\xbf" + good_text().encode("utf-8"))
    assert any("BOM" in e for e in report.errors)


def test_fault_crlf():
    report = check(good_text().replace("\n", "\r\n"))
    assert any("line endings" in e for e in report.errors)


def test_fault_oversize():
    report = check(good_text(), max_bytes=100, warn_bytes=50)
    assert any("over the" in e for e in report.errors)


def test_fault_unknown_id():
    report = check(good_text(["id-aaa", "id-bbb", "id-zzz"]))
    assert any("'id-zzz': unknown ID" in e for e in report.errors)