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