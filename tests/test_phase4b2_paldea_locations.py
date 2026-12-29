"""Registry validation and compatibility with existing Scarlet/Violet acquisition IDs."""
from copy import deepcopy
import math

import pytest

from engine.data_loader import load_json
from engine.paldea_locations import MapPoint, PaldeaLocationRegistry, paldea_locations


def test_registry_coverage_and_coordinate_contract():
    registry = paldea_locations()
    assert registry.map_asset == "paldea_map_base.png"
    assert registry.reference_size == (1960, 1960)
    assert registry.locations
    for loc in registry.locations:
        assert registry.require(loc.id) is loc
        assert registry.require(loc.name) is loc
        for alias in loc.aliases:
            assert registry.require(alias) is loc
        if loc.point is not None:
            assert loc.point.as_pixels(*registry.reference_size) == pytest.approx(loc.reference_pixel)
            assert registry.marker(loc.id).precision == loc.precision
        else:
            assert registry.marker(loc.id) is None


def test_named_areas_aliases_and_unknown_locations():
    registry = paldea_locations()
    one = registry.require("South Province (Area One)")
    assert one.id == "south_province_area_one"
    assert registry.require("south province area 1") == one
    assert registry.require("South_Province_Area_One") == one
    assert registry.require("South Province Area Two") != one
    assert registry.require("pokémon_league").id == "pokemon_league"
    assert registry.require("Naranja Academy") == registry.require("Uva Academy")
    assert registry.require("Glaseado Gym") != registry.require("Glaseado Mountain")
    assert registry.resolve("Location unverified") is None
    assert registry.marker("Location unverified") is None
    with pytest.raises(KeyError):
        registry.require("Location unverified")
    assert registry.resolve_many(["Pokémon League", "pokemon_league", "Cascarrafa"]) == (
        registry.require("pokemon_league"), registry.require("cascarrafa"),
    )


def test_existing_sv_acquisition_references_all_resolve():
    registry = paldea_locations()
    ids = set()
    for record in load_json("journey_pokemon"):
        games = record["Game"]
        if not isinstance(games, list) or not {"Scarlet", "Violet"}.intersection(games):
            continue
        for acquisition in [record["primary_acquisition"], *record.get("alternate_acquisitions", [])]:
            map_ids = acquisition.get("map_locations", [])
            if not map_ids:
                continue
            for key in map_ids:
                ids.add(key)
                registry.require(key)
            assert registry.resolve(acquisition["location"]) is not None
    assert "cabo_poco" in ids


def test_level_ranges_are_local_and_unknowns_stay_unknown():
    registry = paldea_locations()
    assert registry.require("Socarrat Trail").level_range == (54, 65)
    assert registry.require("Los Platos").level_range == (3, 8)
    assert registry.require("West Province Area Three").level_range == (28, 31)
    assert registry.require("Glaseado Mountain").level_range == (36, 50)
    assert registry.require("South Province Area One").level_range == (3, 8)
    assert registry.require("South Province").level_range is None
    cavern = registry.require("Alfornada Cavern")
    assert cavern.parent_id == "south_province_area_six"
    assert cavern.level_range is None
    assert cavern.reference_pixel == (372, 1569)
    assert registry.marker(cavern.id).precision == "landmark"


def test_marker_precision_and_exact_point_override():
    registry = paldea_locations()
    assert registry.marker("Cascarrafa").precision == "landmark"
    assert registry.marker("Asado Desert").precision == "region"
    point = registry.point_from_reference(490, 1274)
    assert point == MapPoint(0.25, 0.65)
    marker = registry.marker("Asado Desert", exact_point=point)
    assert marker.precision == "exact" and marker.point == point
    assert marker.point.as_pixels(600, 800) == pytest.approx((150, 520))
    assert registry.marker("Asado Desert").point != point
    assert registry.marker("Alfornada Cavern", exact_point=point).point == point
    assert registry.marker("unrecognized place", exact_point=point) is None


@pytest.mark.parametrize("xy", [(-0.01, 0), (0, 1.1), (math.inf, 0), (0, math.nan), (True, 0)])
def test_invalid_normalized_coordinates(xy):
    with pytest.raises(ValueError):
        MapPoint(*xy)


@pytest.mark.parametrize("mutator", [
    lambda rows: rows.append(deepcopy(rows[0])),
    lambda rows: rows[0]["aliases"].append(rows[1]["name"]),
    lambda rows: rows[0].update(parent_id="unknown"),
    lambda rows: rows[0].update(parent_id=rows[0]["id"]),
    lambda rows: rows[4].update(reference_pixel=[-1, 12]),
    lambda rows: rows[4].update(level_range=[30, 15]),
    lambda rows: rows[4].update(precision="unlocated"),
])
def test_invalid_registry_records_are_rejected(mutator):
    document = deepcopy(load_json("paldea_locations"))
    mutator(document["locations"])
    with pytest.raises(ValueError):
        PaldeaLocationRegistry(document)


def test_existing_map_alignment_uses_registry():
    pytest.importorskip("flet")
    from ui.components.paldea_map import MAP_SIZE, MAP_ASSET
    registry = paldea_locations()
    assert MAP_SIZE == registry.reference_size[0] and MAP_ASSET == registry.map_asset


@pytest.mark.parametrize("province", ["South", "East", "West", "North"])
def test_broad_province_has_approximate_reference(province):
    registry = paldea_locations()
    loc = registry.require(f"{province} Province")
    assert loc.kind == "group"
    assert registry.marker(loc.id).precision == "region"
    assert loc.level_range is None
    assert registry.marker("Paldea Watchtowers") is None
