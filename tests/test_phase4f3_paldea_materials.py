"""Family material search, version-aware habitat selection and map integration."""
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft

from engine.data_loader import load_json
from engine.paldea_locations import paldea_locations
from engine.paldea_materials import MaterialLocator
from engine.paldea_objectives import ObjectiveCatalog, filter_objectives
from engine.paldea_readiness import Progress, assess
from ui.components.paldea_map import PaldeaMap


class MaterialDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.violet = ObjectiveCatalog("Violet")
        cls.scarlet = ObjectiveCatalog("Scarlet")
        cls.finder = MaterialLocator(cls.violet)

    def test_aliases_and_branching_families(self):
        for names in (("Skiddo", "Gogoat"), ("Gible", "Gabite", "Garchomp"),
                      ("Eevee", "Sylveon", "Glaceon", "Umbreon"),
                      ("Happiny", "Chansey", "Blissey"), ("Wooper", "Paldean Wooper", "Clodsire"),
                      ("Ralts", "Kirlia", "Gallade", "Gardevoir"),
                      ("Tauros", "Tauros (Paldea Aqua)"), ("Applin", "Flapple", "Appletun"),
                      ("Pichu", "Pikachu", "Raichu"), ("Flabébé", "Flabebe", "Florges")):
            with self.subTest(names=names):
                first = self.finder.locate(names[0])
                self.assertTrue(first.markers)
                for alias in names[1:]:
                    self.assertEqual(first, self.finder.locate(alias))
        self.assertEqual(self.finder.locate("Gogoat").id, "material:skiddo")
        self.assertTrue(all(m.target == "Skiddo" for m in self.finder.locate("Gogoat").markers))
        self.assertTrue(all(m.target == "Chansey" for m in self.finder.locate("Happiny").markers))

    def test_game_and_non_material_families(self):
        scarlet = MaterialLocator(self.scarlet)
        self.assertIsNone(scarlet.locate("Bagon"))
        self.assertIsNone(self.finder.locate("Tyranitar"))
        self.assertIsNotNone(scarlet.locate("Tyranitar"))
        self.assertIsNotNone(self.finder.locate("Salamence"))
        for name in ("Fuecoco", "Meowscarada", "QuaquaVAL", "Iron Hands",
                     "Miraidon", "Chien-Pao", "Caterpie", "TM065 Air Slash"):
            self.assertIsNone(self.finder.locate(name), name)
        self.assertIsNone(scarlet.locate("Great Tusk"))
        self.assertIsNone(scarlet.locate("Koraidon"))

    def test_all_available_families_have_valid_mapped_sources(self):
        registry = paldea_locations()
        for catalog in (self.scarlet, self.violet):
            finder = MaterialLocator(catalog)
            self.assertEqual(len(finder.families), 174)
            self.assertEqual(len(finder.options), len(dict(finder.options)))
            for root in finder.roots.values():
                with self.subTest(game=catalog.game, root=root):
                    obj = finder.locate(root, Progress(party_levels=(10,)))
                    self.assertTrue(1 <= len(obj.markers) <= 2)
                    self.assertEqual(len({m.location_id for m in obj.markers}), len(obj.markers))
                    for m in obj.markers:
                        self.assertEqual(m.kind, "material")
                        self.assertTrue(m.preview)
                        self.assertEqual(m.objective_id, obj.id)
                        self.assertIsNotNone(registry.require(m.location_id).point)
                        self.assertTrue(m.locations_url.startswith("https://www.serebii.net/pokedex-sv/"))

    def test_known_ordinary_spawns_and_special_cases(self):
        search = self.finder.locate("Gogoat", Progress(party_levels=(7,)))
        self.assertTrue(all(m.method == "wild_encounter" for m in search.markers))
        self.assertIn("south_province_area_two", {m.location_id for m in search.markers})
        # Known Ditto/coin exceptions are explained rather than promising a drop.
        self.assertIn("transformed Ditto", self.finder.locate("Ditto").markers[0].detail)
        self.assertIn("roaming Gimmighoul", self.finder.locate("Gholdengo").markers[0].detail)
        worm = self.finder.locate("Orthworm")
        self.assertTrue(all(assess(m, Progress()).access == "unavailable" for m in worm.markers))

    def test_supplement_cannot_bypass_verified_traversal(self):
        source = {"method": "wild_encounter", "location": "South Province (Area One)",
                  "map_locations": ["south_province_area_one"], "traversal_verified": True,
                  "required_traversal": ["climb"],
                  "encounters": [{"location": "South Province (Area One)", "level_min": 3, "level_max": 8}]}
        row = {"id":"sample","pokemon":"Gogoat","acquire_as":"Skiddo",
               "Game":["Violet"],"types":{"Skiddo":[],"Gogoat":[]},
               "evolution_steps":[{"from":"Skiddo","to":"Gogoat"}],
               "primary_acquisition":source}
        catalog = ObjectiveCatalog("Violet", pokemon_rows=[row], item_rows=[])
        habitat = {"sample":{"source":"https://rotomlabs.net/dex/scarlet-violet/skiddo",
                             "sources":[{**source, "traversal_verified":False, "required_traversal":[]},
                                        {"method":"wild_encounter","location":"South Province (Area Two)",
                                         "map_locations":["south_province_area_two"], "traversal_verified":True,
                                         "required_traversal":["dash"], "encounters":[{"location":"South Province (Area Two)",
                                         "level_min":7,"level_max":11}]}]}}
        before = deepcopy(catalog.pokemon)
        finder = MaterialLocator(catalog, habitats=habitat)
        markers = finder.locate("Gogoat").markers
        first = next(m for m in markers if m.location_id == "south_province_area_one")
        self.assertTrue(first.requirements.traversal_verified)
        self.assertEqual(first.requirements.traversal, ("climb",))
        self.assertEqual(assess(first, Progress()).access, "unavailable")
        self.assertEqual(assess(first, Progress(frozenset({"false_dragon"}))).access, "available")
        self.assertEqual(catalog.pokemon, before)
        second = next(m for m in markers if m.location_id == "south_province_area_two")
        self.assertTrue(second.requirements.traversal_verified)
        self.assertEqual(second.requirements.traversal, ("dash",))
        self.assertEqual(assess(second, Progress()).access, "unavailable")
        self.assertEqual(assess(second, Progress(frozenset({"stony_cliff"}))).access,"available")

    def test_area_one_risk_without_encounter_levels(self):
        item = self.violet.preview_item("tm065_air_slash")
        marker = next(m for m in item.markers if m.location_id == "south_province_area_one")
        self.assertEqual(paldea_locations().require("south_province_area_one").level_range, (3,8))
        for level, risk in ((2,"high"),(7,"caution"),(8,"low")):
            result = assess(marker, Progress(party_levels=(level,)))
            self.assertEqual(result.risk,risk)
            self.assertIn("3–8",result.risk_note)

    def test_habitat_schema(self):
        data = load_json("paldea_material_habitats")
        self.assertEqual(data["schema_version"],1)
        ids = set(self.violet.pokemon) | set(self.scarlet.pokemon)
        for id_, habitat in data["habitats"].items():
            self.assertIn(id_, ids)
            self.assertTrue(habitat["source"].startswith("https://"))
            for source in habitat["sources"]:
                self.assertEqual(source["method"],"wild_encounter")
                self.assertEqual(len(source["map_locations"]),1)
                self.assertIsNotNone(paldea_locations().require(source["map_locations"][0]).point)
                for encounter in source["encounters"]:
                    self.assertTrue(1<=encounter["level_min"]<=encounter["level_max"]<=100)


