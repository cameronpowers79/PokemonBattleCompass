"""Real catalog compatibility, grouping, category filters and read-only previews."""
from copy import deepcopy
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from engine.paldea_locations import MapPoint, paldea_locations
from engine.paldea_objectives import ObjectiveCatalog, group_markers, filter_objectives, serebii_locations_url


def test_corrected_acquisition_and_cavern_anchor():
    objective = ObjectiveCatalog("Violet").preview("glimmora")
    first, second = objective.markers
    assert [m.location_id for m in objective.markers] == ["east_province_area_three", "west_province_area_two"]
    assert first.target == second.target == "Glimmet"
    assert "Lv. 23" in first.detail and not objective.missing
    assert first.locations_url == "https://www.serebii.net/pokedex-sv/glimmet/locations.shtml"
    cavern = paldea_locations().marker("alfornada_cavern")
    assert cavern.point.as_pixels(1960, 1960) == pytest.approx((372, 1569))
    assert cavern.precision == "landmark"


@pytest.mark.parametrize("game", ["Scarlet", "Violet"])
def test_girafarig_standard_and_fixed_spawn(game):
    first, fixed = ObjectiveCatalog(game).preview("farigiraf").markers
    assert first.location_id == fixed.location_id == "west_province_area_two"
    assert first.precision == "region" and fixed.precision == "exact"
    assert fixed.method == "fixed_spawn"
    assert fixed.point.as_pixels(1960, 1960) == pytest.approx((272, 972))
    assert fixed.locations_url == "https://www.serebii.net/pokedex-sv/girafarig/locations.shtml"


@pytest.mark.parametrize("name,slug", [("Great Tusk","greattusk"), ("Flabébé","flabebe"),
    ("Paldean Wooper","wooper"), ("Indeedee Female","indeedee"), ("Wo-Chien","wo-chien")])
def test_serebii_slug(name, slug):
    assert serebii_locations_url(name) == f"https://www.serebii.net/pokedex-sv/{slug}/locations.shtml"


def test_two_location_priority():
    row = {"id":"sample", "pokemon":"Sample", "Game":["Violet"],
        "primary_acquisition":{"map_locations":["south_province_area_one"], "method":"wild_encounter"},
        "alternate_acquisitions":[
            {"map_locations":["south_province_area_two"], "method":"wild_encounter"},
            {"map_locations":["west_province_area_two"], "method":"fixed_spawn", "map_position":[0.15,0.45]}]}
    markers = ObjectiveCatalog("Violet", pokemon_rows=[row]).preview("sample").markers
    assert [m.location_id for m in markers] == ["south_province_area_one","west_province_area_two"]
    row["alternate_acquisitions"].pop()
    assert [m.location_id for m in ObjectiveCatalog("Violet", pokemon_rows=[row]).preview("sample").markers] == [
        "south_province_area_one","south_province_area_two"]


def test_game_filter_and_unknown_location():
    scarlet, violet = ObjectiveCatalog("Scarlet"), ObjectiveCatalog("Violet")
    assert scarlet.preview("armarouge") is not None and scarlet.preview("ceruledge") is None
    assert violet.preview("ceruledge") is not None and violet.preview("armarouge") is None
    assert violet.preview("not-real") is None
    fixture = ObjectiveCatalog("Violet", pokemon_rows=[
        {"id":"broad", "pokemon":"Broad", "Game":["Violet"], "primary_acquisition":{"map_locations":["south_province"]}},
        {"id":"unknown", "pokemon":"Unknown", "Game":["Violet"], "primary_acquisition":{"map_locations":["paldea_watchtowers"],"location":"Paldea Watchtowers"}}])
    broad = fixture.preview("broad")
    assert broad.markers[0].point == paldea_locations().require("South Province").point
    assert broad.markers[0].precision == "region" and not broad.missing
    unknown = fixture.preview("unknown")
    assert not unknown.markers and "Paldea Watchtowers" in unknown.missing
    with pytest.raises(ValueError):
        ObjectiveCatalog("Sword")


def test_saved_plans_individual_ids_obtained_and_starter():
    catalog = ObjectiveCatalog("Violet")
    state = {"planned_pokemon_ids": ["pawmot", "pawmot~2", "clodsire", "skeledirge", "glimmora"],
             "pokemon_objectives": [{"id": "pawmot", "obtained": True}]}
    before = deepcopy(state)
    objectives = catalog.pending(state, starter="Sprigatito")
    assert state == before
    assert {o.id for o in objectives} == {"pokemon:pawmot~2", "pokemon:clodsire", "pokemon:skeledirge", "pokemon:glimmora"}
    assert not next(o for o in objectives if o.id == "pokemon:skeledirge").markers
    grouped = group_markers(objectives)
    assert len(grouped) == 5
    assert {m.objective_id for m in grouped[paldea_locations().require("South Province Area One").point]} == {
        "pokemon:pawmot~2", "pokemon:clodsire"}


