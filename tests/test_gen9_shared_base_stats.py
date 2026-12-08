import json
import unittest
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
from engine.gen9_data import load_sv_catalogs

DATA = Path(__file__).resolve().parents[1] / 'data'

class SharedBaseStatsTests(unittest.TestCase):
    def test_no_redundant_sv_stats(self):
        swsh={r['pokemon_id']:r for r in json.loads((DATA/'pokemon_base_stats_swsh.json').read_text())}
        sv=json.loads((DATA/'pokemon_base_stats_sv.json').read_text())
        self.assertFalse([r['pokemon_id'] for r in sv if r['pokemon_id'] in swsh and r==swsh[r['pokemon_id']]])
    def test_shared_lookup_and_sv_only_lookup(self):
        self.assertEqual(base_stats_for_id('gengar',game='Violet')['SPA'],130)
        self.assertEqual(base_stats_for_id('meowscarada',game='Violet')['SPE'],123)
        self.assertIsNone(base_stats_for_id('meowscarada',game='Sword'))
        self.assertIsNone(base_stats_for_id('totally-nonexistent-form',game='Violet'))
    def test_catalog_merged_without_duplicating_storage(self):
        catalogs=load_sv_catalogs(DATA)
        ids={r['pokemon_id'] for r in catalogs['base_stats']}
        self.assertEqual(ids,set(catalogs['abilities']['pokemon']))
        self.assertEqual(ids,set(catalogs['learnsets']['pokemon']))
        self.assertIn('gengar',ids)
        self.assertIn('meowscarada',ids)

if __name__=='__main__':unittest.main()
