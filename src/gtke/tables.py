"""Spreadsheet reader with receipts (S1.1).

Opens ODS and XLSX workbooks and reads every non-empty cell. Each cell keeps:
  - its address (sheet + A1 cell, e.g. BUS01a!H23),
  - the STORED value (the real number the file keeps, e.g. 2197.786121),
  - the SHOWN text (what a person sees on screen, e.g. "2,198"), when the file stores it,
  - a receipt: which source file it came from, so evidence can be written automatically.

ODS files store both the value and the shown text. XLSX files store only the value and a
number format (e.g. "#,##0"); rendering the shown text from the format is still to do
(architect request 6), so for XLSX numbers `shown` is None for now.
"""

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

import openpyxl
from lxml import etree



# ---- A1 addresses -------------------------------------------------------------

def col_letters(n):
    """1 -> 'A', 26 -> 'Z', 27 -> 'AA'."""
    letters = ""
    while n:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def col_number(letters):
    """'A' -> 1, 'Z' -> 26, 'AA' -> 27."""
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n


def a1(row, col):
    """(23, 8) -> 'H23'."""
    return f"{col_letters(col)}{row}"


def parse_a1(ref):
    """'H23' -> (23, 8)."""
    m = re.fullmatch(r"([A-Za-z]+)(\d+)", ref)
    if not m:
        raise ValueError(f"not a cell address: {ref!r}")
    return int(m.group(2)), col_number(m.group(1))


# ---- data classes ---------------------------------------------------------------

@dataclass(frozen=True)
class Receipt:
    """Where a value came from. Turns into an evidence line."""
    source_id: str
    file: str      # original file name, e.g. bus01.ods
    sheet: str
    cell: str      # A1 address, e.g. H23

    def locator(self):
        return f"{self.file}, sheet {self.sheet}, cell {self.cell}"
    
    
    
    
@dataclass(frozen=True)
class Cell:
    row: int
    col: int
    stored: object        # number, text, date or None
    shown: object         # text shown on screen (ODS), or None if not available
    receipt: Receipt

    @property
    def address(self):
        return a1(self.row, self.col)

    @property
    def text(self):
        """Best text for reading labels: the shown text if we have it, else the stored value as text."""
        if self.shown not in (None, ""):
            return str(self.shown)
        return "" if self.stored is None else str(self.stored)
    
    
    
    
class Sheet:
    def __init__(self, name, cells):
        self.name = name
        self.cells = cells  # {(row, col): Cell}, only non-empty cells

    def __getitem__(self, ref):
        """sheet['H23'] -> Cell, or None if the cell is empty."""
        return self.cells.get(parse_a1(ref))

    def row(self, r):
        """All non-empty cells in a row, left to right."""
        return [c for (rr, _), c in sorted(self.cells.items()) if rr == r]

    @property
    def max_row(self):
        return max((r for r, _ in self.cells), default=0)

    @property
    def max_col(self):
        return max((c for _, c in self.cells), default=0)
    
    
    
    
    
    
# ---- readers ------------------------------------------------------------------

ODS = {"table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
       "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
       "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0"}
_T, _O = "{%s}" % ODS["table"], "{%s}" % ODS["office"]


def _ods_value(tc):
    """Stored value of an ODS cell, typed (float, bool, or text)."""
    vtype = tc.get(_O + "value-type")
    if vtype in ("float", "percentage", "currency"):
        return float(tc.get(_O + "value"))
    if vtype == "boolean":
        return tc.get(_O + "boolean-value") == "true"
    if vtype == "date":
        return tc.get(_O + "date-value")
    if vtype == "time":
        return tc.get(_O + "time-value")
    return None  # strings: the text is the value, handled by the caller


def _read_ods(path, source_id, file_name, only_sheet=None):
    root = etree.fromstring(zipfile.ZipFile(path).read("content.xml"))
    sheets = {}
    for table in root.iter(_T + "table"):
        name = table.get(_T + "name")
        if only_sheet and name != only_sheet:
            continue
        cells = {}
        row = 0
        for tr in table.iter(_T + "table-row"):
            row_cells = []
            col = 0
            for tc in tr:
                if tc.tag not in (_T + "table-cell", _T + "covered-table-cell"):
                    continue
                repeat = int(tc.get(_T + "number-columns-repeated", "1"))
                shown = "\n".join("".join(p.itertext()) for p in tc.findall("text:p", ODS))
                stored = _ods_value(tc)
                if stored is None and shown:
                    stored = shown
                if stored is None and not shown:
                    col += repeat           # empty cells: just move along, store nothing
                    continue
                for _ in range(repeat):
                    col += 1
                    row_cells.append((col, stored, shown))
            repeat_rows = int(tr.get(_T + "number-rows-repeated", "1"))
            if not row_cells:
                row += repeat_rows          # empty rows (often thousands at the end): skip
                continue
            for _ in range(repeat_rows):
                row += 1
                for col, stored, shown in row_cells:
                    cells[(row, col)] = Cell(row, col, stored, shown,
                                             Receipt(source_id, file_name, name, a1(row, col)))
        sheets[name] = Sheet(name, cells)
    return sheets





def _read_xlsx(path, source_id, file_name, only_sheet=None):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    sheets = {}
    for ws in wb.worksheets:
        if only_sheet and ws.title != only_sheet:
            continue
        cells = {}
        for xl_row in ws.iter_rows():
            for c in xl_row:
                if c.value is None:
                    continue
                shown = c.value if isinstance(c.value, str) else None   # number rendering: request 6
                cells[(c.row, c.column)] = Cell(c.row, c.column, c.value, shown,
                                                Receipt(source_id, file_name, ws.title, a1(c.row, c.column)))
        sheets[ws.title] = Sheet(ws.title, cells)
    wb.close()
    return sheets


def original_name(path):
    """data/sources/SRC_f9068c4ee468__bus01.ods -> ('SRC_f9068c4ee468', 'bus01.ods')."""
    name = Path(path).name
    if name.startswith("SRC_") and "__" in name:
        sid, original = name.split("__", 1)
        return sid, original
    return "", name


def read_workbook(path, only_sheet=None):
    """Read an ODS or XLSX workbook. Returns {sheet name: Sheet}.

    Receipts carry the ORIGINAL file name (bus01.ods), not our SRC_..__ storage name.
    """
    path = Path(path)
    source_id, file_name = original_name(path)
    suffix = path.suffix.lower()
    if suffix == ".ods":
        return _read_ods(path, source_id, file_name, only_sheet)
    if suffix in (".xlsx", ".xlsm"):
        return _read_xlsx(path, source_id, file_name, only_sheet)
    raise ValueError(f"not a spreadsheet this reader knows: {path.name}")


def sheet_names(path):
    """Sheet names in file order, without reading the cells (cheap)."""
    path = Path(path)
    if path.suffix.lower() == ".ods":
        root = etree.fromstring(zipfile.ZipFile(path).read("content.xml"))
        return [t.get(_T + "name") for t in root.iter(_T + "table")]
    wb = openpyxl.load_workbook(path, read_only=True)
    names = wb.sheetnames
    wb.close()
    return names