class MaterialMapTests(unittest.IsolatedAsyncioTestCase):
    async def test_temporary_search_filters_clear_and_details(self):
        catalog = ObjectiveCatalog("Violet")
        state = {"planned_pokemon_ids":["garchomp"],"item_objectives":[]}
        original = deepcopy(state)
        pending = catalog.pending(state)
        select = Mock()
        page = Mock(width=1100,height=900)
        view = PaldeaMap(page,catalog=catalog,objectives=pending,
                         current_objective_ids=frozenset({pending[0].id}),
                         progress=Progress(party_levels=(7,)),on_objective_selected=select)
        await view._size_changed(SimpleNamespace(width=600,height=600))
        view._set_zoom_factor(4)
        view.filter_id = view.marker_filter.value = "current"
        view._refresh()
        with patch.object(ft.InteractiveViewer, "_invoke_method", new_callable=AsyncMock) as invoke:
            view.material_dropdown.value = "gogoat"
            await view._select_material(SimpleNamespace(control=view.material_dropdown))
            self.assertFalse(hasattr(view,"preview_dropdown"))
            self.assertEqual(view.material_dropdown.label,"Material Locator")
            self.assertEqual(view.filter_id,"materials")
            self.assertEqual(view.zoom_factor,4)
            self.assertEqual(view.objectives,pending)
            self.assertEqual(state,original)
            self.assertTrue(all(m.kind=="material" for group in view.groups.values() for m in group))
            self.assertIn("Skiddo family materials",view.material_status.value)
            self.assertFalse(view.material_clear.disabled)
            self.assertEqual(filter_objectives((*pending,view.material_objective),"current",
                                               current_ids=frozenset({pending[0].id})),pending)
            for point, control in view.markers.items():
                # A material at the League must remain clickable beside its
                # printed story hotspot, just like an item marker.
                for spot in view.story_hotspots.values():
                    self.assertTrue(control.left >= spot.left+spot.width or control.left+control.width <= spot.left
                                    or control.top >= spot.top+spot.height or control.top+control.height <= spot.top)
            await view._marker_click_handler(next(iter(view.groups)))(None)
            card = view.detail_layer.controls[1].content
            self.assertEqual(card.content.controls[0].value,"Map objectives")
            self.assertTrue(any("Skiddo family materials" in getattr(t,"value","")
                                for row in card.content.controls[1].controls for t in row.controls))
            select.assert_not_called()
            await view._close_map_details(None)
            await view._clear_material(None)
            self.assertEqual(view.filter_id,"current")
            self.assertEqual(view.zoom_factor,4)
            self.assertIsNone(view.material_objective)
            self.assertTrue(view.material_clear.disabled)
            self.assertEqual({m.objective_id for group in view.groups.values() for m in group},{pending[0].id})
            invoke.assert_not_awaited()

    async def test_expanded_inherits_locator_and_keeps_independent_camera(self):
        view = PaldeaMap(Mock(width=1100,height=900),catalog=ObjectiveCatalog("Violet"),
                         progress=Progress(party_levels=(7,)))
        view.side=600
        view.material_dropdown.value="gabite"
        await view._select_material(SimpleNamespace(control=view.material_dropdown))
        view._set_zoom_factor(3)
        with patch.object(ft.InteractiveViewer,"_invoke_method",new_callable=AsyncMock):
            await view._expand(None)
            large=view._expanded_map
            self.assertEqual(large.material_objective,view.material_objective)
            self.assertEqual(large.material_dropdown.value,"gabite")
            self.assertEqual(large.filter_id,"materials")
            self.assertEqual(view.zoom_factor,3)
            self.assertEqual(large.zoom_factor,1)
            large.material_dropdown.value="skiddo"
            await large._select_material(SimpleNamespace(control=large.material_dropdown))
            self.assertEqual(large.material_objective.id,"material:skiddo")
            self.assertEqual(view.material_objective.id,"material:gible")
            view.update_progress(Progress(party_levels=(40,)))
            self.assertEqual(large.progress.party_levels,(40,))
            await large._clear_material(None)
            self.assertIsNone(large.material_objective)
            self.assertIsNotNone(view.material_objective)

    async def test_mounted_search_patches_scene_without_camera_or_frozen_controls(self):
        import asyncio
        import msgpack
        from flet.controls.base_control import BaseControl
        from flet.controls.context import _context_page
        from flet.messaging.connection import Connection
        from flet.messaging.protocol import ClientAction,configure_encode_object_for_msgpack
        from flet.messaging.session import Session
        from flet.pubsub.pubsub_hub import PubSubHub

        class Capture(Connection):
            def __init__(self):
                super().__init__()
                self.messages=[]
            def send_message(self,message):
                self.messages.append(message)
                msgpack.packb([message.action,message.body],default=configure_encode_object_for_msgpack(BaseControl))

        connection=Capture()
        connection.pubsubhub=PubSubHub()
        connection.loop=asyncio.get_running_loop()
        session=Session(connection)
        page=session.page
        token=_context_page.set(page)
        try:
            view=PaldeaMap(page,catalog=ObjectiveCatalog("Violet"),progress=Progress(party_levels=(7,)))
            view.side=600
            view._refresh()
            page.controls.append(view.panel())
            msgpack.packb(session.get_page_patch(),default=configure_encode_object_for_msgpack(BaseControl))
            viewer_id=view.viewer._i
            with patch.object(ft.InteractiveViewer,"_invoke_method",new_callable=AsyncMock) as invoke:
                for query in ("skiddo","gogoat","gabite"):
                    connection.messages.clear()
                    view.material_dropdown.value=query
                    await view._select_material(SimpleNamespace(control=view.material_dropdown))
                    self.assertEqual(view.viewer._i,viewer_id)
                    self.assertIs(view.viewer.page,page)
                    self.assertFalse(any(hasattr(c,"_frozen") for c in view.visible_marker_controls))
                    patches=[m.body.id for m in connection.messages if m.action==ClientAction.PATCH_CONTROL]
                    self.assertNotIn(viewer_id,patches)
                    self.assertNotIn(view.viewport._i,patches)
                    await view._clear_material(None)
                invoke.assert_not_awaited()
        finally:
            _context_page.reset(token)


if __name__ == "__main__":
    unittest.main()
