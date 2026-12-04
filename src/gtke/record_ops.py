"""Operations on records (S1): count, filter, group, duplicates, compare files, dates.

Every operation returns a Fact: the answer + exactly which file, column, filter and rows
produced it, so the evidence line is written by code, never by the model.

Values in the reader are TEXT, exactly as written. They are turned into dates or numbers
here, only when the operation needs it, using the style the ID card found:
  - dates: 2018-04-20, 20/04/2018, 20/04/2018 00:00:00. Day-first or month-first is PROVEN
    from the values when possible (25/05/2018 can only be day-first) and reported if assumed.
  - numbers: 12.5, 12,5 (decimal comma, e.g. Montreal) and 1,234 (thousands commas).
  - empty (nothing, or only spaces) is EMPTY. Never 0, never a date.
"""

import datetime as dt
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from gtke.records import value_style


class RecordError(Exception):
    """The operation cannot be done honestly (unknown column, unreadable value...)."""


@dataclass
class Fact:
    value: object                    # the answer: a count, a dict, a list, a date, a number
    records: object                  # the Records it came from
    columns: tuple                   # columns used
    where: str = ""                  # the filter, in words
    rows: tuple = ()                 # row numbers that match (for evidence; may be long)
    notes: list = field(default_factory=list)

    def locator(self):
        r = self.records
        parts = [r.file + (f", layer {r.layer}" if r.layer else ""),
                 "field " + ", ".join(self.columns) if self.columns else ""]
        if self.where:
            parts.append(f"filter {self.where}")
        if 0 < len(self.rows) <= 3:
            parts.append("row " + ", ".join(map(str, self.rows)))
        elif self.rows:
            parts.append(f"{len(self.rows):,} rows")
        return ", ".join(p for p in parts if p)

    def evidence(self, claim):
        return f"{self.records.source_id} | {self.locator()} | {claim}"


# ---- reading text as dates or numbers ------------------------------------------------------

def is_empty(v):
    return v is None or str(v).strip() == ""


def _column(rec, col):
    if col not in rec.columns:
        close = [c for c in rec.columns if c.lower().replace("_", "-") == col.lower().replace("_", "-")]
        hint = f" Did you mean {close[0]!r}?" if close else f" Columns: {', '.join(rec.columns)}"
        raise RecordError(f"{rec.file} has no column {col!r}.{hint}")
    return rec.sql(f'SELECT _row, "{col}" FROM rows ORDER BY _row')


def date_order(values):
    """'day-first', 'month-first' or 'year-first' for a column, and whether it is proven."""
    vals = [v.strip() for v in values if not is_empty(v)]
    if vals and all(re.match(r"^\d{4}-\d{2}-\d{2}", v) for v in vals):
        return "year-first", True
    firsts = [int(m.group(1)) for v in vals if (m := re.match(r"^(\d{1,2})/(\d{1,2})/\d{4}", v))]
    seconds = [int(m.group(2)) for v in vals if (m := re.match(r"^(\d{1,2})/(\d{1,2})/\d{4}", v))]
    if any(x > 12 for x in firsts):
        return "day-first", True
    if any(x > 12 for x in seconds):
        return "month-first", True
    return "day-first", False            # cannot be proven from the values: say so


def parse_date(v, order):
    v = v.strip()
    if order == "year-first":
        return dt.date.fromisoformat(v[:10])
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", v)
    if not m:
        raise RecordError(f"not a date: {v!r}")
    a, b, y = map(int, m.groups())
    return dt.date(y, b, a) if order == "day-first" else dt.date(y, a, b)


def parse_number(v, style=None):
    """'12.5' -> 12.5; '12,5' -> 12.5 (decimal comma); '1,234' -> 1234. Uses the column's style."""
    t = v.strip().replace(chr(0xA0), "").replace(" ", "")
    style = style or value_style([t])
    if style.startswith("decimal number, COMMA"):
        t = t.replace(",", ".")
    elif style.startswith("number with thousands"):
        t = t.replace(",", "")
    try:
        return Decimal(t)
    except InvalidOperation:
        raise RecordError(f"not a number: {v!r}")


