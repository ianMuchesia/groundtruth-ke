"""Tests for looking up a value by its labels (S1.3).
Run from the project root:  pytest -q tests/test_lookup.py
"""
from decimal import Decimal
from pathlib import Path

import pytest

from gtke.layout import find_tables
from gtke.lookup import Ambiguous, NotFound, lookup, match_label, normalise, to_decimal
from gtke.tables import read_workbook

SRC = Path(__file__).resolve().parents[1] / "data" / "sources"
BUS01 = SRC / "SRC_f9068c4ee468__bus01.ods"
BUS04II = SRC / "SRC_8512b6d57ce4__bus04ii.ods"
HSY = SRC / "SRC_d0ba40e73d2c__Paakaupunkiseudun_energiankulutus_1990_ja_2000-2024.xlsx"
needs_data = pytest.mark.skipif(not SRC.exists(), reason="competition data not present")


# ---- matching rules (no data needed) ---------------------------------------------------

def test_normalise():
    assert normalise("English  Metropolitan Areas [note 3]") == "english metropolitan areas"
    assert normalise("Rail & Bus") == "rail and bus"


def test_exact_beats_loose():
    labels = {1: "London", 2: "England outside London"}
    assert match_label("london", labels) == ("exact", [1])


def test_loose_needs_every_word():
    labels = {1: "English metropolitan areas", 2: "Scotland"}
    assert match_label("metropolitan areas", labels) == ("loose", [1])
    assert match_label("metropolitan wales", labels) == (None, [])


def test_to_decimal():
    assert to_decimal("2,198") == Decimal("2198")
    assert to_decimal("82.85%") == Decimal("82.85")
    assert to_decimal("[z]") is None


# ---- real files -----------------------------------------------------------------------

@needs_data
def test_london_2019():
    sheet = read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"]
    f = lookup(sheet, row="2019", col="London")
    assert f.receipt.cell == "H23" and f.how == "exact"
    assert f.value("shown") == Decimal("2198")
    assert abs(f.value("stored") - Decimal("2197.786121")) < Decimal("0.000001")
    assert (f.unit, f.multiplier) == ("millions", 1_000_000)
    assert f.receipt.locator() == "bus01.ods, sheet BUS01a, cell H23"


@needs_data
def test_year_as_number_works_too():
    sheet = read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"]
    assert lookup(sheet, row=2019, col="london").receipt.cell == "H23"


@needs_data
def test_london_never_matches_england_outside_london():
    sheet = read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"]
    assert lookup(sheet, row="2019", col="England outside London").receipt.cell == "T23"


@needs_data
def test_metropolitan_is_ambiguous():
    sheet = read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"]
    with pytest.raises(Ambiguous):          # "metropolitan" and "non-metropolitan" both fit
        lookup(sheet, row="2019", col="metropolitan")


@needs_data
def test_typo_is_not_found_with_suggestion():
    sheet = read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"]
    with pytest.raises(NotFound, match="london") as err:
        lookup(sheet, row="2019", col="Londn")
    assert "Row '2019' not found" not in str(err.value)     # only the failing side gets hints



@needs_data
def test_z_code_is_not_zero():
    sheet = read_workbook(BUS04II, only_sheet="BUS04aii")["BUS04aii"]
    f = lookup(sheet, row="2022", col="English metropolitan areas")
    assert f.receipt.cell == "C26"
    assert f.kind == "code" and f.code_meaning == "not applicable"
    assert f.value() is None                 # never 0


@needs_data
def test_helsinki_total_needs_a_table_choice():
    sheet = read_workbook(HSY)["Tulokset"]
    tables = find_tables(sheet)
    # "Yhteensä" (total) + "2023" is in 20 tables: 5 areas x 2 blocks x (GWh and per-resident).
    with pytest.raises(Ambiguous):
        lookup(sheet, row="Yhteensä", col="2023", tables=tables)
    # Area + unit still leaves 2: the by-energy-type block (Z9) and the by-sector block (Z14).
    with pytest.raises(Ambiguous, match="Z9.*Z14"):
        lookup(sheet, row="Yhteensä", col="2023", block="PKS", unit="GWh", tables=tables)
    # Naming a row that only the energy-type block has makes it ONE cell.
    f = lookup(sheet, row="Yhteensä", col="2023", block="PKS", unit="GWh", has_row="Kaukolämpö", tables=tables)
    assert f.receipt.cell == "Z9"
    assert f.value() == Decimal("24343.613981368828")
    assert lookup(sheet, row="Yhteensä", col="2023", block="PKS", unit="GWh",
                  has_row="Asuminen", tables=tables).receipt.cell == "Z14"


@needs_data
def test_helsinki_per_resident_table():
    sheet = read_workbook(HSY)["Tulokset"]
    f = lookup(sheet, row="Kaukolämpö", col="2024", block="Helsinki", unit="kWh")
    assert f.receipt.cell == "BE16" and f.unit == "kWh"      # header BE15 = 2024
