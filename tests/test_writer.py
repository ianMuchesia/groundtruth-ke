"""Tests for the submission writer (S0 step 2).

The writer's output must always pass the validator, even when the answers are messy.
Run from the project root:  pytest -q tests/test_writer.py
"""
from pathlib import Path

import pytest

from gtke.submission import read_test_ids, validate
from gtke.writer import FALLBACK, build_text, write_submission

IDS = ["id-aaa", "id-bbb", "id-ccc"]


def good_predictions():
    return {
        qid: {"answer": f"The answer for {qid} is 42.", "evidence": ["SRC_000000000000 | file.csv, row 1 | the value"]}
        for qid in IDS
    }


def test_output_passes_validator(tmp_path):
    out = tmp_path / "sub.md"
    report, used_fallback = write_submission(good_predictions(), IDS, out)
    assert report.ok
    assert used_fallback == []
    assert validate(out.read_bytes(), IDS).ok


def test_missing_answers_get_honest_fallback(tmp_path):
    preds = good_predictions()
    del preds["id-bbb"]
    report, used_fallback = write_submission(preds, IDS, tmp_path / "sub.md")
    assert report.ok
    assert used_fallback == ["id-bbb"]
    assert FALLBACK in (tmp_path / "sub.md").read_text(encoding="utf-8")


def test_blank_answer_becomes_fallback():
    preds = good_predictions()
    preds["id-aaa"]["answer"] = "   "
    text, used_fallback = build_text(preds, IDS)
    assert used_fallback == ["id-aaa"]
    assert validate(text.encode("utf-8"), IDS).ok


def test_heading_inside_answer_is_neutralised():
    preds = good_predictions()
    preds["id-bbb"]["answer"] = "The answer is:\n## 42\n### Evidence"
    text, _ = build_text(preds, IDS)
    assert validate(text.encode("utf-8"), IDS).ok
    assert "\n\\## 42\n" in text   # same words, escaped with a backslash


def test_multiline_evidence_is_flattened():
    preds = good_predictions()
    preds["id-ccc"]["evidence"] = ["SRC_000000000000 | file.csv,\nrow 1 |\tthe value"]
    text, _ = build_text(preds, IDS)
    assert "- SRC_000000000000 | file.csv, row 1 | the value\n" in text
    assert validate(text.encode("utf-8"), IDS).ok


def test_windows_line_endings_are_removed():
    preds = good_predictions()
    preds["id-aaa"]["answer"] = "Line one.\r\nLine two."
    text, _ = build_text(preds, IDS)
    assert "\r" not in text
    assert validate(text.encode("utf-8"), IDS).ok


def test_unknown_id_is_refused():
    preds = good_predictions()
    preds["id-zzz"] = {"answer": "x", "evidence": []}
    with pytest.raises(ValueError):
        build_text(preds, IDS)


def test_output_follows_test_order_not_dict_order():
    preds = good_predictions()
    reordered = {qid: preds[qid] for qid in reversed(IDS)}
    text, _ = build_text(reordered, IDS)
    positions = [text.index(f"## {qid}") for qid in IDS]
    assert positions == sorted(positions)


def test_full_fallback_file_for_real_test_ids(tmp_path):
    test_csv = Path(__file__).resolve().parents[1] / "data/Test.csv"
    if not test_csv.exists():
        pytest.skip("competition data not present")
    test_ids = read_test_ids(test_csv)
    out = tmp_path / "fallback.md"
    report, used_fallback = write_submission({}, test_ids, out)
    assert report.ok
    assert len(used_fallback) == 600
    assert out.stat().st_size < 230_000