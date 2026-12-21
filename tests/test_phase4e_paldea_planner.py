"""Paldea planner integration without native Flet rendering."""
import unittest
import flet as ft
from unittest.mock import AsyncMock, Mock, patch

from engine.coverage_planning import planned_coverage
from engine.paldea_planning import owned_objectives
from ui.views.paldea_planner_view import PaldeaJourneyView
from ui.views.my_journey_view import MyJourneyView
from ui.views.gen9_team_view import Gen9TeamView
from ui.viewmodels.app_state import AppState
from ui.storage.journey_storage import create_journey
from tests.test_phase4d_paldea_items import MemoryStorage


class PlannerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.state = AppState(storage=MemoryStorage())
        self.state.journey = create_journey(game="Violet", starter="Fuecoco", team=[])
        self.page = Mock()
        self.view = PaldeaJourneyView(self.page, app_state=self.state)

    async def select(self, ids):
        self.assertTrue(await self.state.save_planned_pokemon_ids(ids))
        self.view.refresh_from_app_state()

    async def test_page_and_reuse_map(self):
        await self.select(["ceruledge", "garchomp"])
        root = self.view.build()
        self.assertEqual(len(root.controls), 6)
        self.assertIn("Current Objectives", root.controls[1].controls[0].content.controls[0].controls[1].value)
        old_map = self.view.map_view
        await self.select(["ceruledge", "garchomp", "dratini_sv"])
        self.assertIs(self.view.map_view, old_map)
        self.assertIn("pokemon:dratini_sv", {o.id for o in old_map.objectives})
        self.assertEqual(self.view._pokemon_more_locations_control(self.view.pokemon[0]).url,
                         "https://www.serebii.net/pokedex-sv/charcadet/locations.shtml")

    async def test_objective_second_click_scrolls_and_pulses_without_camera_change(self):
        await self.select(["garchomp"])
        self.view.build()
        m = self.view.map_view
        m.side = 500
        m.zoom_factor = 2.5
        m.marker_filter.value = m.filter_id = "pokemon"
        m._focus = AsyncMock()
        self.view.on_scroll_to = AsyncMock()
        self.view._select_objective_for_map("pokemon:garchomp")
        self.view.on_scroll_to.assert_not_called()
        self.page.run_task.assert_called_with(self.view._pulse_selected_markers)
        self.view._select_objective_for_map("pokemon:garchomp")
        self.page.run_task.assert_called_with(self.view._focus_selected_map_objective)
        scales = []
        original = m.set_marker_pulse
        def capture(objective_id, scale=1.0):
            original(objective_id, scale)
            scales.append(scale)
            if objective_id:
                self.assertTrue(any(c.scale == scale for c in m.visible_marker_controls))
        with patch.object(m, "set_marker_pulse", side_effect=capture), patch(
                "ui.views.paldea_planner_view.asyncio.sleep", new_callable=AsyncMock):
            await self.view._focus_selected_map_objective()
        # The actual mounted target must register as a scroll key, not a ValueKey.
        self.assertIsInstance(self.view.map_card.key, ft.ScrollKey)
        self.assertIs(self.view._root.controls[2].controls[1], self.view.map_card)
        self.view.on_scroll_to.assert_awaited_once_with(
            scroll_key=self.view.map_card.key.value, duration=420,
            curve=ft.AnimationCurve.EASE_OUT_CUBIC)
        m._focus.assert_not_awaited()
        self.assertEqual(m.zoom_factor, 2.5)
        self.assertEqual((m.filter_id, m.marker_filter.value), ("pokemon", "pokemon"))
        self.assertIn(1.58, scales)
        self.assertEqual(scales[-1], 1.0)

    async def test_filtered_objective_does_not_override_filter(self):
        await self.select(["garchomp"])
        self.view.build()
        m = self.view.map_view
        m.marker_filter.value = m.filter_id = "items"
        m.zoom_factor = 3.0
        self.view.on_scroll_to = AsyncMock()
        self.view._select_objective_for_map("pokemon:garchomp")
        with patch("ui.views.paldea_planner_view.asyncio.sleep", new_callable=AsyncMock):
            await self.view._focus_selected_map_objective()
        self.view.on_scroll_to.assert_awaited_once()
        self.assertEqual((m.filter_id, m.marker_filter.value, m.zoom_factor), ("items", "items", 3.0))
        self.assertFalse(m.has_visible_objective("pokemon:garchomp"))
        self.assertIsNone(m.pulse_objective_id)

    async def test_grouped_and_split_markers_pulse_only_selected_objective(self):
        await self.select(["garchomp", "garchomp~2"])
        self.view.build()
        m = self.view.map_view
        m.side = 500
        selected = "pokemon:garchomp~2"
        self.view._select_objective_for_map(selected)
        for zoom in (1.0, 5.0):
            m.zoom_factor = zoom
            m.set_marker_pulse(None)
            keys_before = {c.key.value for c in m.visible_marker_controls if isinstance(c.key, ft.ValueKey)}
            m.set_marker_pulse(selected, 1.58)
            pulsing = [control for control in m.visible_marker_controls if control.scale == 1.58]
            self.assertTrue(pulsing)
            self.assertTrue(all(c.key.value in keys_before and c.animate_scale.duration == 300
                                and c.animate_scale.curve == ft.AnimationCurve.EASE_OUT_BACK for c in pulsing))
            self.assertEqual(len(pulsing), len({marker.point for obj in m.objectives if obj.id == selected for marker in obj.markers}))
            if zoom == 5.0:
                self.assertTrue(any(control.scale == 1.0 for control in m.visible_marker_controls))
        m.set_marker_pulse(None)
        self.assertFalse(any(control.scale == 1.58 for control in m.visible_marker_controls))

    async def test_tm_quantity_and_completion(self):
        await self.select(["garchomp", "dratini_sv"])
        self.view.build()
        item = "tm078_dragon_claw"
        for pid in ("garchomp", "dratini_sv"):
            self.assertTrue(self.view._legal_option(pid, {"move_name":"Dragon Claw","source_item_id":item}))
            await self.view._save_move_plan_slot(pid, 0, {"move_name":"Dragon Claw","source_item_id":item})
        self.assertEqual(self.view._required_item_quantity(item), 2)
        self.assertTrue(await self.state.add_manual_item_objective(item_id=item, quantity=1))
        self.view.refresh_from_app_state()
        self.assertEqual(self.view._required_item_quantity(item), 3)
        await self.view._set_item_quantity(item, 2)
        self.assertIn("item:"+item, {o.id for o in self.view._pending_objectives()})
        await self.view._set_item_quantity(item, 3)
        self.assertNotIn("item:"+item, {o.id for o in self.view._pending_objectives()})
        await self.view._set_item_quantity(item, 1)
        self.assertIn("item:"+item, {o.id for o in self.view._pending_objectives()})
        await self.select(["garchomp"])
        self.assertEqual(self.view._required_item_quantity(item), 2)

    async def test_ownership_and_evolution_items(self):
        await self.select(["ceruledge", "garchomp", "garchomp~2", "gholdengo"])
        self.assertEqual(self.view.derived_item_requirements["malicious_armor"], 1)
        self.assertEqual(self.view.derived_item_requirements["gimmighoul_coin"], 999)
        self.assertTrue(await self.state.save_gen9_tracker([{"Pokemon":"Gabite"}], [{"Pokemon":"Charcadet"}]))
        self.view.refresh_from_app_state()
        self.assertTrue(self.view.pokemon_obtained["ceruledge"])
        self.assertEqual(sum(self.view.pokemon_obtained[p] for p in ("garchomp","garchomp~2")), 1)
        self.assertNotIn("pokemon:ceruledge", {o.id for o in self.view._pending_objectives()})
        self.assertEqual(len(self.state.my_journey_data["pokemon_objectives"]), 2)

    async def test_version_and_gate(self):
        await self.select(["ceruledge"])
        self.assertNotIn("auspicious_armor", {r["id"] for r in self.view.items})
        for item in ("tm133_earth_power", "tm021_pounce"):
            self.assertTrue(await self.state.add_manual_item_objective(item_id=item,quantity=1))
        self.view.refresh_from_app_state()
        by_id = {r["id"]:r for r in self.view.items}
        self.assertEqual(self.view._item_status(by_id["tm133_earth_power"]), "unverified")
        self.assertEqual(self.view._item_status(by_id["tm021_pounce"]), "unavailable")
        self.assertTrue(await self.state.set_paldea_badge("cortondo", True))
        self.view.refresh_from_app_state()
        self.assertEqual(self.view._item_status(by_id["tm021_pounce"]), "available")

    async def test_move_form_and_coverage(self):
        await self.select(["toxtricity_sv", "garchomp"])
        self.assertIn("Punk Rock", self.view._planned_ability_options(self.view.pokemon[0]))
        self.assertFalse(self.view._legal_option("garchomp", {"move_name":"Dragon Claw","source_item_id":"tm021_pounce"}))
        self.assertFalse(self.view._legal_option("garchomp", {"move_name":"Splash","source_item_id":None}))
        chart, moves = self.state.reference_data["type_chart"], self.state.moves_data
        records = [{"id":"orthworm","pokemon":"Orthworm","types":{"Orthworm":["Steel"]}}]
        coverage = planned_coverage(records,{},chart,moves,{"orthworm":{"ability":"Earth Eater"}},gen9=True)
        self.assertTrue(coverage["defensive"]["Ground"]["has_immunity"])

    async def test_team_prefill_and_recommended_item(self):
        tracker = Gen9TeamView(self.page, app_state=self.state)
        self.assertTrue(tracker.begin_prefilled_pokemon_entry("Charcadet"))
        self.assertEqual(tracker.party[0]["Pokemon"], "Charcadet")
        self.assertTrue(tracker.has_unsaved_changes)
        self.assertEqual(self.state.team_data, [])
        self.assertTrue("loaded dice" in tracker.journey_item_by_name)
        await tracker._persist_recommended_item_to_checklist("loaded_dice", "Loaded Dice")
        self.assertTrue(tracker._journey_checklist_contains_item("loaded_dice"))
        self.view.refresh_from_app_state()
        self.assertIn("item:loaded_dice", {o.id for o in self.view._pending_objectives()})

    async def test_scarlet_catalog_and_badge_refresh(self):
        state = AppState(storage=MemoryStorage())
        state.journey = create_journey(game="Scarlet", starter="Sprigatito", team=[])
        view = PaldeaJourneyView(self.page, app_state=state)
        self.assertIn("auspicious_armor", {r["id"] for r in view.items})
        self.assertNotIn("malicious_armor", {r["id"] for r in view.items})
        view.build()
        camera = view.map_view
        self.assertTrue(await state.set_paldea_badge("cortondo", True))
        view._badge_changed()
        self.assertIs(view.map_view, camera)
        self.assertEqual(view.earned_badges, 1)

    async def test_gen8_tm_reusable(self):
        state = AppState(storage=MemoryStorage())
        state.journey = create_journey(game="Sword",starter="Scorbunny",team=[])
        view = MyJourneyView(Mock(),app_state=state)
        tm = next(item for item in view.items if item["category"]=="tm")
        view.planned_pokemon_ids = ["one","two"]
        view.planned_moves = {pid:[{"move_name":"Test","source_item_id":tm["id"]}] for pid in ("one","two")}
        self.assertEqual(view._build_derived_item_requirements()[tm["id"]], 1)


if __name__ == "__main__":
    unittest.main()
