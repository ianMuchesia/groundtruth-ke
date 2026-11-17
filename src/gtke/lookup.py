"""Look up a value by its labels (S1.3).

A question says "London, 2019", not "cell H23". This file finds the cell where
the row labelled "2019" crosses the column labelled "London", like reading a
KCSE results sheet: student name down the side, subject across the top.

Matching is strict on purpose:
  1. EXACT match first (ignoring capitals, extra spaces and [note N] markers).
  2. Only if nothing matches exactly: a LOOSE match, where every word asked for
     appears as a whole word in the label ("metropolitan areas" ->
     "English metropolitan areas").
  3. If more than one label fits, we STOP and say which ones (Ambiguous).
     If none fits, we STOP and suggest close labels (NotFound).
We never guess. A wrong cell gives a confident wrong answer, which is worse
than saying "I could not find it".

So "London" finds column "London" exactly and never "England outside London".
"""

import difflib
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from gtke.layout import clean_label, find_tables, is_code, is_number


class LookupError_(Exception):
    """Base class: the lookup could not give ONE clear cell."""


class NotFound(LookupError_):
    pass


class Ambiguous(LookupError_):
    pass


# ---- matching labels -------------------------------------------------------------

def normalise(text):
    """'English  Metropolitan Areas [note 3]' -> 'english metropolitan areas'."""
    text = unicodedata.normalize("NFKC", clean_label(str(text)))
    text = text.replace("&", " and ").casefold()
    return re.sub(r"\s+", " ", text).strip(" .,:;")


def _plain(text):
    """Also drop accents, for loose matching only: 'yhteensä' -> 'yhteensa'."""
    return "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))


def _words(text):
    return set(re.findall(r"[a-z0-9]+", _plain(text)))


def match_label(wanted, labels):
    """Find `wanted` among {key: label}. Returns (how, [keys]); how is 'exact', 'loose' or None."""
    w = normalise(wanted)
    exact = [k for k, label in labels.items() if normalise(label) == w]
    if exact:
        return "exact", exact
    want = _words(w)
    loose = [k for k, label in labels.items() if want and want <= _words(normalise(label))]
    if loose:
        return "loose", loose
    return None, []


# ---- the result -------------------------------------------------------------------

def to_decimal(text):
    """'2,198' -> Decimal('2198'); '82.85%' -> Decimal('82.85'); not a number -> None."""
    t = str(text).strip().replace(",", "").replace("\u00a0", "").rstrip("%").strip()
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


@dataclass
class Found:
    """One cell found by its labels, with everything needed to use it and cite it."""
    cell: object            # the Cell, or None if the crossing cell is empty
    table: object           # the Table it is in
    row: int
    col: int
    row_label: str
    col_label: str
    how: str                # 'exact' or 'loose': how the labels matched

    @property
    def kind(self):
        """'number', 'code' (like [z]), 'text', or 'empty'."""
        if self.cell is None:
            return "empty"
        if is_code(self.cell):
            return "code"
        if is_number(self.cell.stored):
            return "number"
        return "number" if to_decimal(self.cell.stored) is not None else "text"

    @property
    def code_meaning(self):
        """For a code cell: what the legend says it means ('not applicable'). Else None."""
        if self.kind != "code":
            return None
        code = self.cell.stored.strip().strip("[]")
        return self.table.legend.get(code, "unexplained code")

    def value(self, use="stored"):
        """The number as an exact Decimal. use='stored' (full precision) or 'shown' (as on screen).

        Returns None for a code, text or empty cell: they must NEVER become zero.
        """
        if self.kind != "number":
            return None
        if use == "shown":
            if self.cell.shown in (None, ""):
                raise ValueError(f"{self.cell.receipt.locator()}: no shown text in this file "
                                 "(XLSX number formatting is still to do)")
            return to_decimal(self.cell.shown)
        if use != "stored":
            raise ValueError("use must be 'stored' or 'shown'")
        return Decimal(str(self.cell.stored)) if is_number(self.cell.stored) else to_decimal(self.cell.stored)

    @property
    def unit(self):
        return self.table.unit

    @property
    def multiplier(self):
        return self.table.multiplier

    @property
    def receipt(self):
        from gtke.tables import Receipt, a1
        if self.cell is not None:
            return self.cell.receipt
        any_cell = self.table.preamble[0] if self.table.preamble else None
        sid, file = (any_cell.receipt.source_id, any_cell.receipt.file) if any_cell else ("", "")
        return Receipt(sid, file, self.table.sheet, a1(self.row, self.col))

    def describe(self):
        if self.kind == "code":
            what = f"{self.cell.stored} = {self.code_meaning}"
        elif self.kind == "empty":
            what = "empty cell"
        else:
            what = f"stored {self.cell.stored!r}, shown {self.cell.shown!r}"
        return (f"{self.row_label} / {self.col_label} -> {self.receipt.locator()}: {what}"
                f"  [unit: {self.unit}, match: {self.how}]")


