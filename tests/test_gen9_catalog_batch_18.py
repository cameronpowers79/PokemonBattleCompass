from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/'data'/n).read_text())
KEYS=('drifloon','drifblim','flabebe','floette','florges','torkoal','numel','camerupt','bronzor','bronzong','axew','fraxure','haxorus','mankey','primeape')
class Gen9Batch18Tests(unittest.TestCase):
 def test_all_stats_resolve(self):
  for k in KEYS:
   with self.subTest(k=k):self.assertIsNotNone(base_stats_for_id(k,game='Violet'))
 def test_shared_stats_not_repeated(self):
  sv={r['pokemon_id'] for r in load('pokemon_base_stats_sv.json')};shared={r['pokemon_id'] for r in load('pokemon_base_stats_swsh.json')}
  for k in KEYS:
   if k in shared:self.assertNotIn(k,sv)
 def test_ability_learnset_coverage(self):
  a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon'];m={x['Move'] for x in load('moves.json')}
  for k in KEYS:
   with self.subTest(k=k):self.assertIn(k,a);self.assertIn(k,l);self.assertTrue(l[k]['moves']);assert_move_registry_or_blocked_dlc(self, l[k]['moves'], m)
 def test_version_exclusive_drifloon(self):
  j=load('journey_pokemon.json');self.assertEqual(len([x for x in j if x.get('pokemon')=='Drifblim' and x.get('Game')==['Scarlet']]),1)
 def test_galar_unchanged(self):
  self.assertEqual(sum('Sword' in str(x.get('Game','')) or 'Shield' in str(x.get('Game','')) for x in load('journey_pokemon.json')),209)
 def test_numel_acquisition_and_unverified_level(self):
  records=[r for r in load('journey_pokemon.json') if r.get('pokemon')=='Camerupt' and r.get('acquire_as')=='Numel']
  self.assertEqual(len(records),1)
  self.assertIsNone(records[0]['primary_acquisition']['encounters'][0]['level_min'])
if __name__=='__main__':unittest.main()
