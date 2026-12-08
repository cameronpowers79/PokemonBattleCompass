"""Milestone 0.2 — validated generation identity and legacy-safe propagation.

These tests explicitly do NOT assert Gen IX rules are implemented yet.
"""
import unittest
from unittest.mock import patch

from engine.battle_context import BattleContext, resolve_battle_context
from engine.calculations import (
    calculate_damage_range, calculate_move_score, get_best_move,
    get_worst_incoming_move, calculate_matchup_ratio,
    find_best_team_member, evaluate_team_matchups,
)
from tests.test_gen8_regression_baseline import ATTACKER, DEFENDER, attack


class TestBattleContext(unittest.TestCase):
    def test_default_is_sword_and_shield_mechanics(self):
        self.assertEqual(resolve_battle_context().game, "Sword")
        self.assertEqual(resolve_battle_context().mechanics_family, "swsh")
        self.assertEqual(BattleContext("Shield").mechanics_family, "swsh")

    def test_gen9_game_identifies_mechanics_family_without_enabling_rules(self):
        self.assertEqual(BattleContext("Violet").mechanics_family, "sv")
        self.assertEqual(BattleContext("Scarlet").mechanics_family, "sv")

    def test_unknown_games_and_wrong_context_types_rejected(self):
        with self.assertRaises(ValueError):
            BattleContext("Pokemon Violet")
        with self.assertRaises(TypeError):
            resolve_battle_context("Violet")
        with self.assertRaises(TypeError):
            calculate_move_score(ATTACKER, DEFENDER, attack(), context="Violet")
        with self.assertRaises(TypeError):
            calculate_damage_range(ATTACKER, DEFENDER, attack(), context="Violet")

    def test_context_is_immutable(self):
        from dataclasses import FrozenInstanceError
        context = BattleContext("Violet")
        with self.assertRaises(FrozenInstanceError):
            context.game = "Sword"

    def test_explicit_gen8_context_matches_legacy_results(self):
        for game in ("Sword", "Shield"):
            with self.subTest(game=game):
                context = BattleContext(game)
                self.assertEqual(
                    calculate_damage_range(ATTACKER, DEFENDER, attack(), context=context),
                    calculate_damage_range(ATTACKER, DEFENDER, attack()),
                )
                self.assertEqual(
                    calculate_move_score(ATTACKER, DEFENDER, attack(), context=context),
                    calculate_move_score(ATTACKER, DEFENDER, attack()),
                )

    def test_violet_context_is_transport_only(self):
        # Until mechanics are implemented, SV uses baseline math deliberately.
        context = BattleContext("Violet")
        self.assertEqual(
            calculate_damage_range(ATTACKER, DEFENDER, attack(), context=context),
            calculate_damage_range(ATTACKER, DEFENDER, attack()),
        )

    def test_best_move_passes_context_to_score(self):
        context = BattleContext("Violet")
        with patch("engine.calculations.get_moves", return_value=[attack()]), \
             patch("engine.calculations.calculate_move_score", return_value=5) as score:
            self.assertEqual(get_best_move(ATTACKER, DEFENDER, [], context=context)[1], 5)
            self.assertIs(score.call_args.kwargs["context"], context)

    def test_incoming_move_passes_context_to_score(self):
        context = BattleContext("Violet")
        with patch("engine.calculations.get_moves", return_value=[attack()]), \
             patch("engine.calculations.calculate_move_score", return_value=5) as score:
            self.assertEqual(get_worst_incoming_move(ATTACKER, DEFENDER, [], context=context)[1], 5)
            self.assertIs(score.call_args.kwargs["context"], context)

    def test_matchup_ratio_passes_context_both_directions(self):
        context = BattleContext("Violet")
        with patch("engine.calculations.get_best_move", return_value=(attack(), 9)) as best, \
             patch("engine.calculations.get_worst_incoming_move", return_value=(attack(), 3)) as worst:
            self.assertEqual(calculate_matchup_ratio(ATTACKER, DEFENDER, [], context=context)[-1], 3)
            self.assertIs(best.call_args.kwargs["context"], context)
            self.assertIs(worst.call_args.kwargs["context"], context)

    def test_team_evaluation_rejects_invalid_context_before_work(self):
        with self.assertRaises(TypeError):
            evaluate_team_matchups([], DEFENDER, [], context="Violet")
        with self.assertRaises(TypeError):
            find_best_team_member([], DEFENDER, [], context="Violet")


if __name__ == "__main__":
    unittest.main()
