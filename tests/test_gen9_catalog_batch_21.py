from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import unittest,json
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
ROOT=Path(__file__).resolve().parents[1]
IDS=('toxel','toxtricity','toxtricity-low-key','dedenne','pachirisu','stantler','foongus','amoonguss','voltorb','electrode','magnemite','magneton','magnezone','ditto','teddiursa','ursaring','zangoose','seviper','swablu','altaria','skiddo','gogoat','litleo','pyroar','stunky','skuntank')
def get(f):return json.loads((ROOT/'data'/f).read_text())
class Batch21Tests(unittest.TestCase):
 def test_all_stats_resolve(self):
  for pid in IDS:
   with self.subTest(pid=pid):self.assertIsNotNone(base_stats_for_id(pid,game='Violet'))
 def test_gen9_ability_and_learnset_presence(self):
  a=get('abilities_registry_sv.json')['pokemon'];l=get('learnsets_sv.json')['pokemon']
  for pid in IDS:
   self.assertIn(pid,a);self.assertIn(pid,l);self.assertTrue(l[pid]['moves'])
 def test_shared_stats_not_duplicated(self):
  s={r['pokemon_id'] for r in get('pokemon_base_stats_sv.json')}
  for pid in ('ditto','skuntank'):self.assertNotIn(pid,s)
 def test_toxtricity_form_abilities(self):
  a=get('abilities_registry_sv.json')['pokemon'];self.assertIn('Plus',a['toxtricity']['normal']);self.assertIn('Minus',a['toxtricity-low-key']['normal'])
 def test_uncertain_moves_not_strategy_ready(self):
  l=get('learnsets_sv.json')['pokemon'];t=get('gen9_learnset_verification.json')['pokemon']
  for pid in IDS:
   assert_acquisition_policy(self,l[pid]['moves']);assert_verification_accepted(self,t,pid)
 def test_all_journey_acquisitions_unverified_traversal(self):
  j=get('journey_pokemon.json')
  for p in j:
   if p['id'].endswith('_sv') and p['id'] in ('toxtricity_sv','dedenne_sv','magnezone_sv','skuntank_sv'):
    self.assertFalse(p['primary_acquisition']['traversal_verified'])
if __name__=='__main__':unittest.main()