def _dates(rec, col):
    pairs = _column(rec, col)
    order, proven = date_order([v for _, v in pairs])
    note = [] if proven else [f"{col}: day-first ASSUMED (no value proves day or month first)"]
    return [(r, None if is_empty(v) else parse_date(v, order)) for r, v in pairs], order, note


def _bound(text):
    """'2015' -> 2015-01-01; '2020-01-01' or '1 January 2020' style -> a date."""
    text = str(text).strip()
    if re.fullmatch(r"\d{4}", text):
        return dt.date(int(text), 1, 1)
    try:
        return dt.date.fromisoformat(text[:10])
    except ValueError:
        raise RecordError(f"cannot read the date {text!r}; use YYYY or YYYY-MM-DD")


# ---- the operations -------------------------------------------------------------------------


# ---- several conditions at once (DL-005, 30 Nov) ----------------------------------------------
# A condition: {"column": ..., "op": ..., "value": ...} or, for one_of / not_one_of, "values": [...].
# New kinds next to OPERATORS: one_of (equals one of the values), not_one_of, starts_with, null (JSON null only).
# Safety rule, as everywhere: an empty cell never passes a value test, not even a 'not' test. Rows left out
# for that reason are counted in a note, so the answer can say so.
MORE_OPERATORS = ("one_of", "not_one_of", "starts_with", "null")


def rows_where(rec, conditions):
    """Row numbers that pass EVERY condition, and plain notes about what was left out."""
    keep = {r for r, in rec.sql("SELECT _row FROM rows")}
    notes = []
    for c in conditions:
        col, op = c["column"], c["op"]
        if op in OPERATORS:
            rows, n = matching_rows(rec, col, op, c.get("value", ""))
            notes += n
        elif op in MORE_OPERATORS:
            pairs = _column(rec, col)
            if op == "null":
                rows = [r for r, v in pairs if v is None]
            else:
                values = [str(v).strip() for v in c.get("values", [c.get("value", "")])]
                filled = [(r, v.strip()) for r, v in pairs if not is_empty(v)]
                if op == "one_of":
                    rows = [r for r, v in filled if v in values]
                elif op == "not_one_of":
                    rows = [r for r, v in filled if v not in values]
                    left_out = len(pairs) - len(filled)
                    if left_out:
                        notes.append(f"{left_out} rows with empty {col} were left out (their {col} is unknown)")
                else:                                   # starts_with: the value as given, spaces kept
                    start = str(c.get("value", ""))
                    rows = [r for r, v in filled if v.startswith(start)]
        else:
            raise RecordError(f"unknown operator {op!r}. Allowed: {', '.join(OPERATORS + MORE_OPERATORS)}")
        keep &= set(rows)
    return sorted(keep), notes


def count_rows(rec, conditions):
    """How many rows pass every condition, with the rows as receipts."""
    rows, notes = rows_where(rec, conditions)
    where = " and ".join(f"{c['column']} {c['op']} {c.get('values', c.get('value', ''))}".rstrip() for c in conditions)
    return Fact(len(rows), rec, tuple(dict.fromkeys(c["column"] for c in conditions)), where or "all rows", tuple(rows), notes)

def count(rec):
    rows = tuple(r for r, in rec.sql("SELECT _row FROM rows ORDER BY _row"))
    return Fact(len(rows), rec, (), "", rows)


OPERATORS = ("equals", "empty", "not_empty", "contains", "before", "after", "in_year",
             "greater", "less", "at_most")


