"""Frozen Sword/Shield behavior before Gen IX engine work (Milestone 0.1).

Run from project root:
    python -m unittest discover -s tests -p 'test_gen8_regression_baseline.py' -v

The expected values below were measured from the UNMODIFIED source snapshot.
They are regression snapshots, not independent cartridge-accuracy proofs.
"""
import unittest

from engine.calculations import calculate_damage_range, calculate_move_score
from engine.game_support import matches_game, mechanics_for
from engine.mechanics import (
    get_effective_pokemon_types,
    get_guaranteed_weather,
    get_stab_multiplier,
    get_type_multiplier,
    get_weather_defense_stat_multiplier,
)
from ui.storage.journey_storage import (
    JOURNEY_SCHEMA_VERSION,
    create_journey,
    parse_journey_export,
    serialize_journey_export,
    ensure_owned_member_ids,
)
from ui.viewmodels.battle_compass_vm import (
    load_reference_data,
    build_battle_compass_view_model,
)


ATTACKER = {
    "Pokemon": "Charizard", "Type1": "Fire", "Type2": "Flying",
    "Level": 50, "HP": 150, "ATK": 100, "DEF": 90,
    "SPA": 125, "SPD": 105, "SPE": 110, "Ability": "Blaze",
}
DEFENDER = {
    "Pokemon": "Venusaur", "Type1": "Grass", "Type2": "Poison",
    "Level": 50, "HP": 160, "ATK": 100, "DEF": 100,
    "SPA": 110, "SPD": 110, "SPE": 90, "Ability": "Overgrow",
}


def attack(move_type="Fire", category="Special", power=90):
    return {
        "Move": "Regression Fixture", "Type": move_type,
        "Category": category, "Power": power, "Accuracy": 100,
    }


class TestMechanicsBaseline(unittest.TestCase):
    def test_type_effectiveness_and_immunity(self):
        self.assertEqual(get_type_multiplier("Fire", ["Grass", "Poison"]), 2)
        self.assertEqual(get_type_multiplier("Electric", ["Ground", "Flying"]), 0)
        self.assertEqual(get_type_multiplier("Ground", ["Fire", "Steel"]), 4)

    def test_stab_and_nonstab(self):
        self.assertEqual(get_stab_multiplier("Fire", ["Fire", "Flying"], ATTACKER), 1.5)
        self.assertEqual(get_stab_multiplier("Water", ["Fire", "Flying"], ATTACKER), 1)

    def test_original_defensive_types(self):
        self.assertEqual(get_effective_pokemon_types(DEFENDER), ["Grass", "Poison"])

    def test_snow_warning_still_sets_hail_in_gen8(self):
        hail_setter = dict(ATTACKER, Ability="Snow Warning")
        self.assertEqual(get_guaranteed_weather(hail_setter, DEFENDER), "Hail")
        self.assertIsNone(get_guaranteed_weather(
            hail_setter, dict(DEFENDER, Ability="Drought")
        ))

    def test_sandstorm_rock_special_defense(self):
        rock = dict(DEFENDER, Type1="Rock", Type2="")
        self.assertEqual(get_weather_defense_stat_multiplier(
            rock, attack("Water", "Special"), "Sandstorm"), 1.5)
        self.assertEqual(get_weather_defense_stat_multiplier(
            rock, attack("Ground", "Physical"), "Sandstorm"), 1)
        self.assertEqual(get_weather_defense_stat_multiplier(
            DEFENDER, attack("Water", "Special"), "Sandstorm"), 1)


