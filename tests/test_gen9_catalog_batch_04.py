from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
"""Batch 04: Squawkabilly plumages and Tadbulb/Bellibolt base SV data."""
import json
import unittest
from pathlib import Path
from engine.gen9_data import load_sv_catalogs
from engine.gen9_acquisition import validate_sv_journey_record

D = Path(__file__).resolve().parents[1] / 'data'
FORMS = ['green', 'blue', 'yellow', 'white']
IDS = {f'squawkabilly-{c}' for c in FORMS} | {'tadbulb', 'bellibolt'}

class Gen9Batch04Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        moves = {r['Move'] for r in json.loads((D/'moves.json').read_text(encoding='utf8'))}
        cls.catalogs = load_sv_catalogs(D, known_moves=moves)
        cls.journey = {r['id']:r for r in json.loads((D/'journey_pokemon.json').read_text(encoding='utf8'))}

    def test_all_form_records_have_stats_abilities_and_moves(self):
        stats = {r['pokemon_id'] for r in self.catalogs['base_stats']}
        self.assertTrue(IDS.issubset(stats))
        self.assertTrue(all(self.catalogs['learnsets']['pokemon'][key]['moves'] for key in IDS))
        self.assertTrue(IDS.issubset(self.catalogs['abilities']['pokemon']))

    def test_squawkabilly_hidden_ability_differs_only_by_plumage_group(self):
        ab = self.catalogs['abilities']['pokemon']
        for color in FORMS:
            entry = ab[f'squawkabilly-{color}']
            self.assertEqual(entry['normal'], ['Intimidate', 'Hustle'])
            self.assertEqual(entry['hidden'], 'Guts' if color in ('green','blue') else 'Sheer Force')

    def test_base_stats_and_bellibolt_ability(self):
        st = {r['pokemon_id']:r for r in self.catalogs['base_stats']}
        self.assertEqual((st['tadbulb']['HP'],st['bellibolt']['SPA']),(61,103))
        self.assertEqual(self.catalogs['abilities']['pokemon']['bellibolt']['normal'][0], 'Electromorphosis')

    def test_tms_base_game_only_and_no_egg_moves(self):
        for key in IDS:
            for methods in self.catalogs['learnsets']['pokemon'][key]['moves'].values():
                for row in methods:
                    assert_acquisition_policy(self, {'_': [row]})
                    if row['method']=='tm': assert_acquisition_policy(self, {'_': [row]})

    def test_forms_and_thunder_stone_acquisition(self):
        for color in FORMS:
            key=f'squawkabilly-{color}'
            rec=self.journey[key]
            self.assertIn(f'squawkabilly-{color}-texture.png',rec['marker_asset'])
            self.assertEqual(rec['primary_acquisition']['encounters'][0]['level_min'],2 if color=='green' else 12)
            validate_sv_journey_record(rec)
        rec=self.journey['bellibolt']
        self.assertEqual(rec['acquire_as'],'Tadbulb')
        self.assertEqual(rec['evolution_steps'][0]['item'],'Thunder Stone')
        validate_sv_journey_record(rec)

    def test_existing_galar_records_unchanged_in_count(self):
        rows=json.loads((D/'journey_pokemon.json').read_text(encoding='utf8'))
        self.assertEqual(sum(r.get('Game') not in (['Scarlet','Violet'], ['Scarlet'], ['Violet']) for r in rows),209)

if __name__=='__main__': unittest.main()
