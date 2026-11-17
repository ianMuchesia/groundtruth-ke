"""Tests for finding tables inside a sheet (S1.2).
Run from the project root:  pytest -q tests/test_layout.py
"""
from pathlib import Path

import pytest

from gtke.layout import clean_label, find_tables, is_code, parse_legend, parse_unit, read_notes
from gtke.tables import read_workbook

SRC = Path(__file__).resolve().parents[1] / "data" / "sources"
BUS01 = SRC / "SRC_f9068c4ee468__bus01.ods"
BUS03 = SRC / "SRC_275feba90619__bus03.ods"
BUS04II = SRC / "SRC_8512b6d57ce4__bus04ii.ods"
HSY = SRC / "SRC_d0ba40e73d2c__Paakaupunkiseudun_energiankulutus_1990_ja_2000-2024.xlsx"
needs_data = pytest.mark.skipif(not SRC.exists(), reason="competition data not present")


# ---- small helpers (no data needed) -------------------------------------------------

def test_parse_unit():
    assert parse_unit("Passenger journeys (millions)") == ("millions", 1_000_000)
    assert parse_unit("Passenger kilometres (billions)") == ("billions", 1_000_000_000)
    assert parse_unit("£ (millions)") == ("£ millions", 1_000_000)
    assert parse_unit("Energiankulutus (GWh)") == ("GWh", 1)
    assert parse_unit("no brackets here") == (None, 1)


def test_parse_legend():
    text = "Some shorthand is used in this table, [z] = not applicable, [r] = revision, [p] = provisional."
    assert parse_legend(text) == {"z": "not applicable", "r": "revision", "p": "provisional"}


def test_clean_label():
    assert clean_label("English metropolitan areas [note 3]") == "English metropolitan areas"
    assert clean_label("Scotland [note 2]") == "Scotland"


# ---- DfT bus workbooks ------------------------------------------------------------------

@needs_data
def test_bus01_one_table_with_unit_and_legend():
    tables = find_tables(read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"])
    assert len(tables) == 1
    t = tables[0]
    assert (t.header_row, t.first_row, t.last_row) == (8, 9, 29)
    assert t.corner == "Year ending March"
    assert t.columns[8] == "London"                      # column H
    assert t.rows[23] == "2019"                          # row 23
    assert (t.unit, t.multiplier) == ("millions", 1_000_000)
    assert t.legend["z"] == "not applicable"


@needs_data
def test_bus03_billions():
    t = find_tables(read_workbook(BUS03, only_sheet="BUS03a_km")["BUS03a_km"])[0]
    assert (t.unit, t.multiplier) == ("billions", 1_000_000_000)
    assert t.columns[6] == "Scotland"                    # "[note 2]" removed
    assert t.column_notes[6] == ["2"]


@needs_data
def test_bus04ii_codes_and_notes():
    wb = read_workbook(BUS04II)
    sheet = wb["BUS04aii"]
    t = find_tables(sheet)[0]
    assert t.columns[3] == "English metropolitan areas"
    assert t.column_notes[3] == ["3"]
    assert t.unit == "£ millions"
    assert is_code(sheet["C26"]) and t.legend["z"] == "not applicable"
    assert not is_code(sheet["B26"])
    notes = read_notes(wb)
    assert notes["3"].startswith("Refers to the six Combined Authorities")
    assert len(notes) == 9


# ---- Helsinki (HSY) energy workbook --------------------------------------------------------

@needs_data
def test_hsy_twenty_tables_side_by_side():
    tables = find_tables(read_workbook(HSY)["Tulokset"])
    assert len(tables) == 20                             # 5 areas x 2 blocks x 2 side-by-side
    left = [t for t in tables if t.first_col == 1]
    right = [t for t in tables if t.first_col == 31]     # column AE
    assert [t.header_row for t in left] == [2, 10, 15, 23, 28, 36, 41, 49, 54, 62]
    assert [t.corner for t in left][::2] == ["PKS", "Helsinki", "Espoo", "Vantaa", "Kauniainen"]
    assert all(t.unit == "GWh" for t in left)
    assert all(t.unit == "kWh" for t in right)           # title sits in AC1, belongs to AE table


@needs_data
def test_hsy_helsinki_block():
    t = next(t for t in find_tables(read_workbook(HSY)["Tulokset"]) if t.header_row == 15 and t.first_col == 1)
    assert (t.first_row, t.last_row) == (16, 22)
    assert t.rows[22] == "Yhteensä"
    assert t.columns[26] == "2023" and t.columns[27] == "2024"   # Z, AA
    assert t.columns[28].startswith("Muutos-%")                   # AB: publisher's own % change