class TestCalculationBaseline(unittest.TestCase):
    def test_damage_range_snapshots(self):
        cases = [
            (attack("Fire"), (119.0, 141.0)),
            (attack("Water"), (19.0, 23.0)),
            (attack("Normal", "Physical", 80), (31.0, 37.0)),
            (attack("Ground", "Physical", 80), (31.0, 37.0)),
        ]
        for move, expected in cases:
            with self.subTest(move=move["Type"]):
                self.assertEqual(calculate_damage_range(ATTACKER, DEFENDER, move), expected)

    def test_move_score_snapshots(self):
        for move, expected in [
            (attack("Fire"), 306.8181818181818),
            (attack("Water"), 51.13636363636363),
            (attack("Normal", "Physical", 80), 80.0),
        ]:
            with self.subTest(move=move["Type"]):
                self.assertAlmostEqual(calculate_move_score(ATTACKER, DEFENDER, move), expected)

    def test_weather_damage_and_score_snapshots(self):
        move = attack("Fire")
        scenarios = [
            (None, (119.0, 141.0), 306.8181818181818),
            ("Sun", (179.0, 211.0), 460.22727272727275),
            ("Rain", (59.0, 70.0), 153.4090909090909),
            ("Hail", (119.0, 141.0), 306.8181818181818),
        ]
        for weather, damage, score in scenarios:
            with self.subTest(weather=weather):
                self.assertEqual(calculate_damage_range(
                    ATTACKER, DEFENDER, move, weather_override=weather), damage)
                self.assertAlmostEqual(calculate_move_score(
                    ATTACKER, DEFENDER, move, weather_override=weather), score)

    def test_zero_damage_on_immunity(self):
        electric = attack("Electric")
        ground_target = dict(DEFENDER, Type1="Ground", Type2="")
        self.assertEqual(calculate_damage_range(ATTACKER, ground_target, electric), (0, 0))
        self.assertEqual(calculate_move_score(ATTACKER, ground_target, electric), 0)


class TestGameAndStorageBaseline(unittest.TestCase):
    def test_mechanics_family_isolation(self):
        self.assertEqual(mechanics_for("Sword"), "swsh")
        self.assertEqual(mechanics_for("Shield"), "swsh")
        self.assertEqual(mechanics_for("Violet"), "sv")
        self.assertEqual(mechanics_for("Scarlet"), "sv")

    def test_legacy_and_explicit_game_filtering(self):
        self.assertTrue(matches_game({}, "Sword"))
        self.assertTrue(matches_game({}, "Shield"))
        self.assertFalse(matches_game({}, "Violet"))
        self.assertTrue(matches_game({"Game": "Violet"}, "Violet"))
        self.assertFalse(matches_game({"Game": "Violet"}, "Sword"))

    def test_journey_export_round_trip_preserves_team_and_box(self):
        journey = create_journey(starter="Grookey", game="Sword", team=[
            {"Pokemon": "Grookey", "Level": 5, "Nickname": "Leaf"},
        ])
        journey["box"].append({"Pokemon": "Yamper", "Level": 8, "MemberID": "box-unique"})
        ensure_owned_member_ids(journey)
        journey["my_journey"]["earned_badges"] = 3
        exported = serialize_journey_export(journey, app_version="0.3.1")
        imported = parse_journey_export(exported)
        self.assertEqual(imported.status, "valid", imported.error)
        self.assertEqual(imported.journey["schema_version"], JOURNEY_SCHEMA_VERSION)
        self.assertEqual(imported.journey["game"], "Sword")
        self.assertEqual(imported.journey["my_journey"]["earned_badges"], 3)
        self.assertEqual(imported.journey["team"], journey["team"])
        self.assertEqual(imported.journey["box"], journey["box"])

    def test_duplicate_member_ids_are_repaired(self):
        journey = create_journey(starter="Scorbunny", game="Shield", team=[
            {"Pokemon": "Scorbunny", "MemberID": "same"},
        ])
        journey["box"].append({"Pokemon": "Wooloo", "MemberID": "same"})
        self.assertTrue(ensure_owned_member_ids(journey))
        self.assertEqual(journey["team"][0]["MemberID"], "same")
        self.assertNotEqual(journey["box"][0]["MemberID"], "same")


class TestViewModelBaseline(unittest.TestCase):
    def test_bundled_sword_matchup_recommendation(self):
        data = load_reference_data()
        self.assertGreater(len(data["opponents"]), 0)
        vm = build_battle_compass_view_model(
            team_data=data["team_data"], opponent=data["opponents"][0],
            items=data["items"], ability_rules=data["ability_rules"],
            moves_data=data["moves_data"],
        )
        self.assertIsNotNone(vm.recommendation)
        self.assertEqual(data["opponents"][0]["Pokemon"], "Hitmontop")
        self.assertEqual(vm.recommendation.pokemon["Pokemon"], "Sylveon")
        self.assertEqual(vm.recommendation.best_move["Move"], "Moonblast")
        self.assertAlmostEqual(vm.recommendation.best_move_score, 586.78, places=2)
        self.assertAlmostEqual(vm.recommendation.ratio, 19.04, places=2)
        self.assertEqual(vm.recommendation.matchup_label, "Comfortable")


if __name__ == "__main__":
    unittest.main()
