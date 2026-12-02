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



# ---- Direction (DL-006 follow-up): high = most / biggest / latest, low = fewest / smallest / earliest. ----
# qwen W3: 3 asks with the order and wording changed, keep what 2 of 3 say. Measured in evals/direction.py:
# top_group 29/29, all 83/87; the 4 misses were 'oldest' on dates (fixed later by naming the column).
from collections import Counter

from gtke import llm

DIRECTION_WORDS = [
    {"high": "the one with the MOST, or the biggest / highest / longest / latest value",
     "low": "the one with the FEWEST, or the smallest / lowest / shortest / earliest value"},
    {"high": "the top one: the largest amount or the greatest value",
     "low": "the bottom one: the smallest amount or the least value"},
]
DIRECTION_ASKS = [(("high", "low"), DIRECTION_WORDS[0]), (("low", "high"), DIRECTION_WORDS[0]),
                  (("high", "low"), DIRECTION_WORDS[1])]


def pick_direction(question, choose=None):
    """'high' or 'low'. choose is the qwen door (llm.choose); tests pass a fake one."""
    choose = choose or llm.choose
    said = []
    for order, words in DIRECTION_ASKS:
        menu = "\n".join(f"{o:5} {words[o]}" for o in order)
        said.append(choose(f"A question asks for one end of a list, sorted by size or by how many.\n\n{menu}\n\n"
                           f"Question: {question}\n\nWhich end does it want? Reply as JSON. side: one word from the list above.",
                           "side", order))
    return Counter(said).most_common(1)[0][0]





# ---- Parts (2 Dec): does the question need the calculator, the judge, or both? 0 qwen calls. ----
# Judge if the claim catcher says so (SetFit, evals/train_parts.py: 25/26 and 10/10 found, 0-1 false alarms)
# OR the way picker says 'other' (nothing to calculate: a question about the documents).
# Measured on 120 judgement questions: catcher alone 83, catcher OR other 113 (94%).
PARTS_MODEL = Path(os.environ.get("GTKE_PARTS_MODEL",
                                  Path(__file__).resolve().parents[2] / "outputs" / "models" / "parts_setfit"))
_PARTS = []


def has_claim(question):
    """True when the claim catcher sees a judgement part ('can I say...?', 'does that prove...?')."""
    if not _PARTS:
        import joblib
        from sentence_transformers import SentenceTransformer
        _PARTS.extend([SentenceTransformer(str(PARTS_MODEL), device="cpu"), joblib.load(PARTS_MODEL / "model_head.pkl")])
    body, head = _PARTS
    return bool(int(head.predict(body.encode([question]))[0]))


def parts(question):
    """{'way': count / mean / ... / other, 'calculate': bool, 'judge': bool}."""
    way = pick_way(question)
    return {"way": way, "calculate": way != "other", "judge": has_claim(question) or way == "other"}