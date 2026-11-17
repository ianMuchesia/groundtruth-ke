"""Tests for the spreadsheet reader with receipts (S1.1).
Run from the project root:  pytest -q tests/test_tables.py
"""
from pathlib import Path

import pytest

from gtke.tables import a1, col_letters, col_number, original_name, parse_a1, read_workbook, sheet_names

SRC = Path(__file__).resolve().parents[1] / "data" / "sources"
BUS01 = SRC / "SRC_f9068c4ee468__bus01.ods"
HSY = SRC / "SRC_d0ba40e73d2c__Paakaupunkiseudun_energiankulutus_1990_ja_2000-2024.xlsx"
needs_data = pytest.mark.skipif(not SRC.exists(), reason="competition data not present")


# ---- addresses (no data needed) ---------------------------------------------------

@pytest.mark.parametrize("n, letters", [(1, "A"), (8, "H"), (26, "Z"), (27, "AA"), (28, "AB"), (52, "AZ"), (53, "BA")])
def test_column_letters_both_ways(n, letters):
    assert col_letters(n) == letters
    assert col_number(letters) == n


def test_a1_both_ways():
    assert a1(23, 8) == "H23"
    assert parse_a1("AA35") == (35, 27)
    with pytest.raises(ValueError):
        parse_a1("35AA")


def test_original_name():
    assert original_name("data/sources/SRC_f9068c4ee468__bus01.ods") == ("SRC_f9068c4ee468", "bus01.ods")


# ---- real files ---------------------------------------------------------------------

@needs_data
def test_ods_keeps_stored_and_shown_values():
    sheet = read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"]
    h23 = sheet["H23"]
    assert h23.shown == "2,198"                      # what a person sees
    assert h23.stored == pytest.approx(2197.786121)  # what the file really stores
    assert sheet["H8"].text == "London"
    assert sheet["A7"].text == "Passenger journeys (millions)"


@needs_data
def test_ods_receipt_points_to_the_original_file_and_cell():
    cell = read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"]["H23"]
    assert cell.receipt.source_id == "SRC_f9068c4ee468"
    assert cell.receipt.file == "bus01.ods"
    assert cell.receipt.locator() == "bus01.ods, sheet BUS01a, cell H23"


@needs_data
def test_ods_text_code_cells_are_text_not_zero():
    sheet = read_workbook(SRC / "SRC_8512b6d57ce4__bus04ii.ods", only_sheet="BUS04aii")["BUS04aii"]
    assert sheet["C26"].stored == "[z]"
    assert sheet["C26"].shown == "[z]"


@needs_data
def test_ods_sheet_names_without_reading_cells():
    assert sheet_names(BUS01)[:4] == ["Cover_Sheet", "Table_of_Contents", "Notes", "BUS01a"]


@needs_data
def test_xlsx_stored_values_and_receipt():
    sheet = read_workbook(HSY)["Tulokset"]
    z9 = sheet["Z9"]
    assert z9.stored == pytest.approx(24343.613981368828)
    assert z9.shown is None                          # number rendering for XLSX: still to do
    assert sheet["A15"].text == "Helsinki"
    assert z9.receipt.locator() == (
        "Paakaupunkiseudun_energiankulutus_1990_ja_2000-2024.xlsx, sheet Tulokset, cell Z9")


@needs_data
def test_empty_cells_are_not_stored():
    sheet = read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"]
    assert sheet["B1"] is None                       # nothing there
    assert sheet.max_row < 1000                      # trailing empty rows are skipped, not materialised
