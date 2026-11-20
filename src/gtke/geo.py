"""Maps (S2): read shapes, check them, and measure them honestly.

A map file = a list of FEATURES. Each feature has a GEOMETRY (where: a point, a line, a
fence around an area) and PROPERTIES (what: the facts, like one row of a table).

Three rules, each learned from the real files:

1. NEVER GUESS THE GRID. Coordinates are either DEGREES (longitude, latitude) or METRES on a
   national grid (British National Grid EPSG:27700, UTM zone 33 EPSG:25833, Swiss EPSG:2056...).
   - The grid comes from the file (GeoJSON "crs", GeoPackage srs_id) or, for GeoJSON with none
     stated, from the GeoJSON standard: degrees, LONGITUDE FIRST (Google Maps shows latitude first!).
   - A CSV with a WKT column states nothing: the grid must come from the question or the guide.
   - Areas and distances are measured on the grid the QUESTION names. No grid named: we stop.
2. CHECK THE NUMBERS MAKE SENSE. Degrees must lie within -180..180 / -90..90. A "degrees" file
   whose numbers are 391,039 is wrong, and we stop instead of measuring nonsense.
3. NEVER REPAIR, NEVER HIDE. Broken shapes are measured AS PUBLISHED and reported with the reason
   (a fence crossing itself, too few corner points). A shape with too few points has NO area
   (unknown), not 0. A feature without geometry is "no location", not 0.
"""

import json
import re
import sqlite3
from collections import Counter
from functools import lru_cache
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapely
from pyproj import CRS, Transformer
from shapely.geometry import shape
from shapely.validation import explain_validity

from gtke.record_ops import Fact
from gtke.tables import original_name

LONLAT = "EPSG:4326"


class GeoError(Exception):
    """The map question cannot be answered honestly (unknown grid, impossible coordinates...)."""


@dataclass
class Feature:
    row: int                  # 1-based position in the file (for receipts)
    fid: object               # the feature's own id, if any
    geometry: object          # shapely geometry, or None = no location
    properties: dict


@dataclass
class GeoLayer:
    source_id: str
    file: str
    layer: str
    crs: str                  # e.g. "EPSG:4326", "EPSG:27700", or "" if not stated anywhere
    crs_how: str              # "stated in file", "GeoJSON default (lon/lat)", "NOT STATED"
    features: list
    notes: list = field(default_factory=list)

    # -- facts about the shapes ------------------------------------------------------------
    def problems(self):
        """{feature row: reason} for every broken shape (as published, never repaired)."""
        out = {}
        for f in self.features:
            g = f.geometry
            if g is None or g.is_empty:
                continue
            if not g.is_valid:
                out[f.row] = explain_validity(g).split("[")[0].strip()
        return out

    def bounds(self):
        geoms = [f.geometry for f in self.features if f.geometry is not None and not f.geometry.is_empty]
        return tuple(shapely.total_bounds(geoms)) if geoms else None

    def card(self):
        """The map ID card: grid, shape types, number range, broken shapes, missing locations."""
        types = Counter("no location" if f.geometry is None or f.geometry.is_empty else f.geometry.geom_type
                        for f in self.features)
        reasons = Counter(self.problems().values())
        lines = [f"{self.file}{' / ' + self.layer if self.layer else ''}: {len(self.features):,} features",
                 f"  grid: {self.crs or '?'} ({self.crs_how})",
                 f"  shapes: {', '.join(f'{k} {v:,}' for k, v in types.most_common())}"]
        b = self.bounds()
        if b:
            lines.append(f"  numbers range: x {b[0]:,.4f} .. {b[2]:,.4f}, y {b[1]:,.4f} .. {b[3]:,.4f}")
        lines.append("  broken shapes: " + (", ".join(f"{n:,} x {r}" for r, n in reasons.items()) or "none"))
        lines += [f"  note: {n}" for n in self.notes]
        return "\n".join(lines)

    # -- finding features ----------------------------------------------------------------
    def find(self, field_name, value):
        """The ONE feature whose property (or its id, with field_name='id') equals value."""
        def get(f):
            return f.fid if field_name == "id" else f.properties.get(field_name)
        hits = [f for f in self.features if get(f) is not None and str(get(f)).strip() == str(value).strip()]
        if len(hits) != 1:
            raise GeoError(f"{len(hits)} features have {field_name} = {value!r} in {self.file}; expected exactly 1")
        return hits[0]


