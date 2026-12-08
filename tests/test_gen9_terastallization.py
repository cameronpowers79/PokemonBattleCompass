"""Milestone 0.3 — bounded, explicitly activated Gen IX Tera mechanics."""
import unittest
from engine.battle_context import BattleContext
from engine.calculations import (
    calculate_damage_range, calculate_move_score, get_best_move,
    calculate_matchup_ratio, resolve_move_for_matchup, apply_tera_power_floor,
)
from engine.mechanics import (
    get_effective_pokemon_types, get_stab_multiplier, get_active_tera_type,
)


def mon(name, type1, type2="", tera=None, ability="", atk=120, spa=120, defense=100, spd=100):
    return dict(Pokemon=name, Type1=type1, Type2=type2, TeraType=tera,
                Ability=ability, Level=50, HP=170, ATK=atk, SPA=spa,
                DEF=defense, SPD=spd, SPE=100)


def move(name, type_, power=80, category="Physical", **extra):
    result = dict(Move=name, Type=type_, Power=power,
                  Category=category, DamageMethod="Standard", Hits=1,
                  Priority=0)
    result.update(extra)
    return result


class TestTerastallization(unittest.TestCase):
    def setUp(self):
        self.fireghost = mon("Ceruledge", "Fire", "Ghost", tera="Ghost")
        self.grass = mon("Meowscarada", "Grass", "Dark", tera="Fire")
        self.target = mon("Target", "Normal")
        self.off = BattleContext("Violet")
        self.att = BattleContext("Violet", attacker_terastallized=True)
        self.defn = BattleContext("Violet", defender_terastallized=True)

    def test_context_validation_and_immutability(self):
        with self.assertRaises(ValueError):
            BattleContext("Sword", attacker_terastallized=True)
        with self.assertRaises(TypeError):
            BattleContext("Violet", attacker_terastallized=1)
        self.assertTrue(self.att.reversed().defender_terastallized)
        self.assertFalse(self.att.reversed().attacker_terastallized)
        self.assertEqual(self.att.reversed().reversed(), self.att)

    def test_tera_is_opt_in_and_requires_valid_type(self):
        self.assertIsNone(get_active_tera_type(self.fireghost, self.off, attacker=True))
        self.assertEqual(get_active_tera_type(self.fireghost, self.att, attacker=True), "Ghost")
        with self.assertRaises(ValueError):
            get_effective_pokemon_types(self.target, context=self.defn)
        invalid = mon("Invalid", "Normal", tera="Stellar")
        with self.assertRaises(ValueError):
            calculate_move_score(invalid, self.target, move("Tackle", "Normal"), context=self.att)

    def test_defensive_type_replaced_not_added(self):
        self.assertEqual(get_effective_pokemon_types(self.grass, context=self.off), ["Grass", "Dark"])
        self.assertEqual(get_effective_pokemon_types(self.grass, context=self.defn), ["Fire", ""])
        self.assertEqual(get_effective_pokemon_types(self.grass, context=self.att), ["Grass", "Dark"])

    def test_defensive_effectiveness_applies_in_score_and_damage(self):
        attacker = mon("Opponent", "Ground")
        earthquake = move("Earthquake", "Ground", 100)
        before = calculate_move_score(attacker, self.grass, earthquake, context=self.off)
        after = calculate_move_score(attacker, self.grass, earthquake, context=self.defn)
        self.assertAlmostEqual(after / before, 4.0)  # Grass resists Ground; Fire is weak
        initial_damage = calculate_damage_range(attacker, self.grass, earthquake, context=self.off)[1]
        tera_damage = calculate_damage_range(attacker, self.grass, earthquake, context=self.defn)[1]
        self.assertGreater(tera_damage, initial_damage)

    def test_tera_stab_same_type_and_legacy_original_stab(self):
        self.target["Type1"] = "Psychic"  # Ghost attack must not target an immune Normal type.
        ghost = move("Shadow Ball", "Ghost", category="Special")
        fire = move("Flamethrower", "Fire", category="Special")
        normal = move("Swift", "Normal", category="Special")
        self.assertAlmostEqual(calculate_move_score(self.fireghost, self.target, ghost, context=self.att) /
                               calculate_move_score(self.fireghost, self.target, ghost, context=self.off), 2 / 1.5)
        self.assertAlmostEqual(calculate_move_score(self.fireghost, self.target, fire, context=self.att),
                               calculate_move_score(self.fireghost, self.target, fire, context=self.off))
        self.assertAlmostEqual(calculate_move_score(self.fireghost, self.target, normal, context=self.att),
                               calculate_move_score(self.fireghost, self.target, normal, context=self.off))

    def test_different_type_gets_stab_original_preserved(self):
        fire = move("Flamethrower", "Fire", category="Special")
        grass = move("Energy Ball", "Grass", category="Special")
        self.assertAlmostEqual(calculate_move_score(self.grass, self.target, fire, context=self.att) /
                               calculate_move_score(self.grass, self.target, fire, context=self.off), 1.5)
        self.assertAlmostEqual(calculate_move_score(self.grass, self.target, grass, context=self.att),
                               calculate_move_score(self.grass, self.target, grass, context=self.off))

    def test_adaptability_tera_specific(self):
        adapted = mon("Adapt", "Water", tera="Water", ability="Adaptability")
        self.assertEqual(get_stab_multiplier("Water", ["Water", ""], adapted, context=self.att), 2.25)
        adapted["TeraType"] = "Fire"
        self.assertEqual(get_stab_multiplier("Fire", ["Water", ""], adapted, context=self.att), 2.0)
        self.assertEqual(get_stab_multiplier("Water", ["Water", ""], adapted, context=self.att), 1.5)

    def test_tera_blast_changes_type_and_category_only_when_active(self):
        tera_blast = move("Tera Blast", "Normal", 80, "Special", DamageMethod="Variable")
        physical = mon("Strong", "Grass", tera="Fire", atk=160, spa=80)
        not_active = resolve_move_for_matchup(physical, self.target, tera_blast, context=self.off)
        active = resolve_move_for_matchup(physical, self.target, tera_blast, context=self.att)
        self.assertEqual((not_active["Type"], not_active["Category"]), ("Normal", "Special"))
        self.assertEqual((active["Type"], active["Category"]), ("Fire", "Physical"))
        self.assertGreater(calculate_move_score(physical, self.target, tera_blast, context=self.att),
                           calculate_move_score(physical, self.target, tera_blast, context=self.off))

    def test_tera_blast_stat_ties_go_special(self):
        tera_blast = move("Tera Blast", "Normal", 80, "Special", DamageMethod="Variable")
        self.assertEqual(resolve_move_for_matchup(self.grass, self.target, tera_blast,
                                                  context=self.att)["Category"], "Special")

    def test_base_power_floor_works_for_normal_low_power_single_hit(self):
        attack = move("Ember", "Fire", 40, "Special")
        self.assertEqual(apply_tera_power_floor(self.grass, attack, 40, 1, self.att), (60, 1))
        self.assertEqual(apply_tera_power_floor(self.grass, attack, 40, 1, self.off), (40, 1))
        self.assertEqual(apply_tera_power_floor(self.grass, attack, 40, 1.5, self.att), (40, 1.5))
        self.assertGreater(calculate_damage_range(self.grass, self.target, attack, context=self.att)[1],
                           calculate_damage_range(self.grass, self.target, attack, context=self.off)[1])

    def test_floor_excludes_priority_multihit_variable_and_other_types(self):
        for attack in (move("Quick Attack", "Fire", 40, Priority=1),
                       move("Bullet Seed", "Fire", 25, Hits=3),
                       move("Variable", "Fire", 40, DamageMethod="SpeedRatioDirect"),
                       move("Scratch", "Normal", 40)):
            with self.subTest(move=attack["Move"]):
                self.assertEqual(apply_tera_power_floor(self.grass, attack, attack["Power"], 1, self.att),
                                 (attack["Power"], 1))

    def test_context_roles_reverse_for_incoming_damage(self):
        attack = move("Earthquake", "Ground", 100)
        opponent = mon("Earth", "Ground")
        opponent.update(Move1="Earthquake", Move1Type="Ground", Move1Power=100,
                        Move1Category="Physical")
        self.grass.update(Move1="Energy Ball", Move1Type="Grass", Move1Power=90,
                          Move1Category="Special")
        move_data = [move("Energy Ball", "Grass", 90, "Special"), attack]
        # Opponent's incoming Ground attack sees our tera Fire, not original Grass.
        ratio_before = calculate_matchup_ratio(self.grass, opponent, [],
                         moves_data=move_data, context=self.off)
        ratio_after = calculate_matchup_ratio(self.grass, opponent, [],
                         moves_data=move_data, context=self.att)
        self.assertNotEqual(ratio_before[-1], ratio_after[-1])
        self.assertAlmostEqual(ratio_before[3] * 4, ratio_after[3])

    def test_sword_damage_unchanged_when_tera_field_exists(self):
        attack = move("Flamethrower", "Fire", 90, "Special")
        baseline = calculate_damage_range(self.grass, self.target, attack)
        self.assertEqual(calculate_damage_range(self.grass, self.target, attack,
                                                context=BattleContext("Shield")), baseline)


if __name__ == "__main__":
    unittest.main()
