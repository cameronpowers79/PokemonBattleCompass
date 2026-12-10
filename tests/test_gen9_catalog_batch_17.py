from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/'data'/n).read_text())
KEYS=('phanpy','donphan','cufant','copperajah','gible','gabite','garchomp','wingull','pelipper','magikarp','gyarados','arrokuda','barraskewda','gulpin','swalot')
class Gen9Batch17Tests(unittest.TestCase):
 def test_all_stats_resolve(self):
  for k in KEYS:
   with self.subTest(k=k):self.assertIsNotNone(base_stats_for_id(k,game='Violet'))
 def test_no_duplicate_shared_stat_rows(self):
  sv={r['pokemon_id'] for r in load('pokemon_base_stats_sv.json')}
  for k in ('copperajah','pelipper','gyarados','barraskewda'):self.assertNotIn(k,sv)
 def test_ability_learnset_coverage(self):
  a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon'];m={x['Move'] for x in load('moves.json')}
  for k in KEYS:
   with self.subTest(k=k):self.assertIn(k,a);self.assertIn(k,l);self.assertTrue(l[k]['moves']);assert_move_registry_or_blocked_dlc(self, l[k]['moves'], m)
 def test_evolution_moves(self):
  l=load('learnsets_sv.json')['pokemon']
  for k,m in [('donphan','Fury Attack'),('copperajah','Heavy Slam'),('garchomp','Crunch'),('gyarados','Bite'),('swalot','Body Slam')]:
   self.assertTrue(any(x.get('level') == 0 and x['method'] == 'level' for x in l[k]['moves'][m]))
 def test_violet_only_gulpin(self):
  rows=[x for x in load('journey_pokemon.json') if x.get('pokemon')=='Swalot' and x.get('Game')==['Violet']]
  self.assertEqual(len(rows),1)
 def test_no_galar_changes(self):
  self.assertEqual(sum('Sword' in str(x.get('Game','')) or 'Shield' in str(x.get('Game','')) for x in load('journey_pokemon.json')),209)
if __name__=='__main__':unittest.main()