def test_item_source_filter_and_exact_pickup():
    # Fixture only: real SV item data follows in 4D.
    records = [
        {"id": "sample_shop", "name": "Sample shop item", "Game": ["Scarlet", "Violet"],
         "sources": [{"method":"shop", "map_locations":["cascarrafa"], "location":"Cascarrafa"}]},
        {"id": "sample_pickup", "name": "Sample field TM", "Game": ["Violet"],
         "sources": [{"method":"fixed_pickup", "map_locations":["asado_desert"], "map_position":[0.25,0.5]}]},
        {"id": "legacy", "name": "Galar item", "Game":"Sword and Shield", "sources":[]},
    ]
    catalog = ObjectiveCatalog("Violet", item_rows=records)
    state = {"planned_pokemon_ids":["glimmora"], "item_objectives":[
        {"id":"sample_shop", "manual_quantity_required":2, "quantity_obtained":1},
        {"id":"sample_pickup", "quantity_required":1, "quantity_obtained":0},
        {"id":"legacy", "quantity_required":1, "quantity_obtained":0}]}
    objectives = catalog.pending(state)
    items = filter_objectives(objectives, "items")
    assert len(items) == 3 and not items[-1].markers
    assert items[0].markers[0].point == paldea_locations().require("cascarrafa").point
    assert items[1].markers[0].point == MapPoint(0.25, 0.5)
    assert items[1].markers[0].precision == "exact"
    assert len(filter_objectives(objectives, "pokemon")) == 1
    assert len(filter_objectives(objectives, "highlighted", frozenset({"item:sample_shop"}))) == 1
    state["item_objectives"][0]["quantity_obtained"] = 2
    assert not any(o.id == "item:sample_shop" for o in catalog.pending(state))


def test_preview_group_click_filters_and_unmapped(monkeypatch):
    ft = pytest.importorskip("flet")
    from ui.components.paldea_map import PaldeaMap
    async def exercise():
        monkeypatch.setattr(ft.InteractiveViewer, "_invoke_method", AsyncMock())
        page = Mock()
        # Keep the clustering/unmapped test independent of the evolving encounter catalog.
        rows = [{"id":id_, "pokemon":name, "acquire_as":species, "Game":["Violet"],
                 "primary_acquisition":{"map_locations":[location],"location":label,"method":"wild_encounter"}}
                for id_,name,species,location,label in (
                    ("pawmot","Pawmot","Pawmi","south_province_area_one","South Province Area One"),
                    ("clodsire","Clodsire","Paldean Wooper","south_province_area_one","South Province Area One"),
                    ("pachirisu_sv","Pachirisu","Pachirisu","south_province","South Province"),
                    ("gholdengo","Gholdengo","Gimmighoul","paldea_watchtowers","Paldea Watchtowers"))]
        catalog = ObjectiveCatalog("Violet",pokemon_rows=rows)
        view = PaldeaMap(page, catalog=catalog, previews=tuple(
            catalog.preview(id_) for id_ in ("pawmot", "clodsire", "pachirisu_sv", "gholdengo")))
        await view._size_changed(SimpleNamespace(width=600, height=600))
        assert len(view.groups) == 2 and len(view.previews) == 4
        assert view.unmapped_button.visible
        assert view.missing[0].title == "Gholdengo"
        point = paldea_locations().require("South Province Area One").point
        await view._reset(None)
        assert view.markers[point].content.controls[-1].content.value == "+1"
        await view.markers[point].on_click(None)
        assert view.selected_ids == {"preview:pawmot", "preview:clodsire"}
        page.show_dialog.assert_not_called()
        dialog = view.detail_layer.controls[1].content
        assert dialog.content.controls[1].controls[0].controls[-1].url.endswith("/pawmi/locations.shtml") or dialog.content.controls[1].controls[0].controls[-1].url.endswith("/pawmo/locations.shtml")
        view.zoom_slider.value = 2
        await view._slider_zoom(SimpleNamespace(control=view.zoom_slider))
        assert len(view.visible_marker_controls) == 4  # Shared anchor, two individual sprites, Pachirisu.
        individual = view.markers[point]
        assert len(individual.content.controls) == 1
        await individual.on_click(None)
        assert view.selected_ids == {"preview:pawmot"}
        view.zoom_slider.value = 1.5
        await view._slider_zoom(SimpleNamespace(control=view.zoom_slider))
        assert view.zoom_factor == 1.5
        assert view.markers[point].content.controls[-1].content.value == "+1"
        view.zoom_slider.value = 2.25
        await view._slider_zoom(SimpleNamespace(control=view.zoom_slider))
        assert len(view.visible_marker_controls) == 4
        # Native zoom callbacks remain active on the expanded map.
        large = PaldeaMap(page, previews=tuple(view.previews.values()), expanded=True)
        await large._size_changed(SimpleNamespace(width=600,height=600))
        await large.viewer.on_interaction_start(None)
        await large.viewer.on_interaction_update(SimpleNamespace(scale=2.1))
        assert len(large.visible_marker_controls) == 4
        await large.viewer.on_interaction_start(None)
        await large.viewer.on_interaction_update(SimpleNamespace(scale=0.6))
        assert large.markers[point].content.controls[-1].content.value == "+1"
        # Re-select the group before testing the highlighted filter.
        await view._reset(None)
        await view.markers[point].on_click(None)
        view.marker_filter.value = "items"
        await view._filter(SimpleNamespace(control=view.marker_filter))
        assert not view.markers
        view.marker_filter.value = "highlighted"
        await view._filter(SimpleNamespace(control=view.marker_filter))
        assert len(view.groups) == 1 and len(view.groups[point]) == 2
        # Temporary previews are now fixture-only; the generic UI is retired.
        view.previews.clear()
        view.filter_id = "all"
        view._refresh()
        assert not view.previews and not view.markers and view.filter_id == "all"
    asyncio.run(exercise())
