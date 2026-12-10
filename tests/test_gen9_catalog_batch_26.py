from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json, unittest
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
from tools.audit_paldea_coverage import roots
ROOT=Path(__file__).resolve().parents[1]
def d(n): return json.loads((ROOT/'data'/n).read_text())
IDS=('snom', 'frosmoth', 'snover', 'abomasnow', 'delibird', 'cubchoo', 'beartic', 'snorunt', 'glalie', 'froslass', 'cryogonal', 'bergmite', 'avalugg', 'rufflet', 'braviary', 'pawniard', 'bisharp', 'deino', 'zweilous', 'hydreigon')
class Batch26(unittest.TestCase):
 def test_stats_and_abilities(self):
  abilities=d('abilities_registry_sv.json')['pokemon']
  for pid in IDS:
   with self.subTest(pid=pid):
    self.assertIsNotNone(base_stats_for_id(pid,game='Violet'))
    self.assertTrue(abilities[pid]['normal'])
 def test_no_stat_duplication(self):
  a={v['pokemon_id'] for v in d('pokemon_base_stats_sv.json')}
  b={v['pokemon_id'] for v in d('pokemon_base_stats_swsh.json')}
  self.assertFalse(a & b & set(IDS))
 def test_journey_and_verification(self):
  records={v['id']:v for v in d('journey_pokemon.json')}
  tracker=d('gen9_learnset_verification.json')['pokemon']
  moves=d('learnsets_sv.json')['pokemon']
  for base in ('snom','snover','delibird','cubchoo','snorunt','cryogonal','bergmite','rufflet','pawniard','deino'):
   self.assertIn(base+'_sv',records)
   self.assertFalse(records[base+'_sv']['primary_acquisition']['traversal_verified'])
  for pid in IDS:
   self.assertTrue(tracker[pid]['ready_for_recommendations'])
   self.assertTrue(moves[pid]['moves'])
 def test_form_resolution(self):
  self.assertEqual(roots('indeedee-male'),'indeedee')
  self.assertEqual(roots('indeedee-female'),'indeedee')
  self.assertEqual(roots('Indeedee'),'indeedee')
 def test_versions(self):
  records={v['id']:v for v in d('journey_pokemon.json')}
  self.assertEqual(records['deino_sv']['Game'],['Scarlet'])
if __name__=='__main__':unittest.main()
