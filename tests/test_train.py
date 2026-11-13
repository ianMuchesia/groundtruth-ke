"""Train regression test (S0 step 5).

Reproduces the nine Train reference answers directly from the source files,
with NO model. Run after every change: if one of these breaks, we broke a reader.
Before reading a number, each test also checks the labels around it (year, place,
row name), so a shifted row or column fails loudly instead of giving a wrong number.

Run from the project root:  pytest -q tests/test_train.py
Needs the competition data in data/ (skipped otherwise).
"""


import csv
import datetime as dt
import json
import re
import sqlite3
import zipfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import openpyxl
import pytest
from lxml import etree
from pyproj import Transformer
from shapely import transform as shapely_transform
from shapely.geometry import shape




SRC = Path(__file__).resolve().parents[1] / "data" / "sources"
pytestmark = pytest.mark.skipif(not SRC.exists(), reason="competition data not present")


# ---- small helpers -----------------------------------------------------------

def r2(x):
    """Round half-up to 2 decimals and return text, e.g. 82.848 -> '82.85'."""
    return str(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


ODS = {"table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
       "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
       "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0"}
T, O = "{%s}" % ODS["table"], "{%s}" % ODS["office"]



def col_number(letters):
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def ods_cells(path, sheet, refs):
    """{'H23': (stored value or None, displayed text)} for cells on one ODS sheet.

    An ODS file stores BOTH the real value (office:value) and the text shown on screen (text:p).
    """
    want = {}
    for ref in refs:
        m = re.fullmatch(r"([A-Z]+)(\d+)", ref)
        want[(int(m.group(2)), col_number(m.group(1)))] = ref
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
                        shown = " ".join("".join(p.itertext()) for p in tc.findall("text:p", ODS))
                        stored = tc.get(O + "value")
                        out[want[(row, col)]] = (float(stored) if stored is not None else None, shown)
    return out


def shown_number(text):
    """'2,198' -> 2198.0"""
    return float(text.replace(",", ""))


UNIT_WORDS = {"thousands": 1e3, "millions": 1e6, "billions": 1e9}


def unit_multiplier(path, sheet):
    """Read the unit line above an ODS table, e.g. 'Passenger journeys (millions)' -> 1e6."""
    cells = ods_cells(path, sheet, [f"A{r}" for r in range(1, 11)])
    for _ref, (_stored, text) in sorted(cells.items(), key=lambda kv: int(kv[0][1:])):
        m = re.search(r"\((thousands|millions|billions)\)", text.lower())
        if m:
            return UNIT_WORDS[m.group(1)], text
    raise ValueError(f"no unit line found in {path.name} {sheet}")


# ---- urban_greenery: Liverpool tree preservation orders ----------------------



def test_06ffb5b9_zone_area_hectares():
    data = json.loads((SRC / "SRC_4b81bb5b1c48__zones-2026-06-23.geojson").read_text(encoding="utf-8"))
    feat = next(f for f in data["features"]
                if f.get("id") == "1912/A1" or f["properties"].get("reference") == "1912/A1")
    geom = shape(feat["geometry"])        # longitude/latitude, used as published: no repair
    assert geom.is_valid
    to_bng = Transformer.from_crs(4326, 27700, always_xy=True)   # British National Grid, metres
    projected = shapely_transform(geom, lambda xy: np.column_stack(to_bng.transform(xy[:, 0], xy[:, 1])))
    assert r2(projected.area / 10_000) == "3.48"


def test_1bbb3964_reference_sets_match():
    with open(SRC / "SRC_013eda19f72a__tpo-trees.csv", encoding="utf-8-sig", newline="") as f:
        csv_refs = [row["reference"] for row in csv.DictReader(f)]
    con = sqlite3.connect(f"file:{SRC / 'SRC_5ddbc42bcd4a__trees.gpkg'}?mode=ro", uri=True)
    gpkg_refs = [r[0] for r in con.execute("SELECT reference FROM ezytreevcurrenttpotrees")]
    con.close()
    assert set(csv_refs) - set(gpkg_refs) == set()          # nothing only in the CSV
    assert set(gpkg_refs) - set(csv_refs) == set()          # nothing only in the GeoPackage
    assert len(csv_refs) == len(set(csv_refs))              # no duplicates in the CSV
    assert len(gpkg_refs) == len(set(gpkg_refs))            # no duplicates in the GeoPackage




def test_1d78cef6_tpo453_dates():
    with open(SRC / "SRC_5b6ce878f23c__trees-dataset-2026-06-23.csv", encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["reference"] == "TPO453"]
    assert len(rows) == 1                                   # exactly one matching row
    made = dt.date.fromisoformat(rows[0]["made_date"])
    confirmed = dt.date.fromisoformat(rows[0]["confirmed_date"])
    assert (str(made), str(confirmed)) == ("2018-04-20", "2018-05-25")
    assert (confirmed - made).days == 35                    # excluding the starting day


# ---- transport: UK bus statistics (use DISPLAYED values) ----------------------

BUS01 = SRC / "SRC_f9068c4ee468__bus01.ods"
BUS03 = SRC / "SRC_275feba90619__bus03.ods"


def test_0840316b_z_means_not_applicable():
    c = ods_cells(SRC / "SRC_8512b6d57ce4__bus04ii.ods", "BUS04aii", ["A3", "A26", "C26", "D26"])
    assert "[z] = not applicable" in c["A3"][1]             # the sheet's own code legend
    assert c["A26"][1] == "2022"                            # year ending March 2022
    assert c["C26"] == (None, "[z]") and c["D26"] == (None, "[z]")   # text codes, not zeros


def test_2e0fb2b9_recovery_vs_2019_displayed_values():
    c = ods_cells(BUS01, "BUS01a", ["A23", "A29", "H8", "T8", "H23", "T23", "H29", "T29"])
    assert (c["A23"][1], c["A29"][1]) == ("2019", "2025")
    assert (c["H8"][1], c["T8"][1]) == ("London", "England outside London")
    london = shown_number(c["H29"][1]) / shown_number(c["H23"][1]) * 100
    rest = shown_number(c["T29"][1]) / shown_number(c["T23"][1]) * 100
    assert (r2(london), r2(rest)) == ("82.85", "87.60")
    # The trap: stored values give a different (wrong) answer.
    assert r2(c["H29"][0] / c["H23"][0] * 100) == "82.88"


def test_41108499_km_per_journey_with_units_read_from_the_sheets():
    km_unit, km_label = unit_multiplier(BUS03, "BUS03a_km")
    jny_unit, jny_label = unit_multiplier(BUS01, "BUS01a")
    assert (km_unit, jny_unit) == (1e9, 1e6), (km_label, jny_label)   # billions vs millions
    km = ods_cells(BUS03, "BUS03a_km", ["A29", "E8", "E29"])
    jny = ods_cells(BUS01, "BUS01a", ["A29", "P8", "P29"])
    assert km["A29"][1] == jny["A29"][1] == "2025"
    assert km["E8"][1] == jny["P8"][1] == "England"
    per_journey = shown_number(km["E29"][1]) * km_unit / (shown_number(jny["P29"][1]) * jny_unit)
    assert r2(per_journey) == "6.07"


# ---- buildings_energy: Helsinki region energy (use STORED values) -------------

@pytest.fixture(scope="module")
def hsy():
    wb = openpyxl.load_workbook(
        SRC / "SRC_d0ba40e73d2c__Paakaupunkiseudun_energiankulutus_1990_ja_2000-2024.xlsx", data_only=True)
    ws = wb["Tulokset"]
    assert (ws["Z2"].value, ws["AA2"].value) == (2023, 2024)      # year header
    return lambda ref: ws[ref].value


def test_0b7af6de_region_total_vs_housing(hsy):
    assert (hsy("A9"), hsy("A11")) == ("Yhteensä", "Asuminen")   # total, housing
    total_rise = hsy("AA9") - hsy("Z9")
    assert r2(total_rise) == "1964.06"
    assert r2(total_rise / hsy("Z9") * 100) == "8.07"
    assert r2(hsy("AA11") - hsy("Z11")) == "31.02"


def test_3d9a1704_housing_share_helsinki_vs_espoo(hsy):
    assert (hsy("A15"), hsy("A28")) == ("Helsinki", "Espoo")      # block names above each city
    helsinki = hsy("AA24") / hsy("AA22") * 100
    espoo = hsy("AA37") / hsy("AA35") * 100
    assert (r2(helsinki), r2(espoo), r2(espoo - helsinki)) == ("45.45", "51.09", "5.64")


def test_4abd19dd_largest_increase_and_growth(hsy):
    blocks = {"Helsinki": (15, 22), "Espoo": (28, 35), "Vantaa": (41, 48)}   # (name row, total row)
    rise, growth = {}, {}
    for city, (name_row, total_row) in blocks.items():
        assert hsy(f"A{name_row}") == city and hsy(f"A{total_row}") == "Yhteensä"
        rise[city] = hsy(f"AA{total_row}") - hsy(f"Z{total_row}")
        growth[city] = rise[city] / hsy(f"Z{total_row}") * 100
    biggest = max(rise, key=rise.get)
    fastest = max(growth, key=growth.get)
    assert (biggest, r2(rise[biggest])) == ("Helsinki", "1424.36")
    assert (fastest, r2(growth[fastest])) == ("Helsinki", "10.75")