"""Records reader (S1, second half): CSV, GeoJSON and GeoPackage as rows, with receipts.

One row = one thing (a tree, an order, a collision). One column = one fact about it.
DuckDB does the counting and filtering (docs/TOOLS.md). Our code adds three things:

  1. RECEIPTS: every answer can say file + row number + column.
  2. SAFETY: every value is kept as TEXT, exactly as written. Empty stays empty (never 0).
     Numbers and dates are converted later, only when a sum needs them.
  3. AN ID CARD for each file, built by code from the file itself (no hand-written
     descriptions, so it works on datasets we have never seen):
     what one row is, each column's fill rate, distinct values, and how values are
     written (ISO date, day/month/year date, number, number with decimal comma, link...).

Encodings (see detect_encoding): a BOM mark proves UTF-8/16/32; strict UTF-8 is proven;
"mostly UTF-8" and the one-byte Western encodings are GUESSES and are flagged on the ID card,
never used silently.
"""

import json
import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import pandas as pd

from gtke.tables import original_name

CACHE = Path(__file__).resolve().parents[2] / "outputs" / "cache"      # git-ignored


# ---- how values are written ---------------------------------------------------------------

PATTERNS = [   # (name, regex); the first that fits ALL sampled non-empty values wins
    ("date ISO (2018-04-20)", re.compile(r"^\d{4}-\d{2}-\d{2}([T ][\d:.]+Z?)?$")),
    ("date day/month/year (20/04/2018)", re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")),
    ("date day/month/year + time (20/04/2018 00:00:00)", re.compile(r"^\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2}(:\d{2})?$")),
    ("whole number", re.compile(r"^-?\d+$")),
    ("decimal number, point (12.5)", re.compile(r"^-?\d+\.\d+$")),
    ("decimal number, COMMA (12,5)", re.compile(r"^-?\d+,\d+$")),
    ("number with thousands commas (1,234)", re.compile(r"^-?\d{1,3}(,\d{3})+(\.\d+)?$")),
    ("link (http...)", re.compile(r"^https?://")),
    ("map geometry (WKT)", re.compile(r"^(MULTI)?(POINT|LINESTRING|POLYGON)\s*\(", re.I)),
]


def value_style(values):
    """Name the way a column writes its values, from a sample. 'text' if nothing fits."""
    vals = [v.strip() for v in values if v is not None and v.strip() != ""]
    if not vals:
        return "always empty"
    for name, rx in PATTERNS:
        if all(rx.search(v) for v in vals):
            return name
    return "text"


def style_is_not_geometry(sample):
    return value_style(sample) != "map geometry (WKT)"


# ---- the record set -------------------------------------------------------------------------

@dataclass
class Records:
    source_id: str
    file: str                     # original file name, for receipts
    layer: str                    # GeoPackage table name, else ""
    table: str                    # DuckDB table name
    con: object                   # DuckDB connection holding the table
    encoding: str = "utf-8 (proven)"
    geometry: str = ""            # e.g. "Point" if every row has a point
    notes: list = field(default_factory=list)

    @property
    def columns(self):
        return [c for c in self.con.sql(f"SELECT * FROM {self.table} LIMIT 0").columns if c != "_row"]

    def count(self, where="TRUE"):
        return self.con.sql(f"SELECT COUNT(*) FROM {self.table} WHERE {where}").fetchall()[0][0]

    def sql(self, query):
        """Run SQL where the name 'rows' means this file's table."""
        return self.con.sql(query.replace("rows", self.table)).fetchall()

    def locator(self, row=None, column=None):
        where = f"layer {self.layer}, " if self.layer else ""
        parts = [self.file + ("," if row or column else ""), where.rstrip(", ")]
        if row:
            parts.append(f"row {row}")
        if column:
            parts.append(f"field {column}")
        return " ".join(p for p in parts if p).replace(", ,", ",")

    def card(self, samples=3):
        """The file's ID card: what one row is, and each column's facts."""
        n = self.count()
        lines = [f"{self.file}{' / ' + self.layer if self.layer else ''}: {n:,} rows"
                 f"{', each row is one ' + self.geometry + ' on the map' if self.geometry else ''}"
                 f"  [encoding {self.encoding}]"]
        key = None
        for col in self.columns:
            q = f'"{col}"'
            filled, distinct = self.con.sql(
                f"SELECT COUNT({q}) FILTER (WHERE trim({q}) <> ''), COUNT(DISTINCT {q}) FROM {self.table}").fetchall()[0]
            sample = [r[0] for r in self.con.sql(
                f"SELECT {q} FROM {self.table} WHERE trim({q}) <> '' LIMIT 200").fetchall()]
            common = [r[0] for r in self.con.sql(
                f"SELECT {q}, COUNT(*) c FROM {self.table} WHERE trim({q}) <> '' GROUP BY 1 ORDER BY c DESC, 1 LIMIT {samples}").fetchall()]
            unique = filled == n and distinct == n
            if unique and key is None and style_is_not_geometry(sample):
                key = col
            style = value_style(sample)
            show = ", ".join(repr(str(v)[:30]) for v in common) if style != "map geometry (WKT)" else "(geometry)"
            lines.append(f"  - {col}: filled {filled:,}/{n:,}, {distinct:,} different"
                         f"{', UNIQUE' if unique else ''}; {style}; e.g. {show}")
        if key:
            lines.insert(1, f"  one row per '{key}' (unique and always filled)")
        lines += [f"  note: {x}" for x in self.notes]
        return "\n".join(lines)


# ---- readers ---------------------------------------------------------------------------------

BOMS = [(b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe\x00\x00", "utf-32"), (b"\x00\x00\xfe\xff", "utf-32"),
        (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")]
C1_CONTROLS = set(range(0x80, 0xA0))          # bytes Latin-1 maps to invisible control codes


def detect_encoding(raw):
    """(encoding, how sure, note) for a file's bytes. Never silently guesses.

    1. A BOM mark at the start PROVES the encoding (UTF-8, UTF-16, UTF-32).
    2. Bytes that decode as strict UTF-8 are UTF-8 (other encodings almost never pass by chance).
    3. MOSTLY UTF-8 with a few broken bytes: UTF-8, broken bytes shown as the replacement mark, flagged.
    4. Otherwise a one-byte Western encoding: Windows-1252 if it decodes cleanly, else Latin-1.
       These decode almost ANY bytes without error, so they are only a GUESS and are flagged:
       a Polish or Czech file (Windows-1250) would decode with wrong letters and no error.
    """
    for bom, enc in BOMS:
        if raw.startswith(bom):
            return enc, "proven", f"{enc} (BOM mark at the start)"
    try:
        raw.decode("utf-8")
        return "utf-8", "proven", ""
    except UnicodeDecodeError:
        pass
    text = raw.decode("utf-8", errors="replace")
    broken = text.count("\ufffd")
    good = sum(1 for ch in text if ord(ch) > 127 and ch != "\ufffd")   # accents that ARE valid UTF-8
    if good >= 20 and broken <= good // 100:      # at least 99% of the special characters are fine UTF-8
        return "utf-8-broken", "guessed", f"mostly UTF-8, {broken} broken byte(s) shown as \ufffd"
    try:
        raw.decode("cp1252")
        return "cp1252", "guessed", "not UTF-8; read as Windows-1252 (a guess: check accents look right)"
    except UnicodeDecodeError:
        return "latin-1", "guessed", "not UTF-8 or Windows-1252; read as Latin-1 (a guess: check accents)"


def _decode(raw, enc):
    if enc == "utf-8-broken":
        return raw.decode("utf-8", errors="replace")
    return raw.decode(enc)


def _table_name(path, layer=""):
    return "t_" + re.sub(r"\W", "_", Path(path).stem + "_" + layer)[:60]


def _from_frame(con, name, frame):
    frame.insert(0, "_row", range(1, len(frame) + 1))
    con.register("frame_view", frame)
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM frame_view")
    con.unregister("frame_view")


def read_csv(path, con=None):
    path = Path(path)
    sid, file = original_name(path)
    con = con or duckdb.connect()
    raw = path.read_bytes()
    enc, sure, why = detect_encoding(raw)
    src, notes = path, [f"encoding: {why}"] if why else []
    if enc != "utf-8":                       # DuckDB reads plain UTF-8: make a UTF-8 copy once
        CACHE.mkdir(parents=True, exist_ok=True)
        src = CACHE / (path.name + ".utf8.csv")
        text = _decode(raw, enc).lstrip(chr(0xFEFF))
        src.write_text(text, encoding="utf-8")
        notes.append(f"cached UTF-8 copy {src.name}")
    name = _table_name(path)
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT row_number() OVER () AS _row, * "
                f"FROM read_csv('{src}', all_varchar=true, header=true)")
    rec = Records(sid, file, "", name, con, f"{enc} ({sure})", notes=notes)
    first = rec.columns[0] if rec.columns else ""
    if first.startswith(chr(0xFEFF)):
        con.execute(f'ALTER TABLE {name} RENAME "{first}" TO "{first.lstrip(chr(0xfeff))}"')
        rec.notes.append("a BOM mark was stuck to the first column name; removed")
    wkt = [c for c in rec.columns if c.lower() in ("wkt_geom", "wkt", "geometry", "geom")]
    if wkt:
        kinds = rec.sql(f'SELECT DISTINCT upper(split_part(trim("{wkt[0]}"), \' \', 1)) FROM rows')
        if len(kinds) == 1:
            rec.geometry = kinds[0][0].title()
    return rec


def read_geojson(path, con=None):
    path = Path(path)
    sid, file = original_name(path)
    con = con or duckdb.connect()
    features = json.loads(path.read_text(encoding="utf-8"))["features"]
    props = [{k: (None if v is None else (json.dumps(v) if isinstance(v, (dict, list)) else str(v)))
              for k, v in (f.get("properties") or {}).items()} for f in features]
    frame = pd.DataFrame(props, dtype="object")
    kinds = {(f.get("geometry") or {}).get("type") for f in features}
    name = _table_name(path)
    _from_frame(con, name, frame)
    rec = Records(sid, file, "", name, con)
    if len(kinds) == 1 and None not in kinds:
        rec.geometry = kinds.pop()
    elif None in kinds:
        rec.notes.append(f"{sum(1 for f in features if not f.get('geometry'))} features have NO geometry")
    return rec

def _text(v):
    """A JSON value as text, exactly as the file writes it: 15 -> '15', true -> 'true', null -> empty."""
    if v is None:
        return None
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def read_json(path, con=None):
    """A .json file that is a list of records: one object = one row. A GeoJSON inside .json goes to read_geojson."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "features" in data:
        return read_geojson(path, con)
    if not (isinstance(data, list) and data and all(isinstance(r, dict) for r in data)):
        raise ValueError(f"{path.name} is JSON but not a list of records (it may be metadata)")
    sid, file = original_name(path)
    con = con or duckdb.connect()
    frame = pd.DataFrame([{k: _text(v) for k, v in r.items()} for r in data], dtype="object")
    name = _table_name(path)
    _from_frame(con, name, frame)
    rec = Records(sid, file, "", name, con, "utf-8 (proven)")
    keys = {tuple(r) for r in data}
    if len(keys) > 1:
        rec.notes.append(f"records have {len(keys)} different sets of fields; a missing field reads as empty")
    return rec

def read_gpkg(path, con=None):
    """Every table of a GeoPackage (a SQLite file), read-only. Returns {layer: Records}."""
    path = Path(path)
    sid, file = original_name(path)
    con = con or duckdb.connect()
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    layers = [r[0] for r in db.execute("SELECT table_name FROM gpkg_contents")]
    geom_cols = dict(db.execute("SELECT table_name, column_name FROM gpkg_geometry_columns").fetchall())
    geom_types = dict(db.execute("SELECT table_name, geometry_type_name FROM gpkg_geometry_columns").fetchall())
    out = {}
    for layer in layers:
        cols = [r[1] for r in db.execute(f'PRAGMA table_info("{layer}")') if r[1] != geom_cols.get(layer)]
        rows = db.execute(f'SELECT {", ".join(chr(34) + c + chr(34) for c in cols)} FROM "{layer}"').fetchall()
        frame = pd.DataFrame([[None if v is None else str(v) for v in r] for r in rows], columns=cols, dtype="object")
        name = _table_name(path, layer)
        _from_frame(con, name, frame)
        rec = Records(sid, file, layer, name, con)
        rec.geometry = (geom_types.get(layer) or "").title()
        out[layer] = rec
    db.close()
    return out


def read_records(path, con=None):
    """Any supported file -> {layer name ('' for one-table files): Records}."""
    suffix = Path(path).suffix.lower()
    if suffix == ".csv":
        return {"": read_csv(path, con)}
    if suffix == ".geojson":
        return {"": read_geojson(path, con)}
    if suffix == ".gpkg":
        return read_gpkg(path, con)
    if suffix == ".json":
        return {"": read_json(path, con)}
    raise ValueError(f"not a records file this reader knows: {Path(path).name}")
