"""Tests for maps (S2): the map ID card, the grid rules, measuring, and the 9th Train answer.
Run from the project root:  pytest -q tests/test_geo.py
"""
from decimal import Decimal
from pathlib import Path

import pytest

from gtke.geo import GeoError, area, check_numbers, count_inside, count_within, distance, read_geo, read_wkt_csv
from gtke.plan import PlanError, run_plan
from gtke.records import read_records

SRC = Path(__file__).resolve().parents[1] / "data" / "sources"
pytestmark = pytest.mark.skipif(not SRC.exists(), reason="competition data not present")
ZONES, TREES_CSV, GPKG, TREES_GJ = "SRC_4b81bb5b1c48", "SRC_013eda19f72a", "SRC_5ddbc42bcd4a", "SRC_0e8ca062c66a"
BNG = "EPSG:27700"


def layer(name, which=""):
    return read_geo(next(SRC.glob(f"*__{name}")))[which]


@pytest.fixture(scope="module")
def zones():
    return layer("zones-2026-06-23.geojson")


# ---- the map ID card ------------------------------------------------------------------------------

def test_card_liverpool_zones(zones):
    card = zones.card()
    assert "727 features" in card and "GeoJSON default (lon/lat, longitude first)" in card
    assert "3 x Self-intersection, 1 x Ring Self-intersection" in card


def test_card_zurich_drawings_too_few_points():
    assert "200 x Too few points" in layer("tree-parts-view.geojson").card()


def test_card_dublin_no_location_and_lille_mixed_shapes():
    assert "22 features have NO location" in layer("certificates-2022.geojson").card()
    assert "MultiPolygon 98, Point 2" in layer("Buildings.geojson").card()


def test_card_geopackage_states_its_grid():
    gp = layer("trees.gpkg", "ezytreevcurrenttpotrees")
    assert gp.crs == "EPSG:27700" and len(gp.features) == 1571


# ---- the grid rules ------------------------------------------------------------------------------

def test_no_grid_no_measurement(zones):
    with pytest.raises(GeoError, match="no grid given"):
        area(zones, "reference", "1912/A1", "")
    with pytest.raises(GeoError, match="in degrees"):
        area(zones, "reference", "1912/A1", "EPSG:4326")


def test_csv_grid_must_be_given():
    trees = read_wkt_csv(read_records(next(SRC.glob("*__tpo-trees.csv")))[""], "wkt_geom")
    assert "NOT STATED" in trees.card()
    with pytest.raises(GeoError, match="NOT STATED"):
        count_within(trees, trees, "reference", "TPO527.T3", 10, BNG)


def test_metres_called_degrees_are_refused():
    wrong = read_wkt_csv(read_records(next(SRC.glob("*__tpo-trees.csv")))[""], "wkt_geom", "EPSG:4326")
    with pytest.raises(GeoError, match="those are not degrees"):
        check_numbers(wrong)


# ---- measuring --------------------------------------------------------------------------------------

def test_train_06ffb5b9_zone_area_hectares(zones):                     # (Train) 3.48 ha
    f = area(zones, "reference", "1912/A1", BNG)
    assert round(f.value["ha"], 2) == 3.48 and abs(f.value["m2"] - 34803.12) < 0.01
    assert "zones-2026-06-23.geojson, field reference, filter reference = 1912/A1, area on EPSG:27700" in f.locator()


def test_broken_zone_is_measured_as_published_and_flagged(zones):
    f = area(zones, "reference", "2037/A1", BNG)
    assert abs(f.value["m2"] - 62909.3) < 0.1
    assert "measured as published, not repaired" in f.notes[0]


def test_no_area_is_unknown_not_zero():
    with pytest.raises(GeoError, match="too few corner points.*unknown, not 0"):
        parts = layer("tree-parts-view.geojson")
        area(parts, "id", parts.features[0].fid, "EPSG:2056")
    lille = layer("Buildings.geojson")
    dot = next(f for f in lille.features if f.geometry is not None and f.geometry.geom_type == "Point")
    with pytest.raises(GeoError, match="a Point has no area"):
        area(lille, "id", dot.fid, "EPSG:2154")


def test_same_answer_from_three_files_in_two_grids(zones):
    csv_trees = read_wkt_csv(read_records(next(SRC.glob("*__tpo-trees.csv")))[""], "wkt_geom", BNG)
    counts = {count_inside(x, zones, "reference", "1912/A1", BNG).value
              for x in (csv_trees, layer("trees.gpkg", "ezytreevcurrenttpotrees"), layer("trees-2026-06-23.geojson"))}
    assert counts == {3}


def test_distance_and_within(zones):
    assert distance(zones, "reference", "1912/A1", zones, "reference", "1912/A1", BNG).value == 0
    inv = layer("inventory.geojson")
    near = count_within(inv, inv, "id", inv.features[0].fid, 100, "EPSG:2056")
    assert near.value >= 1                                             
    # at least the tree itself


# ---- map steps in a plan ------------------------------------------------------------------------------

def test_train_06ffb5b9_as_a_plan():
    r = run_plan({"use": "stored", "places": 2, "steps": [
        {"id": "a", "op": "area", "source": ZONES, "key_field": "reference", "key": "1912/A1",
         "grid": BNG, "unit": "ha"}], "report": ["a"]})
    assert r.report["a"] == Decimal("3.48")
    assert r.evidence[0].startswith(f"{ZONES} | zones-2026-06-23.geojson, field reference, filter reference = 1912/A1")


def test_plan_count_inside_from_a_csv_needs_its_grid():
    plan = {"use": "stored", "steps": [
        {"id": "n", "op": "count_inside", "source": TREES_CSV, "wkt_column": "wkt_geom", "source_crs": BNG,
         "zone_source": ZONES, "key_field": "reference", "key": "1912/A1", "grid": BNG}], "report": ["n"]}
    assert run_plan(plan).report["n"] == 3
    del plan["steps"][0]["source_crs"]
    r = run_plan(plan)
    assert r.status == "not supported" and "NOT STATED" in r.reasons[0]
    del plan["steps"][0]["wkt_column"]
    with pytest.raises(PlanError, match="wkt_column"):
        run_plan(plan)
