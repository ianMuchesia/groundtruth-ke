"""Step 2 of the path: which values from the files does the question mention? Code only, no model.

For every column on the card, take the values written in the file and look for them in the question,
as whole words, ignoring letter case and a plural 's'. Two kinds of match:
  whole  the whole value is in the question:                    'Griffith Avenue', 'London Plane'
  head   the value without its bracket or short ending is:      'Poor (Low Vitality/...)' -> 'Poor', 'Lime spp' -> 'Lime'
Different spellings are never merged ('Malahide Rd' is not 'Malahide Road'): Analysis.md for Dublin says so,
and guessing would be worse. Values that are only numbers, or shorter than 4 letters, are skipped.
"""

import re

from gtke import cards
from gtke.records import read_records

_FILES, _VALUES = {}, {}


def _records(file):
    if file not in _FILES:
        _FILES[file] = read_records(cards.path_of(file))[""]
    return _FILES[file]


def values(card, file, column):
    """The different values of one column, as written (each file is read once)."""
    key = (card["family"], file, column)
    if key not in _VALUES:
        _VALUES[key] = [r[0] for r in _records(file).sql(f'SELECT DISTINCT "{column}" FROM rows WHERE "{column}" IS NOT NULL')]
    return _VALUES[key]


def words(text):
    """'Stumps, in Weston-Park!' -> ' stump in weston park ': small letters, plural 's' taken off long words."""
    out = [w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w
           for w in re.sub(r"[^0-9a-z]+", " ", text.lower()).split()]
    return " " + " ".join(out) + " "


def head(value):
    """'Poor (Low Vitality/Extensive Defects)' -> 'Poor'; 'Lime spp' -> 'Lime'; 'Rowan/Whitebeam fam.' -> 'Rowan/Whitebeam'."""
    v = re.sub(r"\s*\(.*$", "", value).strip()
    return re.sub(r"\s+(spp?|ssp|var|fam|agg|sp)\.?$", "", v, flags=re.I).strip()


def _usable(w):
    w = w.strip()
    return len(w) >= 4 and not w.replace(" ", "").isdigit()


def mentions(question, card):
    """[(file, column, value, 'whole' or 'head')] for every value of a described column that the question names."""
    q, found = words(question), []
    for file, info in card["files"].items():
        for column in info.get("columns", {}):
            for v in values(card, file, column):
                whole, short = words(v), words(head(v))
                if _usable(whole) and whole in q:
                    found.append((file, column, v, "whole", whole))
                elif short != whole and _usable(short) and short in q:
                    found.append((file, column, v, "head", short))
    # keep the longest: 'Griffith Avenue' hides 'Avenue'; 'GRIFFITH AVENUE' and 'Griffith Avenue' both stay
    keep = [f for f in found if not any(len(f[4]) < len(g[4]) and f[4] in g[4] for g in found)]
    return [f[:4] for f in keep]