def matching_rows(rec, col, op, value=""):
    """Row numbers where `col op value` is true. Empty cells never match a value test."""
    if op not in OPERATORS:
        raise RecordError(f"unknown operator {op!r}. Allowed: {', '.join(OPERATORS)}")
    notes = []
    if op in ("before", "after", "in_year"):
        dates, _, notes = _dates(rec, col)
        if op == "in_year":
            y = int(str(value).strip()[:4])
            keep = [r for r, d in dates if d and d.year == y]
        else:
            b = _bound(value)
            keep = [r for r, d in dates if d and (d < b if op == "before" else d > b)]
        return keep, notes
    pairs = _column(rec, col)
    if op == "empty":
        return [r for r, v in pairs if is_empty(v)], notes
    if op == "not_empty":
        return [r for r, v in pairs if not is_empty(v)], notes
    if op == "equals":
        return [r for r, v in pairs if not is_empty(v) and v.strip() == str(value).strip()], notes
    if op == "contains":
        return [r for r, v in pairs if not is_empty(v) and str(value).lower() in v.lower()], notes
    style = value_style([v for _, v in pairs[:500]])
    limit = parse_number(str(value))
    def ok(v):
        try:
            n = parse_number(v, style)
        except RecordError:
            return False                      # a word in a number column never matches a number test
        return n > limit if op == "greater" else n < limit if op == "less" else n <= limit
    keep = [r for r, v in pairs if not is_empty(v) and ok(v)]
    return keep, notes


def count_where(rec, col, op, value=""):
    rows, notes = matching_rows(rec, col, op, value)
    where = f"{col} {op}" + (f" {value}" if value not in ("", None) else "")
    return Fact(len(rows), rec, (col,), where, tuple(rows), notes)


def count_by_group(rec, col):
    """{value: count}; empty cells are grouped as '(empty)'. The counts always add up to the total."""
    groups = {}
    for _, v in _column(rec, col):
        key = "(empty)" if is_empty(v) else v.strip()
        groups[key] = groups.get(key, 0) + 1
    groups = dict(sorted(groups.items(), key=lambda kv: (-kv[1], kv[0])))
    return Fact(groups, rec, (col,), "grouped")


def duplicates(rec, col):
    """Values that appear more than once (empty cells are reported, not counted as duplicates)."""
    seen = {}
    for r, v in _column(rec, col):
        if not is_empty(v):
            seen.setdefault(v.strip(), []).append(r)
    dups = {v: rows for v, rows in seen.items() if len(rows) > 1}
    empty = sum(1 for _, v in _column(rec, col) if is_empty(v))
    notes = [f"{empty} empty {col} values (not counted as duplicates)"] if empty else []
    return Fact(dups, rec, (col,), "duplicates", tuple(r for rows in dups.values() for r in rows), notes)


def set_difference(a, col_a, b, col_b):
    """Values in a but not in b, and in b but not in a. Two Facts: (only_in_a, only_in_b)."""
    va = {v.strip() for _, v in _column(a, col_a) if not is_empty(v)}
    vb = {v.strip() for _, v in _column(b, col_b) if not is_empty(v)}
    return (Fact(sorted(va - vb), a, (col_a,), f"not in {b.file} {col_b}"),
            Fact(sorted(vb - va), b, (col_b,), f"not in {a.file} {col_a}"))


def value(rec, col, key_col, key):
    """The value of `col` in the ONE row where key_col equals key."""
    rows, _ = matching_rows(rec, key_col, "equals", key)
    if len(rows) != 1:
        raise RecordError(f"{len(rows)} rows have {key_col} = {key!r} in {rec.file}; expected exactly 1")
    v = dict(_column(rec, col))[rows[0]]
    return Fact(None if is_empty(v) else v, rec, (key_col, col), f"{key_col} = {key}", tuple(rows))


def earliest_latest(rec, col, which="min"):
    dates, order, notes = _dates(rec, col)
    filled = [(d, r) for r, d in dates if d]
    if not filled:
        raise RecordError(f"{col} is always empty in {rec.file}")
    d, r = (min if which == "min" else max)(filled)
    rows = tuple(rr for dd, rr in filled if dd == d)
    return Fact(d, rec, (col,), which, rows, notes)


