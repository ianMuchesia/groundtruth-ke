"""Find the tables inside a sheet (S1.2).

S1.1 can read any cell. But a question never says "cell H23"; it says
"London, 2019". Before we can look anything up, code must understand the
LAYOUT of the sheet, the way a person scans a page before reading it:

  - the HEADER ROW (the row of column labels: years, regions...),
  - the ROW LABELS (first column of each data row),
  - where each table STARTS and ENDS (Helsinki repeats a table every 13 rows,
    and has two tables side by side),
  - the UNIT line, e.g. "Passenger journeys (millions)" -> unit "millions", x 1,000,000,
  - the LEGEND of shorthand codes, e.g. "[z] = not applicable",
  - [note N] markers on labels, and the Notes sheet that explains them.

These are rules of thumb (heuristics). They are checked by tests on the Train
files. Where they guess wrong for a file, the hand-written settings card
(Mode S, decision D2) overrides them.
"""



import re
from collections import defaultdict
from dataclasses import dataclass, field

CODE = re.compile(r"^\[[a-z][a-z ]{0,20}\]$")                  # a whole cell like "[z]" or "[no data]"
NOTE_REF = re.compile(r"\[note (\d+)\]", re.I)                 # "[note 3]"
MARKER = re.compile(r"\s*\[(?:note \d+|[a-z]{1,2})\]", re.I)   # "[note 3]", "[r]", "[p]"
LEGEND = re.compile(r"\[([a-z]{1,2})\]\s*=\s*([^,\[\]]+?)\s*(?=,|\.\s*$|$|\[)")
MULTIPLIERS = {"thousand": 10**3, "thousands": 10**3, "million": 10**6, "millions": 10**6,
               "billion": 10**9, "billions": 10**9}




# ---- small helpers ----------------------------------------------------------------

def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_code(cell):
    """A shorthand code such as [z] or [x]: NOT a number, never read as zero."""
    return isinstance(cell.stored, str) and bool(CODE.match(cell.stored.strip()))


def is_year(v):
    return is_number(v) and float(v).is_integer() and 1800 <= v <= 2100


def label_text(cell):
    """Text for a label cell. Whole-number values print without '.0' (1990, not 1990.0)."""
    if cell is None:
        return ""
    if is_number(cell.stored) and float(cell.stored).is_integer():
        return str(int(cell.stored))
    return cell.text.strip()


def clean_label(text):
    """'English metropolitan areas [note 3]' -> 'English metropolitan areas'."""
    return MARKER.sub("", text).strip()


def note_refs(text):
    """'Scotland [note 2]' -> ['2']."""
    return NOTE_REF.findall(text)


def parse_unit(line):
    """'Passenger journeys (millions)' -> ('millions', 1000000).  '£ (millions)' -> ('£ millions', 1000000).

    The unit is the text in the LAST pair of brackets; a currency sign before it is kept.
    """
    found = re.findall(r"\(([^()]*)\)", line)
    if not found:
        return None, 1
    unit = found[-1].strip()
    if line.lstrip().startswith(("£", "$", "€")):
        unit = f"{line.lstrip()[0]} {unit}"
    words = re.findall(r"[a-z]+", unit.lower())
    multiplier = next((MULTIPLIERS[w] for w in words if w in MULTIPLIERS), 1)
    return unit, multiplier


def parse_legend(text):
    """'[z] = not applicable, [r] = revision' -> {'z': 'not applicable', 'r': 'revision'}."""
    return {code: meaning.strip() for code, meaning in LEGEND.findall(text)}



# ---- the Table ----------------------------------------------------------------------

@dataclass
class Table:
    sheet: str
    header_row: int
    first_col: int                    # the label column (left edge)
    last_col: int
    first_row: int                    # first data row
    last_row: int                     # last data row
    corner: str                       # text in the top-left header cell, e.g. "Year ending March", "Helsinki"
    columns: dict                     # {col: clean column label}
    rows: dict                        # {row: clean row label}
    column_notes: dict = field(default_factory=dict)   # {col: ['3']}
    title: str = ""
    unit: str = None
    multiplier: int = 1
    legend: dict = field(default_factory=dict)          # {'z': 'not applicable'}
    preamble: list = field(default_factory=list)       # the Cells above the table (title, unit, notes): for evidence

    def card(self):
        """A short plain-text description: for people now, for the LLM later (D2)."""
        from gtke.tables import a1
        cols = list(self.columns.values())
        rows = list(self.rows.values())
        show = lambda xs: ", ".join(xs[:4]) + (f", ... ({len(xs)} in all)" if len(xs) > 4 else "")
        return "\n".join([
            f"Sheet {self.sheet}, cells {a1(self.header_row, self.first_col)}:{a1(self.last_row, self.last_col)}",
            f"  title:   {self.title[:90]}",
            f"  unit:    {self.unit} (x {self.multiplier:,})",
            f"  corner:  {self.corner}",
            f"  columns: {show(cols)}",
            f"  rows:    {show(rows)}",
            f"  codes:   {self.legend or 'none'}",
        ])


