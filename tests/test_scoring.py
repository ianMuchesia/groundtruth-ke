"""Tests for the score calculator (S0 step 3).

Must reproduce the five toy scores in StarterNotebook cell 14, and add up
questions the way Zindi does (case -> domain -> equal thirds).
Run from the project root:  pytest -q tests/test_scoring.py
"""
from pathlib import Path

import pytest

from gtke.scoring import aggregate, part_score, question_score, question_weights, read_questions


# ---- the five toy scores from StarterNotebook cell 14 ----------------------

@pytest.mark.parametrize(
    "parts, expected",
    [
        ([(1, 1), (1, 1)], 1.0),        # correct + supported
        ([(1, 0.5), (1, 0.5)], 0.9),    # correct, incomplete support
        ([(1, 0), (1, 0)], 0.8),        # correct, no evidence
        ([(1, 1), (0, 0)], 0.5),        # one of two facts, supported
        ([(0, 1), (0, 1)], 0.0),        # wrong answer, cited: evidence cannot rescue it
    ],
)
def test_notebook_toy_scores(parts, expected):
    assert question_score(parts) == pytest.approx(expected)


def test_marks_must_be_0_half_or_1():
    with pytest.raises(ValueError):
        part_score(0.7, 1)
    with pytest.raises(ValueError):
        question_score([])


# ---- adding questions up ----------------------------------------------------

def q(qid, case, domain):
    return {"ID": qid, "Case_ID": case, "Domain": domain, "Source_IDs": "[]"}


QUESTIONS = [
    q("t1", "caseA", "transport"),                    # transport: 1 case with 1 question
    q("b1", "caseB", "buildings_energy"),             # buildings: case B has 2 questions,
    q("b2", "caseB", "buildings_energy"),
    q("b3", "caseC", "buildings_energy"),             #            case C has 1 question
    q("g1", "caseD", "urban_greenery"),
]


def test_case_then_domain_then_thirds():
    scores = {"t1": 1.0, "b1": 1.0, "b2": 0.0, "b3": 1.0, "g1": 0.0}
    total, by_domain = aggregate(scores, QUESTIONS)
    assert by_domain["transport"] == pytest.approx(1.0)
    assert by_domain["buildings_energy"] == pytest.approx((0.5 + 1.0) / 2)   # case B = 0.5, case C = 1.0
    assert by_domain["urban_greenery"] == pytest.approx(0.0)
    assert total == pytest.approx((1.0 + 0.75 + 0.0) / 3)


def test_missing_score_counts_as_zero():
    total, _ = aggregate({}, QUESTIONS)
    assert total == 0.0


def test_weights_add_up_to_one_and_match_aggregate():
    w = question_weights(QUESTIONS)
    assert sum(w.values()) == pytest.approx(1.0)
    assert w["t1"] == pytest.approx(1 / 3)          # alone in its case and its domain
    assert w["b1"] == pytest.approx(1 / 3 / 2 / 2)  # 2 cases in domain, 2 questions in case
    scores = {"t1": 0.2, "b1": 0.9, "b2": 0.4, "b3": 0.7, "g1": 0.5}
    total, _ = aggregate(scores, QUESTIONS)
    assert sum(w[k] * scores[k] for k in scores) == pytest.approx(total)


def test_mixed_domain_case_switch():
    qs = [q("x1", "caseM", "transport"), q("x2", "caseM", "transport"), q("x3", "caseM", "urban_greenery"),
          q("b1", "caseB", "buildings_energy")]
    split = question_weights(qs, split_mixed_cases=True)
    whole = question_weights(qs, split_mixed_cases=False)
    assert split["x3"] == pytest.approx(1 / 3)     # its own greenery unit
    assert whole["x3"] == pytest.approx(1 / 2 / 3)  # counted inside the transport case; only 2 domains left
    assert sum(split.values()) == pytest.approx(1.0)
    assert sum(whole.values()) == pytest.approx(1.0)


def test_real_test_weights():
    test_csv = Path(__file__).resolve().parents[1] / "data/Test.csv"
    if not test_csv.exists():
        pytest.skip("competition data not present")
    questions = read_questions(test_csv)
    w = question_weights(questions)
    assert len(w) == 600
    assert sum(w.values()) == pytest.approx(1.0)
    assert max(w.values()) / min(w.values()) > 10   # some questions are worth far more than others