# ---- the grid rules --------------------------------------------------------------------------

def check_numbers(layer):
    """Rule 2: degrees must look like degrees. Raises GeoError if they cannot be."""
    b = layer.bounds()
    if b and layer.crs and CRS.from_user_input(layer.crs).is_geographic:
        if not (-180 <= b[0] <= b[2] <= 180 and -90 <= b[1] <= b[3] <= 90):
            raise GeoError(f"{layer.file} is said to be in degrees ({layer.crs_how}) but its numbers are "
                           f"x {b[0]:,.0f}..{b[2]:,.0f}, y {b[1]:,.0f}..{b[3]:,.0f}: those are not degrees. Stopping.")


@lru_cache(maxsize=32)
def _converter(from_crs, to_crs):
    return Transformer.from_crs(from_crs, to_crs, always_xy=True)   # built ONCE per pair of grids


def on_grid(geoms, from_crs, to_crs):
    """Move one shape, or an array of shapes, to another grid. always_xy: longitude first (GeoJSON)."""
    if from_crs == to_crs:
        return geoms
    tr = _converter(from_crs, to_crs)
    return shapely.transform(geoms, lambda xy: np.column_stack(tr.transform(xy[:, 0], xy[:, 1])))


def _measuring_grid(layer, grid):
    """Rule 1: the question must name a grid in metres, and the layer's own grid must be known."""
    if not grid:
        raise GeoError("no grid given for measuring: the question or guide must name one (e.g. EPSG:27700)")
    if not layer.crs:
        raise GeoError(f"{layer.file}: its grid is NOT STATED; the question or guide must say which it is")
    if CRS.from_user_input(grid).is_geographic:
        raise GeoError(f"{grid} is in degrees: areas and distances must be measured on a grid in metres")
    check_numbers(layer)


# ---- readers -------------------------------------------------------------------------------

def _crs_name(raw):
    if not raw:
        return ""
    if "CRS84" in raw.upper():
        return LONLAT
    m = re.search(r"EPSG::?(\d+)", raw, re.I)
    return f"EPSG:{m.group(1)}" if m else raw


def read_geojson_layer(path):
    path = Path(path)
    sid, file = original_name(path)
    d = json.loads(path.read_text(encoding="utf-8"))
    stated = _crs_name((d.get("crs") or {}).get("properties", {}).get("name", ""))
    feats = []
    for i, f in enumerate(d.get("features", []), 1):
        g = f.get("geometry")
        feats.append(Feature(i, f.get("id"), shape(g) if g else None, f.get("properties") or {}))
    layer = GeoLayer(sid, file, "", stated or LONLAT,
                     "stated in file" if stated else "GeoJSON default (lon/lat, longitude first)", feats)
    missing = sum(1 for f in feats if f.geometry is None)
    if missing:
        layer.notes.append(f"{missing:,} features have NO location")
    return layer


def _gpkg_geometry(blob):
    """A GeoPackage geometry blob = a small 'GP' header + standard WKB."""
    if blob is None:
        return None
    flags = blob[3]
    if flags & 0b10000:                       # the 'empty geometry' flag
        return None
    envelope = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 0b111]
    return shapely.from_wkb(bytes(blob[8 + envelope:]))


def read_gpkg_layers(path):
    path = Path(path)
    sid, file = original_name(path)
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    out = {}
    for table, col, srs in db.execute("SELECT table_name, column_name, srs_id FROM gpkg_geometry_columns").fetchall():
        cols = [r[1] for r in db.execute(f'PRAGMA table_info("{table}")')]
        feats = []
        for i, row in enumerate(db.execute(f'SELECT * FROM "{table}"'), 1):
            props = {c: v for c, v in zip(cols, row) if c != col}
            feats.append(Feature(i, props.get("fid", i), _gpkg_geometry(row[cols.index(col)]), props))
        out[table] = GeoLayer(sid, file, table, f"EPSG:{srs}", "stated in file", feats)
    db.close()
    return out


