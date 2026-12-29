"""Targeted milestone rules and integration with both saved-detail cards."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import flet as ft

from engine.gen9_evolution_info import evolution_steps, load_evolution_families
from engine.next_milestone import (
    next_milestone_text, sv_evolution_levels, swsh_evolution_levels,
)
from ui.viewmodels.battle_compass_vm import load_reference_data
from ui.views.gen9_team_view import Gen9TeamView
from ui.views.my_team_view import MyTeamView

DATA = Path(__file__).resolve().parents[1] / "data"


def row(name, level, **kwargs):
    return {"Pokemon": name, "Level": level, "Gender": "Male", **kwargs}


def method(level, kind="level", verified=True):
    return {"method": kind, "level": level, "supported_for_validation": verified}


class NextMilestoneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs = {g: load_reference_data(g)["learnsets"]["pokemon"] for g in ("Sword", "Violet")}
        cls.evolutions = json.loads((DATA / "evolutions.json").read_text())
        cls.families = load_evolution_families(DATA)

    def levels(self, mon, game):
        if game == "Violet":
            return sv_evolution_levels(mon, evolution_steps(
                self.families, mon["Pokemon"], mon.get("Gender"))[1])
        return swsh_evolution_levels(mon, self.evolutions, [])

    def milestone(self, mon, game):
        return next_milestone_text(mon, self.refs[game], self.levels(mon, game), game=game)

    def test_gible_and_skipped_evolution_both_generations(self):
        for game in self.refs:
            with self.subTest(game=game):
                self.assertEqual(self.milestone(row("Gible", 23), game), "Next Milestone: Evolution")
                self.assertEqual(self.milestone(row("Gible", 24), game), "Next Milestone: Level 25 - Learns Bite")
                self.assertEqual(self.milestone(row("Gible", 26), game), "Next Milestone: Level 30 - Learns Slash")
                self.assertEqual(self.milestone(row("Gabite", 24), game), "Next Milestone: Level 27 - Learns Bite")

    def test_everstone_and_move_already_known(self):
        for game in self.refs:
            with self.subTest(game=game):
                mon = row("Gible", 23, **{"Held Item": "Everstone"})
                self.assertIn("Level 25 - Learns Bite", self.milestone(mon, game))
                self.assertIn("Level 30 - Learns Slash", self.milestone(dict(mon, Move1="Bite"), game))

    def test_gender_restricted_evolution(self):
        for game in self.refs:
            for name, level in (("Combee", 20), ("Salandit", 32)):
                self.assertEqual(self.milestone(row(name, level, Gender="Female"), game), "Next Milestone: Evolution")
                self.assertNotIn("Evolution", self.milestone(row(name, level), game))
                self.assertNotIn("Evolution", self.milestone(row(name, level, Gender=""), game))

    def test_predictable_branches_and_unscheduled_conditions(self):
        for game in self.refs:
            self.assertEqual(self.milestone(row("Toxel", 29), game), "Next Milestone: Evolution")
            self.assertEqual(self.milestone(row("Tyrogue", 19), game), "Next Milestone: Evolution")
            self.assertNotIn("Evolution", self.milestone(row("Sliggoo", 49), game))
            self.assertNotIn("Evolution", self.milestone(row("Pikachu", 20), game))
        self.assertNotIn("Evolution", self.milestone(row("Finizen", 37), "Violet"))
        self.assertNotIn("Evolution", self.milestone(row("Pawmo", 90), "Violet"))

    def test_regional_species_and_transfers(self):
        self.assertIn(35, self.levels(row("Unovan Darumaka", 34), "Sword"))
        self.assertEqual(self.levels(row("Darumaka", 34), "Sword"), [])
        self.assertIn(34, self.levels(row("Unovan Yamask", 33), "Sword"))
        self.assertEqual(self.levels(row("Yamask", 33), "Sword"), [])
        self.assertEqual(self.milestone(row("Galarian Meowth", 27), "Violet"), "Next Milestone: Evolution")
        self.assertEqual(self.milestone(row("Hisuian Zorua", 29), "Violet"), "Next Milestone: Evolution")
        self.assertEqual(self.milestone(row("Hakamo-o", 44), "Violet"), "Next Milestone: Evolution")

    def test_only_future_verified_level_moves_and_ties(self):
        learnsets = {"gible": {"moves": {
            "Bite": [method(25)], "Slash": [method(25)],
            "Tackle": [method(1)], "Dragon Breath": [method(24)],
            "Fake": [method(23, verified=False)], "TM Move": [method(23, "tm")],
            "Egg Move": [method(23, "egg")], "Evolution Move": [method(0)],
        }}}
        mon = row("Gible", 24)
        self.assertEqual(next_milestone_text(mon, learnsets, [25], game="Sword"),
                         "Next Milestone: Level 25 - Learns Bite, Slash + Evolution")
        self.assertEqual(next_milestone_text(mon, learnsets, [24], game="Sword"),
                         "Next Milestone: Level 25 - Learns Bite, Slash")
        self.assertEqual(next_milestone_text(dict(mon, Move1="Bite"), learnsets, [], game="Sword"),
                         "Next Milestone: Level 25 - Learns Slash")

    def test_end_of_learnset_and_missing_reference(self):
        for game in self.refs:
            self.assertEqual(self.milestone(row("Garchomp", 100), game), "Next Milestone: None")
            self.assertEqual(self.milestone(row("Garchomp", 99), game), "Next Milestone: None")
            self.assertEqual(self.milestone(row("Gible", ""), game), "Next Milestone: Unavailable")
            self.assertEqual(self.milestone(row("Not a species", 10), game), "Next Milestone: Unavailable")

    def test_generation_and_gender_specific_learnsets(self):
        # A synthetic contrasting learnset makes fallback to another game/form obvious.
        mon = row("Indeedee", 10, Gender="Female")
        refs = {"indeedee-female": {"moves": {"Future Sight": [method(12)]}},
                "indeedee-male": {"moves": {"Psychic": [method(11)]}}}
        self.assertIn("Future Sight", next_milestone_text(mon, refs, [], game="Violet"))
        self.assertIn("Psychic", next_milestone_text(dict(mon, Gender="Male"), refs, [], game="Sword"))
        self.assertEqual(next_milestone_text(dict(mon, Gender=""), refs, [], game="Violet"), "Next Milestone: Unavailable")
        differing = []
        for level in range(1, 100):
            m = row("Pikachu", level)
            if self.milestone(m, "Sword") != self.milestone(m, "Violet"):
                differing.append(level)
        # Gen VIII/IX differ for Pikachu; ensure actual reference data can produce different results.
        self.assertTrue(differing)

    def test_detail_card_integration(self):
        # Build actual Flet card trees, isolating unrelated stats/image rendering.
        def filler(*args, **kwargs):
            return ft.Container()
        def texts(control):
            if isinstance(control, ft.Text):
                yield control.value
            for child in getattr(control, "controls", ()) or ():
                yield from texts(child)
            content = getattr(control, "content", None)
            if isinstance(content, ft.Control):
                yield from texts(content)
        for game, cls, method_name in (("Sword", MyTeamView, "_build_detail_card"),
                                       ("Violet", Gen9TeamView, "_detail")):
            common = dict(app_state=SimpleNamespace(game=game), learnsets=self.refs[game])
            if game == "Sword":
                harness = SimpleNamespace(**common, evolutions=self.evolutions,
                    _evolution_steps_for=lambda name: [], _asset_src=lambda path: str(path),
                    **{k: filler for k in ("_build_type_badges", "_build_evolution_summary",
                        "_build_nature_summary", "_build_stats", "_build_moves", "_build_footer")})
            else:
                harness = SimpleNamespace(**common, evolution_families=self.families,
                    **{k: filler for k in ("_image", "_header_badges", "_evolution_summary",
                        "_nature_summary", "_stat_row", "_move_cards", "_detail_footer")})
            for mon, expected in [(row("Gible", 23), "Evolution"), (row("Gible", 24), "Level 25 - Learns Bite"),
                                  (row("Gabite", 24), "Level 27 - Learns Bite")]:
                with patch("ui.views.my_team_view.get_sprite_path", return_value=None):
                    card = getattr(cls, method_name)(harness, mon)
                self.assertIn("Next Milestone: " + expected, list(texts(card)))


if __name__ == "__main__":
    unittest.main()
