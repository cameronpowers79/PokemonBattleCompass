"""Base-SV item catalog coverage, acquisition gating, previews and save isolation."""
import asyncio
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from engine.data_loader import load_json
from engine.game_support import matches_game
from engine.gen9_acquisition import validate_traversal
from engine.paldea_locations import paldea_locations
from engine.paldea_objectives import ObjectiveCatalog, filter_objectives
from engine.paldea_readiness import Progress, assess
from ui.storage.journey_storage import create_journey
from ui.viewmodels.app_state import AppState


class MemoryStorage:
    def __init__(self):
        self.data = {}
    async def get(self, key):
        return self.data.get(key)
    async def set(self, key, value):
        self.data[key] = value
        return True
    async def remove(self, key):
        self.data.pop(key, None)
        return True
    async def contains(self, key):
        return key in self.data


class PaldeaItemTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_json("journey_items")
        cls.sv = [row for row in cls.rows if any(matches_game(row, g) for g in ("Scarlet", "Violet"))]
        cls.violet = ObjectiveCatalog("Violet")
        cls.scarlet = ObjectiveCatalog("Scarlet")

    def test_galar_preserved_and_ids_unique_per_game(self):
        old = [r for r in self.rows if any(matches_game(r,g) for g in ("Sword","Shield"))]
        self.assertEqual(len(old), 331)
        self.assertEqual(hashlib.sha256(json.dumps(old,ensure_ascii=False,sort_keys=True).encode()).hexdigest(),
                         "e6bef1655410b3bff64718e9d4ef9a39cb0221a6e3c17a7e56ee31e6f5be8a85")
        for game in ("Sword","Shield","Scarlet","Violet"):
            ids = [r["id"] for r in self.rows if matches_game(r,game)]
            self.assertEqual(len(ids),len(set(ids)))

    def test_catalog_and_learnsets(self):
        self.assertEqual(len(self.sv),364)
        tms = {r["name"].split(" ",1)[0]:r["name"].split(" ",1)[1] for r in self.sv if r["category"]=="tm"}
        self.assertEqual(set(tms),{f"TM{i:03}" for i in range(1,172)})
        self.assertTrue(set(load_json("item_validation_sv")) <= {r["name"] for r in self.sv})
        for species in load_json("learnsets_sv")["pokemon"].values():
            for move, entries in species["moves"].items():
                for entry in entries:
                    if entry["method"]=="tm" and entry.get("availability")=="base_game":
                        self.assertEqual(tms[entry["item"]],move)

    def test_sources_have_valid_map_refs_and_requirements(self):
        registry = paldea_locations()
        for row in self.sv:
            self.assertTrue(row["sources"])
            for s in row["sources"]:
                with self.subTest(item=row["name"], source=s["id"]):
                    validate_traversal(s)
                    self.assertIn(s["required_gym_badges"],range(9))
                    self.assertTrue(s["source_url"].startswith("https://"))
                    for location in s["map_locations"]:
                        self.assertIsNotNone(registry.marker(location))
                    self.assertNotIn("map_position",s)
        missing = {i for i in self.violet.items if not self.violet.preview_item(i).markers}
        self.assertEqual(missing,{"tm067_fire_punch","tm068_thunder_punch","tm069_ice_punch"})

    def test_shops_rewards_and_traversal(self):
        markers = self.violet.preview_item("fire_stone").markers
        shops = [m for m in markers if m.method=="shop"]
        self.assertEqual({m.location_id for m in shops},{"mesagoza","cascarrafa","levincia"})
        for m in shops:
            self.assertEqual(assess(m, Progress(gym_badges=2)).access,"unavailable")
            self.assertEqual(assess(m, Progress(gym_badges=3)).access,"available")
        dice = self.violet.preview_item("loaded_dice").markers
        self.assertEqual({m.location_id for m in dice},{"levincia","east_province_area_one"})
        pounce = self.violet.preview_item("tm021_pounce").markers[0]
        self.assertEqual(assess(pounce,Progress(gym_badges=3)).access,"unavailable")
        self.assertEqual(assess(pounce,Progress(frozenset({"cortondo"}),1)).access,"available")
        flame = next(m for m in self.violet.preview_item("tm038_flame_charge").markers if m.method=="star_reward")
        self.assertEqual(assess(flame,Progress()).access,"unavailable")
        self.assertNotEqual(assess(flame,Progress(frozenset({"schedar"}))).access,"unavailable")
        dragon = next(m for m in self.violet.preview_item("tm100_dragon_dance").markers if m.location_id=="inlet_grotto")
        self.assertEqual(assess(dragon,Progress()).access,"unavailable")
        self.assertEqual(assess(dragon,Progress(frozenset({"lurking_steel"}))).access,"available")
        earth = self.violet.preview_item("tm133_earth_power").markers[0]
        self.assertEqual(earth.location_id,"asado_desert")
        # Playtest edits are authoritative. Do not require the original unverified
        # value; assert that the actual source requirements are passed through.
        source = next(s for s in self.violet.items["tm133_earth_power"]["sources"]
                      if "asado_desert" in s.get("map_locations", []))
        self.assertEqual(earth.requirements.traversal_verified, source.get("traversal_verified") is True)
        self.assertEqual(earth.requirements.traversal, tuple(source.get("required_traversal", ())))
        if earth.requirements.traversal_verified and "climb" in earth.requirements.traversal:
            self.assertEqual(assess(earth, Progress()).access, "unavailable")
            self.assertEqual(assess(earth, Progress(frozenset({"false_dragon"}))).access, "available")

    def test_versions_and_pending_items(self):
        self.assertIsNone(self.violet.preview_item("auspicious_armor"))
        self.assertIsNone(self.scarlet.preview_item("malicious_armor"))
        self.assertIn("Sinistea",self.violet.preview_item("malicious_armor").markers[0].detail)
        state={"item_objectives":[{"id":"loaded_dice","manual_quantity_required":1,"quantity_obtained":0},
                                  {"id":"fire_stone","manual_quantity_required":2,"quantity_obtained":2}]}
        pending=self.violet.pending(state)
        self.assertEqual([o.id for o in pending],["item:loaded_dice"])
        self.assertEqual(filter_objectives(pending,"pokemon"),())
        self.assertIn("recipe",self.violet.preview_item("tm067_fire_punch").missing[0])
        for item in ("lucky_egg","tm171_tera_blast"):
            objective=self.violet.preview_item(item)
            self.assertFalse(objective.missing)
            self.assertEqual(len(objective.markers),1)
            marker=objective.markers[0]
            self.assertEqual(marker.location_id,"cabo_poco")
            self.assertEqual(marker.method,"badge_milestone_reward")
            self.assertEqual(assess(marker,Progress(gym_badges=4)).access,"unavailable")
            self.assertEqual(assess(marker,Progress(gym_badges=5)).access,"available")

    def test_item_marker_and_story_overlap(self):
        import flet as ft
        from ui.components.paldea_map import PaldeaMap
        async def run():
            page=Mock(width=1100,height=900)
            item=self.violet.preview_item("tm021_pounce")
            view=PaldeaMap(page,catalog=self.violet,previews=(item,),progress=Progress())
            with patch.object(ft.InteractiveViewer,"_invoke_method",new_callable=AsyncMock):
                await view._size_changed(SimpleNamespace(width=600,height=600))
                self.assertNotIn("item:tm021_pounce",{o.key for o in view.material_dropdown.options})
                control=view.markers[item.markers[0].point]
                spot=view.story_hotspots["cortondo"]
                self.assertTrue(control.left >= spot.left+spot.width or control.left+control.width <= spot.left)
                await control.on_click(None)
                dialog=view.detail_layer.controls[1].content
                self.assertEqual(dialog.content.controls[0].value,"Map objectives")
                self.assertIn("Location reference",[getattr(c,"content",None) for c in dialog.content.controls[1].controls[0].controls])
        asyncio.run(run())

    def test_item_sprite_catalog_and_resolution(self):
        from engine.generation_references import move_references
        from ui.components.paldea_map import _marker_asset, marker_layer
        import flet as ft
        types={m["Move"]:m["Type"].lower() for m in move_references("Violet")}
        for row in self.sv:
            self.assertTrue(row["marker_asset"].startswith("raw/pokesprite/items/"))
            if row["category"]=="tm":
                self.assertEqual(row["marker_asset"],f"raw/pokesprite/items/tm/{types[row['name'].split(' ',1)[1]]}.png")
        for id_,expected in [
                ("lucky_egg","hold-item/lucky-egg.png"),
                ("loaded_dice","hold-item/loaded-dice.png"),
                ("fire_stone","evo-item/fire-stone.png"),
                ("aguav_berry","berry/aguav.png"),
                ("draco_plate","plate/draco.png"),
                ("malicious_armor","evo-item/malicious-armor.png"),
                ("tm171_tera_blast","tm/normal.png")]:
            m=self.violet.preview_item(id_).markers[0]
            path=f"raw/pokesprite/items/{expected}"
            with patch("ui.components.paldea_map.asset_exists",side_effect=lambda p: p.as_posix().endswith(path)):
                self.assertEqual(_marker_asset(m),path)
                visual=marker_layer(m.point,(m,),False,Mock(),600).content.controls[0].content
                self.assertIsInstance(visual,ft.Image)
                self.assertEqual(visual.src,path)
        m=self.violet.preview_item("tm171_tera_blast").markers[0]
        with patch("ui.components.paldea_map.asset_exists",return_value=False), patch("ui.components.paldea_map.get_item_sprite_src",return_value=None):
            visual=marker_layer(m.point,(m,),False,Mock(),600).content.controls[0].content
            self.assertIsInstance(visual,ft.Icon)
            self.assertEqual(visual.icon,ft.Icons.ALBUM)

    def test_badge_milestone_group_and_live_popup(self):
        import flet as ft
        from ui.components.paldea_map import PaldeaMap
        async def run():
            page=Mock(width=1100,height=900)
            previews=tuple(self.violet.preview_item(i) for i in ("tm171_tera_blast","lucky_egg"))
            view=PaldeaMap(page,catalog=self.violet,previews=previews,progress=Progress(gym_badges=4))
            with patch.object(ft.InteractiveViewer,"_invoke_method",new_callable=AsyncMock), patch("ui.components.paldea_map.asset_exists",return_value=True):
                await view._size_changed(SimpleNamespace(width=600,height=600))
                point=previews[0].markers[0].point
                self.assertEqual(len(view.groups),1)
                self.assertEqual(len(view.visible_marker_controls),1)
                control=view.markers[point]
                self.assertTrue(any(getattr(c.content,"value",None)=="+1" for c in control.content.controls))
                await control.on_click(None)
                dialog=view.detail_layer.controls[1].content
                texts=[getattr(c,"value","") for row in dialog.content.controls[1].controls for c in row.controls]
                self.assertEqual(sum("Current Badges: 4" in t for t in texts),2)
                self.assertEqual(sum("not a pickup location" in t for t in texts),2)
                view.update_progress(Progress(gym_badges=5))
                await view._slider_zoom(SimpleNamespace(control=SimpleNamespace(value=3)))
                # Split cluster has its central anchor dot plus two independent markers.
                controls=[c for c in view.visible_marker_controls if c.on_click]
                self.assertEqual(len(controls),2)
                self.assertEqual({c.content.controls[0].content.src for c in controls},
                                 {p.markers[0].asset for p in previews})
                await controls[0].on_click(None)
                dialog=view.detail_layer.controls[1].content
                texts=[getattr(c,"value","") for c in dialog.content.controls[1].controls[0].controls]
                self.assertTrue(any("Current Badges: 5" in t for t in texts))
                await view._reset(None)
                self.assertEqual(len(view.visible_marker_controls),1)
        asyncio.run(run())

    def test_manual_save_does_not_seed_catalog_or_mix_games(self):
        async def run():
            for game,starter,valid,invalid in (
                ("Violet","Sprigatito","loaded_dice","auspicious_armor"),
                ("Scarlet","Fuecoco","auspicious_armor","malicious_armor"),
                ("Sword","Grookey","leftovers","loaded_dice")):
                state=AppState(storage=MemoryStorage())
                state.journey=create_journey(game=game,starter=starter,team=[{"Pokemon":starter}])
                with self.assertRaises(ValueError):
                    await state.add_manual_item_objective(item_id=invalid)
                self.assertTrue(await state.add_manual_item_objective(item_id=valid))
                records=state.my_journey_data["item_objectives"]
                if game!="Sword":
                    self.assertEqual([r["id"] for r in records],[valid])
                    self.assertEqual(records[0]["manual_quantity_required"],1)
                else:
                    self.assertTrue({r["id"] for r in records} <= {r["id"] for r in self.rows if matches_game(r,game)})
        asyncio.run(run())