# ---- the lookup -------------------------------------------------------------------

def _suggest(wanted, labels):
    close = difflib.get_close_matches(normalise(wanted), [normalise(x) for x in labels], n=3, cutoff=0.6)
    return f" Close labels: {close}" if close else ""


def lookup(sheet, row, col, block=None, unit=None, has_row=None, tables=None):
    """Find the ONE cell where `row` label crosses `col` label in this sheet.

    Optional filters, to choose between tables when a sheet has several:
      block:   the table's corner label (Helsinki: block='Helsinki' skips PKS, Espoo...)
      unit:    the table's unit (Helsinki: unit='GWh' skips the per-resident kWh tables)
      has_row: keep tables that have a row with this label (Helsinki: has_row='Kaukolämpö'
               is the table by energy type; has_row='Asuminen' is the table by sector)
    tables: pass find_tables(sheet) if you already have it (saves time).
    Raises NotFound or Ambiguous instead of guessing.
    """
    tables = find_tables(sheet) if tables is None else tables
    filters = [("corner label", block, lambda t: {0: t.corner}),
               ("unit", unit, lambda t: {0: t.unit or ""}),
               ("row", has_row, lambda t: t.rows)]
    for name, wanted, labels_of in filters:
        if wanted is None:
            continue
        kept = [t for t in tables if match_label(wanted, labels_of(t))[1]]
        if not kept:
            raise NotFound(f"no table with {name} {wanted!r} in sheet {sheet.name}.")
        tables = kept

    hits = []
    for t in tables:
        rhow, rows = match_label(row, t.rows)
        chow, cols = match_label(col, t.columns)
        for r in rows:
            for c in cols:
                how = "exact" if rhow == chow == "exact" else "loose"
                hits.append(Found(sheet.cells.get((r, c)), t, r, c, t.rows[r], t.columns[c], how))

    if not hits:
        # Suggest labels only for the side that failed, so the message stays clean for the LLM.
        all_rows = sorted({lab for t in tables for lab in t.rows.values()})
        all_cols = sorted({lab for t in tables for lab in t.columns.values()})
        row_ok = any(match_label(row, t.rows)[1] for t in tables)
        col_ok = any(match_label(col, t.columns)[1] for t in tables)
        hint = ("" if row_ok else f" Row {row!r} not found." + _suggest(row, all_rows)) + \
               ("" if col_ok else f" Column {col!r} not found." + _suggest(col, all_cols))
        raise NotFound(f"no cell for row {row!r} x column {col!r} in sheet {sheet.name}.{hint}")

    exact = [h for h in hits if h.how == "exact"]
    if exact:
        hits = exact
    if len(hits) > 1:
        options = "; ".join(f"{h.receipt.cell} ({h.table.corner} / {h.row_label} / {h.col_label})" for h in hits)
        raise Ambiguous(f"{len(hits)} cells fit row {row!r} x column {col!r}: {options}. "
                        "Say which one (e.g. block=..., or a fuller label).")
    return hits[0]
