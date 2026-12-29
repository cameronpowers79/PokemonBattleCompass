"""Actual received starter moves, UI/metadata, and Journey persistence."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import flet as ft

from engine.mechanics import get_stab_multiplier
from engine.next_milestone import next_milestone_text
from ui.components.starter_details import StarterDetails
from ui.viewmodels.app_state import AppState
from ui.views.onboarding_view import OnboardingView, STARTER_DEFAULTS


SV = {
    "Sprigatito": (("Scratch", "Tail Whip", "Leafage", None), "Grass", "Physical", "Overgrow", "Bite"),
    "Fuecoco": (("Tackle", "Leer", "Ember", None), "Fire", "Special", "Blaze", "Round"),
    "Quaxly": (("Pound", "Growl", "Water Gun", None), "Water", "Special", "Torrent", "Work Up"),
}
SWSH = {
    "Grookey": ("Scratch", "Growl", None, None),
    "Scorbunny": ("Tackle", "Growl", None, None),
    "Sobble": ("Pound", "Growl", None, None),
}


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


def text_values(control):
    if isinstance(control, ft.Text):
        yield control.value
    for child in getattr(control, "controls", ()) or ():
        yield from text_values(child)
    content = getattr(control, "content", None)
    if isinstance(content, ft.Control):
        yield from text_values(content)


def slots(record):
    return tuple(record.get(f"Move{i}") for i in range(1, 5))


def complete_details(details):
    details.gender_dropdown.value = "Male"
    details.nature_dropdown.value = "Hardy"
    for field in details.stat_fields.values():
        field.value = "10"
    # No native Flutter session is mounted in these tests.
    with patch.object(StarterDetails, "update"):
        details._prepare_starter(None)


class StarterTests(unittest.IsolatedAsyncioTestCase):
    def build(self, app, game, name):
        # The real onboarding construction path, with an unmounted controller.
        completed = Mock()
        controller = SimpleNamespace(app_state=app, pending_game=game,
            _starter_ready=completed, _return_to_game_selection=Mock())
        OnboardingView._build_starter_details(controller, name)
        return controller.starter_details, completed

    async def test_sv_summary_and_saved_record(self):
        app = AppState(storage=MemoryStorage())
        for game in ("Scarlet", "Violet"):
            for name, (expected, stab, category, ability, next_move) in SV.items():
                with self.subTest(game=game, starter=name):
                    detail, completed = self.build(app, game, name)
                    texts = list(text_values(detail))
                    for move in expected[:3]:
                        self.assertIn(move, texts)
                    self.assertEqual(texts.count("Empty move slot"), 1)
                    complete_details(detail)
                    completed.assert_called_once()
                    record = completed.call_args.args[0]
                    self.assertEqual(slots(record), expected)
                    self.assertEqual(record["Level"], 5)
                    self.assertEqual(record["Ability"], ability)
                    self.assertEqual(record["Type1"], stab)
                    self.assertEqual(record["TeraType"], stab)
                    self.assertEqual(record["Move3Type"], stab)
                    self.assertEqual(record["Move3Power"], 40)
                    self.assertEqual(record["Move3Category"], category)
                    self.assertEqual(record["Move3Accuracy"], 100)
                    self.assertNotIn("Move4Type", record)
                    self.assertEqual(get_stab_multiplier(record["Move3Type"], [record["Type1"]], record), 1.5)
                    self.assertEqual(get_stab_multiplier(record["Move1Type"], [record["Type1"]], record), 1)
                    refs = app.references_for_game(game)["learnsets"]["pokemon"]
                    self.assertEqual(next_milestone_text(record, refs, [16], game=game),
                                     f"Next Milestone: Level 7 - Learns {next_move}")

    async def test_swsh_two_slots_remain_unchanged(self):
        app = AppState(storage=MemoryStorage())
        for game in ("Sword", "Shield"):
            for name, expected in SWSH.items():
                with self.subTest(game=game, starter=name):
                    detail, completed = self.build(app, game, name)
                    self.assertEqual(list(text_values(detail)).count("Empty move slot"), 2)
                    complete_details(detail)
                    record = completed.call_args.args[0]
                    self.assertEqual(slots(record), expected)
                    self.assertNotIn("TeraType", record)
                    self.assertNotIn("Move3Type", record)

    async def test_new_sv_journey_roundtrip(self):
        storage = MemoryStorage()
        app = AppState(storage=storage)
        for game in ("Scarlet", "Violet"):
            for name, (expected, stab, *_) in SV.items():
                with self.subTest(game=game, starter=name):
                    detail, completed = self.build(app, game, name)
                    complete_details(detail)
                    record = completed.call_args.args[0]
                    ready = Mock()
                    failed = Mock()
                    controller = SimpleNamespace(app_state=app, pending_game=game,
                        pending_starter=name, pending_starter_record=record,
                        _show_journey_ready=ready, _show_onboarding_error=failed)
                    await OnboardingView._replace_gen9_journey(controller)
                    ready.assert_called_once()
                    failed.assert_not_called()
                    loaded = AppState(storage=storage)
                    self.assertEqual(await loaded.initialize(), "ready")
                    self.assertEqual(loaded.game, game)
                    self.assertEqual(loaded.starter, name)
                    self.assertEqual(slots(loaded.team_data[0]), expected)
                    self.assertEqual(loaded.team_data[0]["Move3Type"], stab)

    async def test_existing_saved_moves_are_not_replaced(self):
        app = AppState(storage=MemoryStorage())
        # Previously created Journeys may have manually edited or blank slots.
        for name, moves in (("Fuecoco", ("Tackle", "Leer", None, None)),
                            ("Sprigatito", ("Scratch", "Bite", "Hone Claws", None))):
            record = {"Pokemon": name, "Level": 10,
                      **{f"Move{i}": move for i, move in enumerate(moves, 1)}}
            self.assertTrue(await app.replace_journey(game="Violet", starter=name, team_data=[record]))
            loaded = AppState(storage=app.storage)
            self.assertEqual(await loaded.initialize(), "ready")
            self.assertEqual(slots(loaded.team_data[0]), moves)


if __name__ == "__main__":
    unittest.main()
