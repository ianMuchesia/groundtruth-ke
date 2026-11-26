"""Tests for the records reader and its operations (S1, second half).
Numbers marked (Train) are published Train answers. Run:  pytest -q tests/test_records.py
"""
from decimal import Decimal
from pathlib import Path
import datetime as dt

import pytest

from gtke.record_ops import (RecordError, count, count_by_group, count_where, date_difference, date_order,
                             duplicates, earliest_latest, matching_rows, parse_number, set_difference, value)
from gtke.records import detect_encoding, read_records, value_style


SRC = Path(__file__).resolve().parents[1] / "data" / "sources"
needs_data = pytest.mark.skipif(not SRC.exists(), reason="competition data not present")


def one(name, layer=""):
    path = next(SRC.glob(f"*__{name}"))
    return read_records(path)[layer]


# ---- rules (no data needed) ------------------------------------------------------------------

def test_value_styles():
    assert value_style(["2018-04-20", "2011-05-27"]).startswith("date ISO")
    assert value_style(["20/04/2018"]).startswith("date day/month/year")
    assert value_style(["295649,90"]).startswith("decimal number, COMMA")
    assert value_style(["", None]) == "always empty"


def test_numbers_with_comma_decimal_and_thousands():
    assert parse_number("295649,90", "decimal number, COMMA (12,5)") == Decimal("295649.90")
    assert parse_number("1,234", "number with thousands commas (1,234)") == Decimal("1234")


def test_date_order_is_proven_or_flagged():
    assert date_order(["25/05/2018", "04/10/2016"]) == ("day-first", True)     # 25 can only be a day
    assert date_order(["05/25/2018"]) == ("month-first", True)
    assert date_order(["04/10/2016"]) == ("day-first", False)                  # not provable: flagged
    assert date_order(["2018-04-20"]) == ("year-first", True)


def test_encoding_detection_proves_or_flags():
    text = "Côté façade, Kraków, naïve"
    assert detect_encoding(text.encode("utf-8"))[:2] == ("utf-8", "proven")
    assert detect_encoding(text.encode("utf-8-sig"))[:2] == ("utf-8-sig", "proven")
    assert detect_encoding(text.encode("utf-16"))[:2] == ("utf-16", "proven")       # BOM FF FE
    assert detect_encoding("Côté façade".encode("cp1252"))[:2] == ("cp1252", "guessed")
    assert detect_encoding(b"abc \x81 def \xe9")[:2] == ("latin-1", "guessed")      # 0x81: not Windows-1252
    mostly = ("é" * 400).encode("utf-8") + b" \xe9 "                                  # one broken byte
    assert detect_encoding(mostly)[:2] == ("utf-8-broken", "guessed")
    # A Polish Windows-1250 file decodes as Windows-1252 WITHOUT error but with wrong letters:
    # that is exactly why one-byte encodings are only ever "guessed".
    assert detect_encoding("Łódź, żółć".encode("cp1250"))[1] == "guessed"




# ---- the reader on tricky files ------------------------------------------------------------------

@needs_data
def test_windows_1252_file_is_read_and_flagged():
    r = one("outremont.csv")
    assert r.encoding == "cp1252 (guessed)" and r.count() == 7683
    assert any("Windows-1252" in n for n in r.notes)



@needs_data
def test_bom_removed_from_column_name():
    r = one("station-hours.csv")
    assert not r.columns[0].startswith(chr(0xFEFF))


@needs_data
def test_map_file_without_locations_is_noticed():
    r = one("certificates-2022.geojson")
    assert r.geometry == "" and any("NO geometry" in n for n in r.notes)


@needs_data
def test_id_card_facts_liverpool():
    card = one("tpo-trees.csv").card()
    assert "1,571 rows, each row is one Point" in card
    assert "confirmed-date: filled 1,495/1,571" in card
    assert "date day/month/year" in card
    assert "one row per 'fid'" in card


# ---- operations, checked against facts we know --------------------------------------------------

