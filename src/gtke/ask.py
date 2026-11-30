"""The simplest shape, end to end: 'how many ... ?' -> finder conditions -> count, one answer per file. No model.

The finder's conditions are grouped by file, and each file is counted with record_ops.count_rows,
so every number comes with its rows and notes (evidence). If the finder finds nothing, the answer is {}:
this code never guesses 'all rows'; deciding that is the job of step 1 (jobs).
"""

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