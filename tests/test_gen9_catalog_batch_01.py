from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
"""Gen IX incremental species/catalog verification. No UI wiring assumed."""
import unittest
from pathlib import Path
import json
from engine.gen9_data import load_sv_catalogs

ROOT=Path(__file__).resolve().parents[1]/'data'
EXPECTED={
    'sprigatito','floragato','meowscarada',
    'fuecoco','crocalor','skeledirge',
    'quaxly','quaxwell','quaquaval',
    'pawmi','pawmo','pawmot',
    'nacli','naclstack','garganacl',
    'charcadet','armarouge','ceruledge','wooper-paldea','clodsire',
}
class TestGen9FirstCatalogBatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.moves={r['Move'] for r in json.loads((ROOT/'moves.json').read_text(encoding='utf-8'))}
        cls.catalogs=load_sv_catalogs(ROOT,known_moves=cls.moves)

    def test_species_and_abilities(self):
        ids={r['pokemon_id'] for r in self.catalogs['base_stats']}
        self.assertTrue(EXPECTED.issubset(ids))
        self.assertTrue(EXPECTED.issubset(set(self.catalogs['abilities']['pokemon'])))

    def test_representative_stats(self):
        stats={r['pokemon_id']:r for r in self.catalogs['base_stats']}
        self.assertEqual([stats['meowscarada'][k] for k in ('HP','ATK','DEF','SPA','SPD','SPE')],[76,110,70,81,70,123])
        self.assertEqual(stats['clodsire']['HP'],130)
        self.assertEqual(stats['ceruledge']['ATK'],125)

    def test_tms_are_base_game_only(self):
        for key,row in self.catalogs['learnsets']['pokemon'].items():
            for methods in row['moves'].values():
                for method in methods:
                    if method['method']=='tm':
                        assert_acquisition_policy(self, {key: [method]})

    def test_incomplete_learnsets_are_not_disguised_as_complete(self):
        completed={k for k,v in self.catalogs['learnsets']['pokemon'].items() if k in EXPECTED and v['moves']}
        self.assertEqual(completed, EXPECTED)
        tracker=json.loads((ROOT/'gen9_learnset_verification.json').read_text())['pokemon']
        for key in EXPECTED: assert_verification_accepted(self, tracker, key)

if __name__=='__main__': unittest.main()
