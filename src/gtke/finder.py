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


def _found(question, card, filters=False):
    """Like mentions, but also keeps the matched words (' griffith avenue '), which the negation check needs.
    filters=True looks only in the card's filter_columns (all described columns if a file has none)."""
    q, found = words(question), []
    for file, info in card["files"].items():
        columns = info.get("columns", {})
        for column in (info.get("filter_columns", columns) if filters else columns):
            for v in values(card, file, column):
                whole, short = words(v), words(head(v))
                if _usable(whole) and whole in q:
                    found.append((file, column, v, "whole", whole))
                elif short != whole and _usable(short) and short in q:
                    found.append((file, column, v, "head", short))
    # keep the longest: 'Griffith Avenue' hides 'Avenue'; 'GRIFFITH AVENUE' and 'Griffith Avenue' both stay
    return [f for f in found if not any(len(f[4]) < len(g[4]) and f[4] in g[4] for g in found)]


def mentions(question, card):
    """[(file, column, value, 'whole' or 'head')] for every value of a described column that the question names."""
    return [f[:4] for f in _found(question, card)]


# ---- Is the value wanted, or left out? NegEx idea (Chapman et al. 2001), code only, no model. ----
# A negation word up to 5 words BEFORE the value, or 'aside'/'excluded'/'left out' up to 3 words AFTER it,
# in the same part of the sentence. 'but', ';', '?' and a full stop end a part ('but not' does not).
# Known weak spot: 'except stumps, and only lime ones' -> lime is wrongly 'is not'. spaCy may fix this later.
BEFORE = [words(t) for t in ("not", "no", "without", "except", "excluding", "other than", "apart from", "besides",
                             "aside from", "never", "leaving", "ignoring", "not counting", "but not", "minus", "leave out")]
AFTER = [words(t) for t in ("aside", "excluded", "left out")]
PART_END = re.compile(r"[;?]|\.(?=\s|$)|\bbut\b(?!\s+not)")


def sense(question, matched):
    """'is' or 'is not' for one found value. matched is the value in words() form, for example ' stump '."""
    for part in PART_END.split(question.lower()):
        p = words(part)
        i = p.find(matched)
        if i >= 0:
            before = " " + " ".join(p[:i].split()[-5:]) + " "
            after = " " + " ".join(p[i + len(matched):].split()[:3]) + " "
            if any(t in before for t in BEFORE) or any(t in after for t in AFTER):
                return "is not"
            return "is"
    return "is"


def conditions(question, card):
    """The finds turned into conditions for record_ops.rows_where: 'is' -> one_of, 'is not' -> not_one_of.
    Values of the same file, column and sense go together: both spellings of Griffith Avenue make one condition."""
    groups = {}
    for file, column, value, _, matched in _found(question, card, filters=True):
        op = "not_one_of" if sense(question, matched) == "is not" else "one_of"
        groups.setdefault((file, column, op), []).append(value)
    return [{"file": f, "column": c, "op": op, "values": vals} for (f, c, op), vals in groups.items()]