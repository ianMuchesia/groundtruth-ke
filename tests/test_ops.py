"""Tests for the maths desk (S1.4).

The real-file tests recompute published Train numbers. They must match to the
last digit: 0.01 off is a wrong answer.
Run from the project root:  pytest -q tests/test_ops.py
"""
from decimal import Decimal
from pathlib import Path

import pytest

from gtke.layout import find_tables
from gtke.lookup import lookup
from gtke.ops import (NotANumber, Quantity, UnitMismatch, base_unit, difference, divide, fmt, from_found,
                      numbers_in, percent_change, points_difference, ratio_percent, round_final, share, total)
from gtke.tables import read_workbook

SRC = Path(__file__).resolve().parents[1] / "data" / "sources"
BUS01 = SRC / "SRC_f9068c4ee468__bus01.ods"
BUS03 = SRC / "SRC_275feba90619__bus03.ods"
BUS04II = SRC / "SRC_8512b6d57ce4__bus04ii.ods"
HSY = SRC / "SRC_d0ba40e73d2c__Paakaupunkiseudun_energiankulutus_1990_ja_2000-2024.xlsx"
needs_data = pytest.mark.skipif(not SRC.exists(), reason="competition data not present")
D = Decimal


# ---- the rules (no data needed) ------------------------------------------------------

def test_decimal_has_no_float_error():
    assert 0.1 + 0.2 != 0.3                                  # the float trap
    a, b = Quantity(D("0.1")), Quantity(D("0.2"))
    assert total(a, b).value == D("0.3")                     # Decimal is exact


def test_round_half_up_once():
    assert round_final(Quantity(D("2.345")), 2) == D("2.35")     # school rounding
    assert round_final(Quantity(D("2.344999")), 2) == D("2.34")
    assert round_final(Quantity(D("87.6")), 2) == D("87.60")     # keeps 2 places


def test_rounding_early_gives_a_different_answer():
    helsinki, espoo = Quantity(D("45.454"), "%"), Quantity(D("51.095"), "%")
    late = round_final(points_difference(espoo, helsinki), 2)
    early = round_final(Quantity(D("51.10"), "%"), 2) - round_final(Quantity(D("45.45"), "%"), 2)
    assert (late, early) == (D("5.64"), D("5.65"))           # why we round only at the end


def test_units():
    assert base_unit("millions") == "" and base_unit("£ millions") == "£" and base_unit("GWh") == "GWh"
    with pytest.raises(UnitMismatch):
        difference(Quantity(D(1), "GWh"), Quantity(D(1), "kWh"))
    with pytest.raises(UnitMismatch):
        points_difference(Quantity(D(1), "%"), Quantity(D(1), "GWh"))


def test_mixed_sizes_are_scaled():
    km = Quantity(D("22.3"), "billions", 10**9)
    trips = Quantity(D("3672"), "millions", 10**6)
    assert round_final(divide(km, trips), 2) == D("6.07")    # without scaling: 0.01
    assert round_final(difference(km, trips), 0) == D("18628000000")


def test_numbers_in_sentence():
    assert numbers_in("Total rose by 1,964.06 GWh, or 8.07%.") == [D("1964.06"), D("8.07")]
    assert fmt(D("1964.06")) == "1,964.06"


# ---- Train numbers, recomputed ----------------------------------------------------------

@needs_data
def test_london_and_rest_of_england_shown_values():
    s = read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"]
    q = lambda year, col, use: from_found(lookup(s, row=year, col=col), use)
    london = ratio_percent(q("2025", "London", "shown"), q("2019", "London", "shown"))
    rest = ratio_percent(q("2025", "England outside London", "shown"), q("2019", "England outside London", "shown"))
    assert round_final(london, 2) == D("82.85")
    assert round_final(rest, 2) == D("87.60")
    # The stored-value trap: the same cells, stored, give a wrong answer.
    assert round_final(ratio_percent(q("2025", "London", "stored"), q("2019", "London", "stored")), 2) == D("82.88")
    assert [r.cell for r in london.receipts] == ["H29", "H23"]


@needs_data
def test_km_per_journey_shown_values():
    km = from_found(lookup(read_workbook(BUS03, only_sheet="BUS03a_km")["BUS03a_km"], row="2025", col="England"), "shown")
    trips = from_found(lookup(read_workbook(BUS01, only_sheet="BUS01a")["BUS01a"], row="2025", col="England"), "shown")
    result = divide(km, trips, unit="km per journey")
    assert round_final(result, 2) == D("6.07")
    assert {r.file for r in result.receipts} == {"bus03.ods", "bus01.ods"}


@needs_data
def test_helsinki_metropolitan_totals_stored_values():
    s = read_workbook(HSY)["Tulokset"]
    tables = find_tables(s)
    q = lambda row, year, has_row: from_found(
        lookup(s, row=row, col=year, block="PKS", unit="GWh", has_row=has_row, tables=tables))
    rise = difference(q("Yhteensä", "2024", "Kaukolämpö"), q("Yhteensä", "2023", "Kaukolämpö"))
    pct = percent_change(q("Yhteensä", "2024", "Kaukolämpö"), q("Yhteensä", "2023", "Kaukolämpö"))
    homes = difference(q("Asuminen", "2024", "Asuminen"), q("Asuminen", "2023", "Asuminen"))
    assert round_final(rise, 2) == D("1964.06") and rise.unit == "GWh"
    assert round_final(pct, 2) == D("8.07")
    assert round_final(homes, 2) == D("31.02")


@needs_data
def test_residential_share_helsinki_espoo():
    s = read_workbook(HSY)["Tulokset"]
    tables = find_tables(s)
    q = lambda city, row: from_found(
        lookup(s, row=row, col="2024", block=city, unit="GWh", has_row="Asuminen", tables=tables))
    hel = share(q("Helsinki", "Asuminen"), q("Helsinki", "Yhteensä"))
    esp = share(q("Espoo", "Asuminen"), q("Espoo", "Yhteensä"))
    assert (round_final(hel, 2), round_final(esp, 2)) == (D("45.45"), D("51.09"))
    assert round_final(points_difference(esp, hel), 2) == D("5.64")


@needs_data
def test_largest_city_increase():
    s = read_workbook(HSY)["Tulokset"]
    tables = find_tables(s)
    q = lambda city, year: from_found(
        lookup(s, row="Yhteensä", col=year, block=city, unit="GWh", has_row="Kaukolämpö", tables=tables))
    rises = {c: difference(q(c, "2024"), q(c, "2023")) for c in ("Helsinki", "Espoo", "Vantaa")}
    growth = {c: percent_change(q(c, "2024"), q(c, "2023")) for c in ("Helsinki", "Espoo", "Vantaa")}
    top_rise = max(rises, key=lambda c: rises[c].value)
    top_growth = max(growth, key=lambda c: growth[c].value)
    assert (top_rise, round_final(rises[top_rise], 2)) == ("Helsinki", D("1424.36"))
    assert (top_growth, round_final(growth[top_growth], 2)) == ("Helsinki", D("10.75"))


@needs_data
def test_z_is_refused_never_zero():
    s = read_workbook(BUS04II, only_sheet="BUS04aii")["BUS04aii"]
    with pytest.raises(NotANumber, match="not applicable"):
        from_found(lookup(s, row="2022", col="English metropolitan areas"), "shown")