# ---- finding tables --------------------------------------------------------------------

def _row_index(sheet):
    rows = defaultdict(dict)
    for (r, c), cell in sheet.cells.items():
        rows[r][c] = cell
    return rows


def _header_like(cells):
    """A row of labels: at least 2 cells, the first is text, the others are text or years.

    The first cell must be text ("Year ending March", "Helsinki"). That is how a header
    differs from a data row such as "2019 | 2,198" or a notes row such as "3 | Refers to...".
    """
    if len(cells) < 2:
        return False
    first, *rest = cells.values()
    if is_number(first.stored) or is_code(first):
        return False
    for cell in rest:
        if is_number(cell.stored):
            if not is_year(cell.stored):
                return False
        elif is_code(cell):
            return False
    return True


def _has_data(cells):
    """A data row: a real number (not just a year label), a code like [z], or a numeric row label."""
    if not cells:
        return False
    first, *rest = cells.values()
    if is_number(first.stored):
        return True
    return any((is_number(c.stored) and not is_year(c.stored)) or is_code(c) for c in rest)


def _is_header(head, below):
    return _header_like(head) and _has_data(below)


def _runs(cols):
    """Split sorted column numbers into runs with no gap: [1,2,3,5,6] -> [(1,3), (5,6)]."""
    runs, start, prev = [], None, None
    for c in sorted(cols):
        if start is None:
            start = prev = c
        elif c == prev + 1:
            prev = c
        else:
            runs.append((start, prev))
            start = prev = c
    if start is not None:
        runs.append((start, prev))
    return runs


def _part(row_cells, c0, c1):
    return {c: cell for c, cell in sorted(row_cells.items()) if c0 <= c <= c1}


def find_tables(sheet):
    """All tables in a sheet, top to bottom, left to right."""
    rows = _row_index(sheet)
    tables = []
    for r in sorted(rows):
        for c0, c1 in _runs(rows[r]):
            head = _part(rows[r], c0, c1)
            below = _part(rows.get(r + 1, {}), c0, c1)
            # A header row: a row of labels with a data row straight under it.
            if not _is_header(head, below):
                continue
            # Data rows: go down until an empty row or the next header row.
            last = r
            while True:
                nxt = _part(rows.get(last + 1, {}), c0, c1)
                after = _part(rows.get(last + 2, {}), c0, c1)
                if not nxt or _is_header(nxt, after):
                    break
                last += 1
            columns = {c: clean_label(label_text(cell)) for c, cell in head.items() if c != c0}
            notes = {c: note_refs(label_text(cell)) for c, cell in head.items() if note_refs(label_text(cell))}
            row_labels = {rr: clean_label(label_text(rows[rr].get(c0))) for rr in range(r + 1, last + 1)}
            tables.append(Table(sheet.name, r, c0, c1, r + 1, last, clean_label(label_text(head[c0])),
                                columns, row_labels, notes))
    _attach_preamble(rows, tables)
    return tables


def _attach_preamble(rows, tables):
    """Give each table the lines above the FIRST table on the sheet: title, unit, legend.

    A line belongs to the table whose left edge is closest to it. (Helsinki puts the
    per-resident title in AC1, two columns before that table's left edge at AE.)
    """
    if not tables:
        return
    top = min(t.header_row for t in tables)
    lines = [cell for r in sorted(rows) if r < top for _, cell in sorted(rows[r].items())
             if isinstance(cell.stored, str)]
    edges = sorted({t.first_col for t in tables})
    owner = {id(cell): min(edges, key=lambda e: abs(e - cell.col)) for cell in lines}
    for t in tables:
        mine = [cell for cell in lines if owner[id(cell)] == t.first_col]
        t.preamble = mine
        if mine:
            t.title = mine[0].text.strip()
        for cell in mine:
            t.legend.update(parse_legend(cell.text))
        # The unit: the last SHORT line with brackets (the long title also has brackets).
        for cell in reversed(mine):
            text = cell.text.strip()
            if len(text) <= 60 and "(" in text:
                t.unit, t.multiplier = parse_unit(text)
                break


def read_notes(workbook):
    """The Notes sheet as {'3': 'Refers to the six Combined Authorities...'}; {} if there is none."""
    notes = {}
    for name, sheet in workbook.items():
        if name.strip().lower() != "notes":
            continue
        for t in find_tables(sheet):
            for r, label in t.rows.items():
                text_cell = sheet.cells.get((r, t.first_col + 1))
                if label and text_cell is not None:
                    notes[label] = text_cell.text.strip()
    return notes