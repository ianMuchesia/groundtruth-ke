"""Reproduce the nine Train reference answers directly from the frozen sources.

Inspection/regression script only: no model calls, no Test data.
Run from the project root:  .venv/bin/python tests/reproduce_train.py
Exit code 0 = all nine match the reference values quoted in Train.csv.

Dependencies: lxml (ODS cells), openpyxl (XLSX), shapely + pyproj (area), stdlib csv/sqlite3.
"""
import csv
import datetime as dt
import json
import re
import sqlite3
import sys
import zipfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import openpyxl
from lxml import etree
from pyproj import Transformer
from shapely import transform as shp_transform
from shapely.geometry import shape

SRC = Path(__file__).resolve().parents[1] / "data" / "sources"

ODS_NS = {"table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
          "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
          "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0"}
T = "{%s}" % ODS_NS["table"]
O = "{%s}" % ODS_NS["office"]


def r2(x):
    """Round half-up to 2 dp, as a string, for comparison with reference text."""
    return str(Decimal(repr(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _col(letters):
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def ods_cells(path, sheet, refs):
    """Return {ref: (stored_value_or_None, displayed_text)} for A1 refs on one ODS sheet."""
    want = {}
    for ref in refs:
        m = re.fullmatch(r"([A-Z]+)(\d+)", ref)
        want[(int(m.group(2)), _col(m.group(1)))] = ref
    last_row = max(r for r, _ in want)
    root = etree.fromstring(zipfile.ZipFile(path).read("content.xml"))
    table = next(t for t in root.iter(T + "table") if t.get(T + "name") == sheet)
    out, row = {}, 0
    for tr in table.iter(T + "table-row"):
        for _ in range(int(tr.get(T + "number-rows-repeated", "1"))):
            row += 1
            if row > last_row:
                return out
            col = 0
            for tc in tr:
                if tc.tag not in (T + "table-cell", T + "covered-table-cell"):
                    continue
                for _ in range(int(tc.get(T + "number-columns-repeated", "1"))):
                    col += 1
                    if (row, col) in want:
                        shown = " ".join("".join(p.itertext()) for p in tc.findall("text:p", ODS_NS))
                        stored = tc.get(O + "value")
                        out[want[(row, col)]] = (float(stored) if stored is not None else None, shown)
    return out


def displayed_number(text):
    return float(text.replace(",", ""))


results = []


def check(qid, label, got, expected):
    ok = got == expected
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {qid}  {label}: got {got!r}, expected {expected!r}")


# --- urban_greenery: Liverpool TPO -------------------------------------------------------
def q06ffb5b9():
    data = json.loads((SRC / "SRC_4b81bb5b1c48__zones-2026-06-23.geojson").read_text())
    feat = next(f for f in data["features"] if f.get("id") == "1912/A1" or f["properties"].get("reference") == "1912/A1")
    geom = shape(feat["geometry"])  # lon/lat; no repair, no make_valid
    to_bng = Transformer.from_crs(4326, 27700, always_xy=True)
    projected = shp_transform(geom, lambda xy: __import__("numpy").column_stack(to_bng.transform(xy[:, 0], xy[:, 1])))
    check("06ffb5b9", "zone 1912/A1 area ha (valid=%s)" % geom.is_valid, r2(projected.area / 10_000), "3.48")


def q1bbb3964():
    with open(SRC / "SRC_013eda19f72a__tpo-trees.csv", encoding="utf-8-sig", newline="") as f:
        csv_refs = [r["reference"] for r in csv.DictReader(f)]
    con = sqlite3.connect(f"file:{SRC / 'SRC_5ddbc42bcd4a__trees.gpkg'}?mode=ro", uri=True)
    gpkg_refs = [r[0] for r in con.execute("SELECT reference FROM ezytreevcurrenttpotrees")]
    con.close()
    got = (len(set(csv_refs) - set(gpkg_refs)), len(set(gpkg_refs) - set(csv_refs)),
           len(csv_refs) - len(set(csv_refs)), len(gpkg_refs) - len(set(gpkg_refs)))
    check("1bbb3964", "(csv_only, gpkg_only, csv_dups, gpkg_dups)", got, (0, 0, 0, 0))


def q1d78cef6():
    with open(SRC / "SRC_5b6ce878f23c__trees-dataset-2026-06-23.csv", encoding="utf-8-sig", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["reference"] == "TPO453")
    made = dt.date.fromisoformat(row["made_date"])
    confirmed = dt.date.fromisoformat(row["confirmed_date"])
    check("1d78cef6", "made, confirmed, days", (str(made), str(confirmed), (confirmed - made).days),
          ("2018-04-20", "2018-05-25", 35))


# --- transport: DfT bus (displayed-value convention) ---------------------------------------
def q0840316b():
    c = ods_cells(SRC / "SRC_8512b6d57ce4__bus04ii.ods", "BUS04aii", ["A3", "C26", "D26"])
    legend_says_na = "[z] = not applicable" in c["A3"][1]
    check("0840316b", "legend defines [z] as n/a; C26,D26 are [z] strings",
          (legend_says_na, c["C26"], c["D26"]), (True, (None, "[z]"), (None, "[z]")))


def q2e0fb2b9():
    c = ods_cells(SRC / "SRC_f9068c4ee468__bus01.ods", "BUS01a", ["H23", "T23", "H29", "T29"])
    d = {k: displayed_number(v[1]) for k, v in c.items()}
    london = d["H29"] / d["H23"] * 100
    rest = d["T29"] / d["T23"] * 100
    check("2e0fb2b9", "London %, England outside London % (displayed values)", (r2(london), r2(rest)), ("82.85", "87.60"))
    s = {k: v[0] for k, v in c.items()}
    print(f"      note: stored values would give {r2(s['H29'] / s['H23'] * 100)} and {r2(s['T29'] / s['T23'] * 100)} (wrong)")


def q41108499():
    km = ods_cells(SRC / "SRC_275feba90619__bus03.ods", "BUS03a_km", ["E29"])["E29"][1]       # billions of passenger-km
    jny = ods_cells(SRC / "SRC_f9068c4ee468__bus01.ods", "BUS01a", ["P29"])["P29"][1]         # millions of journeys
    per_journey = displayed_number(km) * 1e9 / (displayed_number(jny) * 1e6)
    check("41108499", "km per journey (22.3 bn pkm / 3,672 m journeys)", r2(per_journey), "6.07")


# --- buildings_energy: HSY (stored-value convention) ----------------------------------------
def _hsy():
    wb = openpyxl.load_workbook(SRC / "SRC_d0ba40e73d2c__Paakaupunkiseudun_energiankulutus_1990_ja_2000-2024.xlsx", data_only=True)
    ws = wb["Tulokset"]
    return lambda a: ws[a].value


def q0b7af6de(g):
    total = g("AA9") - g("Z9")
    check("0b7af6de", "total delta GWh, pct, residential delta",
          (r2(total), r2(total / g("Z9") * 100), r2(g("AA11") - g("Z11"))), ("1964.06", "8.07", "31.02"))


def q3d9a1704(g):
    hel = g("AA24") / g("AA22") * 100
    esp = g("AA37") / g("AA35") * 100
    check("3d9a1704", "Helsinki %, Espoo %, pp", (r2(hel), r2(esp), r2(esp - hel)), ("45.45", "51.09", "5.64"))


def q4abd19dd(g):
    rows = {"Helsinki": 22, "Espoo": 35, "Vantaa": 48}
    delta = {c: g(f"AA{r}") - g(f"Z{r}") for c, r in rows.items()}
    pct = {c: delta[c] / g(f"Z{r}") * 100 for c, r in rows.items()}
    best_d = max(delta, key=delta.get)
    best_p = max(pct, key=pct.get)
    check("4abd19dd", "argmax delta, argmax pct", (best_d, r2(delta[best_d]), best_p, r2(pct[best_p])),
          ("Helsinki", "1424.36", "Helsinki", "10.75"))


if __name__ == "__main__":
    q06ffb5b9(); q1bbb3964(); q1d78cef6()
    q0840316b(); q2e0fb2b9(); q41108499()
    g = _hsy(); q0b7af6de(g); q3d9a1704(g); q4abd19dd(g)
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)
