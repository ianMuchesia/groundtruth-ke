"""The simplest shape, end to end: 'how many ... ?' -> finder conditions -> count, one answer per file. No model.

The finder's conditions are grouped by file, and each file is counted with record_ops.count_rows,
so every number comes with its rows and notes (evidence). If the finder finds nothing, the answer is {}:
this code never guesses 'all rows'; deciding that is the job of step 1 (jobs).
"""
import os
from pathlib import Path
from gtke import finder
from gtke.record_ops import count_rows


def count(question, card):
    """{file: Fact} for a counting question."""
    by_file = {}
    for c in finder.conditions(question, card):
        by_file.setdefault(c["file"], []).append(c)
    return {file: count_rows(finder._records(file), conds) for file, conds in by_file.items()}



# ---- Which way to calculate, from the question's words. Code only, like NegEx. ----
# Checked in this order: 'how many different' must be distinct, not count; 'range' before max / min.
# 'most' / 'fewest' are left out on purpose: 'which street has the most trees' is grouping (next piece).
WAYS = [
    ("range", ["range", "difference between the tallest", "difference between the largest", "difference between the highest"]),
    ("distinct", ["different", "distinct", "unique", "how many kinds", "how many types"]),
    ("mean", ["average", "mean"]),
    ("max", ["tallest", "largest", "highest", "biggest", "maximum", "widest"]),
    ("min", ["shortest", "smallest", "lowest", "minimum", "narrowest"]),
    ("count", ["how many", "number of", "count"]),
]


def way(question):
    """'mean', 'max', 'min', 'range', 'distinct', 'count', or None if no word fits (never a guess)."""
    q = finder.words(question)
    for name, phrases in WAYS:
        if any(finder.words(p) in q for p in phrases):
            return name
    return None




# ---- The way picker (DL-006): SetFit trained on 232 made-up questions (Gemini + ChatGPT, no Test). ----
# Trained on Colab by evals/train_ways.py. Here it only loads: sentence-transformers + the scikit-learn head.
# The word list way() above stays as a cross-check; qwen's second opinion is added when the path is joined.
WAY_MODEL = Path(os.environ.get("GTKE_WAY_MODEL",
                                Path(__file__).resolve().parents[2] / "outputs" / "models" / "ways_setfit"))
_PICKER = []


def pick_way(question):
    """count, distinct, mean, max, min, range, top_group or other. Always answers (it was trained on 8 ways)."""
    if not _PICKER:
        import joblib
        from sentence_transformers import SentenceTransformer
        _PICKER.extend([SentenceTransformer(str(WAY_MODEL), device="cpu"), joblib.load(WAY_MODEL / "model_head.pkl")])
    body, head = _PICKER
    return str(head.predict(body.encode([question]))[0])