@needs_data
def test_counts_and_filters():
    trees = one("tpo-trees.csv")
    assert count(trees).value == 1571
    no_conf = count_where(trees, "confirmed-date", "empty")
    assert no_conf.value == 76
    # a filter and its opposite split the set exactly (architecture section 7)
    assert no_conf.value + count_where(trees, "confirmed-date", "not_empty").value == 1571
    orders = one("trees-dataset-2026-06-23.csv")
    assert count_where(orders, "name", "contains", "woolton").value == 26
    assert "filter name contains woolton, 26 rows" in count_where(orders, "name", "contains", "woolton").locator()


@needs_data
def test_group_counts_add_up_to_the_total():
    zones = one("zones-2026-06-23.geojson")
    groups = count_by_group(zones, "tree-preservation-zone-type").value
    assert sum(groups.values()) == count(zones).value == 727
    assert set(groups) == {"Group", "Area", "Woodland"}


@needs_data
def test_dates_in_three_styles():
    orders, zones, trees = one("trees-dataset-2026-06-23.csv"), one("zones-2026-06-23.geojson"), one("tpo-trees.csv")
    assert earliest_latest(orders, "made_date", "min").value.year < 1980
    assert earliest_latest(zones, "entry_date", "max").value <= dt.date(2026, 6, 23)
    in_2025 = count_where(trees, "made-date", "in_year", "2025").value
    before = count_where(trees, "made-date", "before", "2025").value
    after = count_where(trees, "made-date", "after", "2024-12-31").value
    assert in_2025 > 0 and before + after == 1571          # every made-date is either side of 1 Jan 2025


@needs_data
def test_unknown_column_gives_a_clear_message():
    with pytest.raises(RecordError, match="Did you mean 'confirmed-date'"):
        count_where(one("tpo-trees.csv"), "confirmed_date", "empty")


# ---- the 2 Liverpool Train questions ------------------------------------------------------------

@needs_data
def test_train_1bbb3964_reference_sets_match():                  # (Train)
    csv_refs = one("tpo-trees.csv")
    gpkg = one("trees.gpkg", "ezytreevcurrenttpotrees")
    only_csv, only_gpkg = set_difference(csv_refs, "reference", gpkg, "reference")
    assert only_csv.value == [] and only_gpkg.value == []      # "no CSV-only or GeoPackage-only references"
    assert duplicates(csv_refs, "reference").value == {}       # "neither file contains duplicates"
    assert duplicates(gpkg, "reference").value == {}
    assert "tpo-trees.csv, field reference" in only_csv.locator()
    assert "trees.gpkg, layer ezytreevcurrenttpotrees, field reference" in only_gpkg.locator()


@needs_data
def test_train_1d78cef6_tpo453_dates():                          # (Train)
    orders = one("trees-dataset-2026-06-23.csv")
    f = date_difference(orders, "reference", "TPO453", "made_date", "confirmed_date")
    assert f.value == {"from": dt.date(2018, 4, 20), "to": dt.date(2018, 5, 25), "days": 35}
    assert value(orders, "made_date", "reference", "TPO453").value == "2018-04-20"
    assert f.evidence("made 20 April 2018, confirmed 25 May 2018").startswith(
        "SRC_5b6ce878f23c | trees-dataset-2026-06-23.csv, field reference, made_date, confirmed_date, "
        "filter reference = TPO453, row ")
    
    
    
    
def test_json_record_list(tmp_path):
    p = tmp_path / "SRC_000000000000__mini.json"
    p.write_text('[{"ID": "A1", "Height": 15, "Spread": 4.5, "Ok": true, "Street": "  ABBEY DRIVE "},'
                 ' {"ID": "A2", "Height": null, "Street": ""}]', encoding="utf-8")
    rec = read_records(p)[""]
    assert rec.count() == 2
    assert rec.sql('SELECT "Height", "Spread", "Ok", "Street" FROM rows ORDER BY _row') == [
        ("15", "4.5", "true", "  ABBEY DRIVE "), (None, None, None, "")]   # kept as written; null stays empty
    assert "2 different sets of fields" in rec.card()


def test_json_that_is_not_records_is_refused(tmp_path):
    p = tmp_path / "SRC_000000000000__meta.json"
    p.write_text('{"title": "a catalogue page"}', encoding="utf-8")
    with pytest.raises(ValueError, match="not a list of records"):
        read_records(p)
