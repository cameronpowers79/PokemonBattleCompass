from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/'data'/n).read_text())
KEYS=('rockruff','lycanroc','oricorio','basculin','meditite','medicham','riolu','lucario','barboach','whiscash','goomy','sliggoo','goodra','croagunk','toxicroak')
class Batch19Tests(unittest.TestCase):
 def test_all_stats_resolve(self):
  for k in KEYS:
   with self.subTest(pokemon=k):self.assertIsNotNone(base_stats_for_id(k,game='Violet'))
 def test_no_duplicate_shared_stats(self):
  sv={r['pokemon_id'] for r in load('pokemon_base_stats_sv.json')};shared={r['pokemon_id'] for r in load('pokemon_base_stats_swsh.json')}
  for k in KEYS:
   if k in shared:self.assertNotIn(k,sv)
 def test_ability_and_move_coverage(self):
  a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon'];known={r['Move'] for r in load('moves.json')}
  for k in KEYS:
   with self.subTest(pokemon=k):self.assertIn(k,a);self.assertIn(k,l);self.assertTrue(l[k]['moves']);assert_move_registry_or_blocked_dlc(self, l[k]['moves'], known)
 def test_evolution_methods(self):
  j=load('journey_pokemon.json');row=next(r for r in j if r['pokemon']=='Goodra' and 'Violet' in r['Game']);self.assertIn('rain',row['evolution_summary'].lower())
 def test_new_acquisitions_unverified(self):
  j=load('journey_pokemon.json')
  for name in ['Lycanroc','Oricorio','Basculin','Medicham','Lucario','Whiscash','Goodra','Toxicroak']:
   row=next(r for r in j[209:] if r['pokemon']==name)
   self.assertFalse(row['primary_acquisition']['traversal_verified'])
 def test_galar_record_count_preserved(self):
  self.assertEqual(sum('Sword' in str(r.get('Game','')) or 'Shield' in str(r.get('Game','')) for r in load('journey_pokemon.json')),209)
if __name__=='__main__':unittest.main()
