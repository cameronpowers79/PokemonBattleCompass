"""Gen VIII targets in SV planner: transfer-only presentation and persisted state."""
import unittest
from unittest.mock import Mock

from engine.data_loader import load_json
from engine.game_support import matches_game, resolve_game_record
from engine.paldea_planning import sv_planner_catalog, TRANSFER_LOCATION
from ui.storage.journey_storage import create_journey
from ui.viewmodels.app_state import AppState
from ui.views.paldea_planner_view import PaldeaJourneyView
from tests.test_phase4d_paldea_items import MemoryStorage


class TransferPlannerTests(unittest.IsolatedAsyncioTestCase):
    def test_catalog_compatibility_and_native_parity(self):
        source = load_json("journey_pokemon")
        for game in ("Scarlet", "Violet"):
            with self.subTest(game=game):
                rows = sv_planner_catalog(game, source)
                native = [resolve_game_record(r, game) for r in source if matches_game(r, game)]
                self.assertEqual([r for r in rows if not r.get("transfer_only")], native)
                transfers = {r["id"]: r for r in rows if r.get("transfer_only")}
                self.assertIn("duraludon", transfers)
                self.assertIn("eternatus", transfers)
                self.assertNotIn("aegislash", transfers)
                self.assertEqual(transfers["weezing"]["types"], {"Galarian Weezing": ["Poison", "Fairy"]})
                self.assertEqual(len({r["id"] for r in rows}), len(rows))
                for row in transfers.values():
                    self.assertEqual(row["primary_acquisition"]["location"], TRANSFER_LOCATION)
                    self.assertFalse(row["primary_acquisition"]["map_locations"])
                    self.assertFalse(row["required_items"])
                    self.assertFalse(row["evolution_steps"])

    async def test_add_warning_and_native_map(self):
        state = AppState(storage=MemoryStorage())
        state.journey = create_journey(game="Violet", starter="Fuecoco", team=[])
        page = Mock()
        view = PaldeaJourneyView(page, app_state=state)
        view.build()
        view._show_add_pokemon_dialog(None)
        self.assertEqual(view._add_pokemon_name_to_id["duraludon"], "duraludon")
        self.assertNotIn("aegislash", view._add_pokemon_name_to_id)
        await view._add_planned_pokemon("duraludon")
        dialog = page.show_dialog.call_args.args[0]
        self.assertIn("Trade / HOME", dialog.title.value)
        self.assertIn("Pokémon HOME", dialog.content.value)
        self.assertEqual(view._pokemon_status(view.pokemon[0]), "transfer")
        self.assertNotIn("pokemon:duraludon", view._current_objective_ids())
        self.assertIsNone(view.catalog.preview("duraludon"))
        self.assertFalse(view._pending_objectives())
        await view._add_planned_pokemon("garchomp")
        self.assertIn("pokemon:garchomp", {o.id for o in view._pending_objectives()})

    async def test_moves_item_requirements_and_saved_acquisition(self):
        state = AppState(storage=MemoryStorage())
        state.journey = create_journey(game="Violet", starter="Fuecoco", team=[])
        self.assertTrue(await state.save_planned_pokemon_ids(["duraludon", "eternatus", "weezing"]))
        view = PaldeaJourneyView(Mock(), app_state=state)
        view.build()
        self.assertEqual(len(view.pokemon), 3)
        self.assertIn("Stalwart", view._planned_ability_options(view.pokemon[0]))
        self.assertTrue(view._legal_option("duraludon", {"move_name":"Dragon Claw","source_item_id":"tm078_dragon_claw"}))
        await view._save_move_plan_slot("duraludon", 0, {"move_name":"Dragon Claw","source_item_id":"tm078_dragon_claw"})
        self.assertEqual(view._required_item_quantity("tm078_dragon_claw"), 1)
        self.assertTrue(await state.add_manual_item_objective(item_id="tm078_dragon_claw", quantity=1))
        self.assertTrue(await state.save_gen9_tracker([{"Pokemon":"Duraludon"},{"Pokemon":"Weezing"}],
                                                     [{"Pokemon":"Eternatus"}]))
        # The Kantonian form must not complete the Galarian target.
        fresh = PaldeaJourneyView(Mock(), app_state=state)
        self.assertEqual(fresh._required_item_quantity("tm078_dragon_claw"), 2)
        self.assertTrue(fresh.pokemon_obtained["duraludon"])
        self.assertTrue(fresh.pokemon_obtained["eternatus"])
        self.assertFalse(fresh.pokemon_obtained["weezing"])
        self.assertEqual({r["id"] for r in state.my_journey_data["pokemon_objectives"]}, {"duraludon", "eternatus"})