def date_difference(rec, key_col, key, col_from, col_to):
    """Calendar days from col_from to col_to in the ONE row where key_col = key (start day excluded)."""
    rows, _ = matching_rows(rec, key_col, "equals", key)
    if len(rows) != 1:
        raise RecordError(f"{len(rows)} rows have {key_col} = {key!r}; expected exactly 1")
    out, notes = {}, []
    for col in (col_from, col_to):
        dates, _, n = _dates(rec, col)
        notes += n
        out[col] = dict(dates)[rows[0]]
        if out[col] is None:
            raise RecordError(f"{col} is empty for {key_col} = {key}; no difference can be computed")
    days = (out[col_to] - out[col_from]).days
    return Fact({"from": out[col_from], "to": out[col_to], "days": days}, rec,
                (key_col, col_from, col_to), f"{key_col} = {key}", tuple(rows), notes)
    
    
    
    
    
    
    
    
# ---- Numbers and distinct values over the rows that pass conditions (S3, 30 Nov) ----------------
# Empty cells and words that are not numbers are left out, and the notes say how many. Never guessed.

NUMBER_WAYS = ("mean", "max", "min", "range")


def _where(conditions):
    return " and ".join(f"{c['column']} {c['op']} {c.get('values', c.get('value', ''))}".rstrip() for c in conditions)


def _cells(rec, col, conditions):
    """[(row, value)] of one column, only on the rows that pass every condition."""
    rows, notes = rows_where(rec, list(conditions))
    keep = set(rows)
    return [(r, v) for r, v in _column(rec, col) if r in keep], list(notes)


def number_stat(rec, col, how, conditions=()):
    """mean, max, min or range of a number column, on the rows that pass the conditions.
    max / min give every row with that value; range gives the rows of both ends."""
    if how not in NUMBER_WAYS:
        raise RecordError(f"unknown way {how!r}. Allowed: {', '.join(NUMBER_WAYS)}")
    cells, notes = _cells(rec, col, conditions)
    filled = [(r, v) for r, v in cells if not is_empty(v)]
    style = value_style([v for _, v in filled])
    nums, bad = [], 0
    for r, v in filled:
        try:
            nums.append((r, parse_number(v, style)))
        except RecordError:
            bad += 1
    if len(cells) > len(filled):
        notes.append(f"{len(cells) - len(filled)} rows with empty {col} were left out")
    if bad:
        notes.append(f"{bad} rows with {col} that is not a number were left out")
    return _finish(rec, col, how, conditions, nums, notes)


def band_stat(rec, col, how, edges, conditions=()):
    """Like number_stat, for a column of bands ('05 to 10m'). Each band becomes the number in edges
    (for Dublin, Analysis.md gives the lower edge of each height band). Empty cells and bands
    that are not in edges are left out, and the notes say how many."""
    if how not in NUMBER_WAYS:
        raise RecordError(f"unknown way {how!r}. Allowed: {', '.join(NUMBER_WAYS)}")
    cells, notes = _cells(rec, col, conditions)
    filled = [(r, v.strip()) for r, v in cells if not is_empty(v)]
    nums = [(r, Decimal(str(edges[v]))) for r, v in filled if v in edges]
    if len(cells) > len(filled):
        notes.append(f"{len(cells) - len(filled)} rows with empty {col} were left out")
    if len(filled) > len(nums):
        notes.append(f"{len(filled) - len(nums)} rows with a {col} that is not one of the bands were left out")
    return _finish(rec, col, how, conditions, nums, notes)