def read_wkt_csv(records, wkt_column, crs=""):
    """A CSV with a WKT column (from the records reader). Its grid is never in the file: pass crs."""
    cols = ["_row", *records.columns]
    feats = []
    for vals in records.sql("SELECT * FROM rows ORDER BY _row"):
        props = dict(zip(cols, vals))
        text = props.get(wkt_column)
        geom = shapely.from_wkt(text) if text and text.strip() else None
        feats.append(Feature(props.pop("_row"), None, geom, props))
    return GeoLayer(records.source_id, records.file, "", crs,
                    "given by the question/guide" if crs else "NOT STATED (CSV)", feats)


def read_geo(path):
    """Any supported map file -> {layer name: GeoLayer}."""
    suffix = Path(path).suffix.lower()
    if suffix == ".geojson":
        return {"": read_geojson_layer(path)}
    if suffix == ".gpkg":
        return read_gpkg_layers(path)
    raise ValueError(f"not a map file this reader knows: {Path(path).name}")


# ---- measuring ----------------------------------------------------------------------------

def _no_area_reason(g):
    if g is None or g.is_empty:
        return "the feature has no location"
    if g.geom_type in ("Point", "MultiPoint", "LineString", "MultiLineString"):
        return f"a {g.geom_type} has no area"
    if "Too few points" in explain_validity(g):
        return "the shape has too few corner points to enclose an area"
    return None


def area(layer, field_name, value, grid):
    """Area of ONE feature on the named grid, AS PUBLISHED (never repaired). Value: {'m2', 'ha'}."""
    _measuring_grid(layer, grid)
    f = layer.find(field_name, value)
    why = _no_area_reason(f.geometry)
    if why:
        raise GeoError(f"{field_name} = {value}: {why}; its area is unknown, not 0")
    g = on_grid(f.geometry, layer.crs, grid)
    notes = [] if g.is_valid else [f"shape is broken ({explain_validity(g).split('[')[0].strip()}); "
                                   "measured as published, not repaired"]
    m2 = g.area
    return Fact({"m2": m2, "ha": m2 / 10_000}, layer, (field_name,), f"{field_name} = {value}, area on {grid}",
                (f.row,), notes)


def _located(layer, grid):
    """(row, shape on grid) for every feature that has a location: all converted in one go."""
    keep = [f for f in layer.features if f.geometry is not None and not f.geometry.is_empty]
    moved = on_grid(np.array([f.geometry for f in keep], dtype=object), layer.crs, grid)
    return list(zip((f.row for f in keep), moved))


def count_inside(points, zones, field_name, value, grid):
    """How many features of `points` lie inside ONE zone (its edge included), both moved to `grid`."""
    _measuring_grid(points, grid)
    _measuring_grid(zones, grid)
    zone = zones.find(field_name, value)
    if _no_area_reason(zone.geometry):
        raise GeoError(f"{field_name} = {value}: {_no_area_reason(zone.geometry)}")
    z = on_grid(zone.geometry, zones.crs, grid)
    rows = tuple(r for r, p in _located(points, grid) if z.covers(p))
    notes = [] if z.is_valid else ["the zone's shape is broken; tested as published"]
    missing = sum(1 for f in points.features if f.geometry is None)
    if missing:
        notes.append(f"{missing:,} features have no location and cannot be tested")
    return Fact(len(rows), points, (), f"inside {zones.file} {field_name} = {value} (grid {grid})", rows, notes)


def count_within(points, target, field_name, value, metres, grid):
    """How many features of `points` are within `metres` of ONE target feature (the edge included)."""
    _measuring_grid(points, grid)
    _measuring_grid(target, grid)
    t = on_grid(target.find(field_name, value).geometry, target.crs, grid)
    rows = tuple(r for r, p in _located(points, grid) if p.distance(t) <= float(metres))
    return Fact(len(rows), points, (), f"within {metres} m of {target.file} {field_name} = {value} (grid {grid})", rows)


def distance(a, field_a, value_a, b, field_b, value_b, grid):
    """Shortest distance in metres between two features (0 if they touch or overlap)."""
    _measuring_grid(a, grid)
    _measuring_grid(b, grid)
    ga = on_grid(a.find(field_a, value_a).geometry, a.crs, grid)
    gb = on_grid(b.find(field_b, value_b).geometry, b.crs, grid)
    return Fact(ga.distance(gb), a, (field_a,), f"distance to {b.file} {field_b} = {value_b} (grid {grid})")