def _finish(rec, col, how, conditions, nums, notes):
    if not nums:
        raise RecordError(f"no number in {col} on these rows of {rec.file}")
    vals = [n for _, n in nums]
    hi, lo = max(vals), min(vals)
    if how == "mean":
        value, rows = sum(vals) / len(vals), tuple(r for r, _ in nums)
    elif how == "max":
        value, rows = hi, tuple(r for r, n in nums if n == hi)
    elif how == "min":
        value, rows = lo, tuple(r for r, n in nums if n == lo)
    else:
        value, rows = hi - lo, tuple(r for r, n in nums if n in (hi, lo))
    cols = tuple(dict.fromkeys([col] + [c["column"] for c in conditions]))
    where = f"{how} of {col}" + (f" where {_where(conditions)}" if conditions else "")
    return Fact(value, rec, cols, where, rows, notes)


def distinct_values(rec, col, conditions=()):
    """The different filled values of a column on the rows that pass the conditions, as written.
    'Tilia' and 'tilia' stay two values; a note says so. 'How many different' is len(fact.value)."""
    cells, notes = _cells(rec, col, conditions)
    filled = [(r, v) for r, v in cells if not is_empty(v)]
    vals = sorted({v.strip() for _, v in filled})
    if len(cells) > len(filled):
        notes.append(f"{len(cells) - len(filled)} rows with empty {col} are not counted as a value")
    by_lower = {}
    for v in vals:
        by_lower.setdefault(v.lower(), []).append(v)
    same = [g for g in by_lower.values() if len(g) > 1]
    if same:
        notes.append(f"{len(same)} values differ only in capital letters, for example {same[0]}; they are counted separately")
    cols = tuple(dict.fromkeys([col] + [c["column"] for c in conditions]))
    where = f"distinct {col}" + (f" where {_where(conditions)}" if conditions else "")
    return Fact(vals, rec, cols, where, tuple(r for r, _ in filled), notes)









# ---- Top group: which value of a column has the most (or fewest) rows, with conditions (S3, 30 Nov) ----
# Analysis.md (Dublin): ignore letter case only when the question asks for normalisation; never merge spellings.
# So the caller picks ignore_case; the other choice is tried too, and a note says when it would change the answer.

def _groups(cells, ignore_case):
    groups = {}
    for r, v in cells:
        if is_empty(v):
            continue
        v = v.strip()
        g = groups.setdefault(v.lower() if ignore_case else v, {"names": set(), "rows": []})
        g["names"].add(v)
        g["rows"].append(r)
    return groups


def _winners(groups, which):
    best = (max if which == "most" else min)(len(g["rows"]) for g in groups.values())
    win = [g for g in groups.values() if len(g["rows"]) == best]
    return sorted(" / ".join(sorted(g["names"])) for g in win), best, win


def top_group(rec, col, which="most", conditions=(), ignore_case=False):
    """value = {'groups': [winner names], 'count': rows in each}. Ties: every winner. 'A / a' = merged capitals."""
    if which not in ("most", "fewest"):
        raise RecordError(f"unknown way {which!r}. Allowed: most, fewest")
    cells, notes = _cells(rec, col, conditions)
    groups = _groups(cells, ignore_case)
    if not groups:
        raise RecordError(f"no filled {col} on these rows of {rec.file}")
    names, n, win = _winners(groups, which)
    empty = sum(is_empty(v) for _, v in cells)
    if empty:
        notes.append(f"{empty} rows with empty {col} are not a group")
    if which == "fewest":
        notes.append(f"only {col} values that appear at least once can be the fewest")
    other_names, other_n, _ = _winners(_groups(cells, not ignore_case), which)
    if ({x.lower() for x in names}, n) != ({x.lower() for x in other_names}, other_n):
        how = "keeping" if ignore_case else "ignoring"
        notes.append(f"letter case changes the answer: {how} letter case gives {other_names} with {other_n}")
    cols = tuple(dict.fromkeys([col] + [c["column"] for c in conditions]))
    where = f"{which} rows by {col}" + (" (letter case ignored)" if ignore_case else "") + \
            (f" where {_where(conditions)}" if conditions else "")
    return Fact({"groups": names, "count": n}, rec, cols, where, tuple(sorted(r for g in win for r in g["rows"])), notes)
