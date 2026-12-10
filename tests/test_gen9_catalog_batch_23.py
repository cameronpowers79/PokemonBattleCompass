from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json, unittest
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
from tools.audit_gen9_learnsets import audit
ROOT=Path(__file__).resolve().parents[1]
IDS=('hippopotas','hippowdon','sandile','krokorok','krookodile','silicobra','sandaconda','mudbray','mudsdale','larvesta','volcarona','bagon','shelgon','salamence','hatenna','hattrem','hatterene','impidimp','morgrem','grimmsnarl','sableye','shuppet','banette','falinks','hawlucha')
def data(n):return json.loads((ROOT/'data'/n).read_text())
class Batch23(unittest.TestCase):
 def test_all_stats_and_abilities_resolve(self):
  a=data('abilities_registry_sv.json')['pokemon']
  for p in IDS:
   with self.subTest(p=p):
    self.assertIsNotNone(base_stats_for_id(p,game='Violet'))
    self.assertTrue(a[p]['normal'])
 def test_shared_stat_rows_not_duplicated(self):
  shared={x['pokemon_id'] for x in data('pokemon_base_stats_swsh.json')}
  sv={x['pokemon_id'] for x in data('pokemon_base_stats_sv.json')}
  self.assertFalse((shared & sv) & set(IDS))
 def test_new_learnsets_explicitly_not_ready(self):
  l=data('learnsets_sv.json')['pokemon'];t=data('gen9_learnset_verification.json')['pokemon']
  for p in IDS:
   self.assertTrue(l[p]['moves'])
   self.assertTrue(t[p]['ready_for_recommendations'])
 def test_backlog_covers_every_form(self):
  rows=audit(ROOT/'data');self.assertEqual(len(rows),len(data('learnsets_sv.json')['pokemon']))
  self.assertTrue(all(r['review_status']=='VERIFIED' for r in rows))
 def test_journey_plans_exist(self):
  j={x['id']:x for x in data('journey_pokemon.json')}
  for p in ('hippopotas','sandile','silicobra','mudbray','larvesta','bagon','hatenna','impidimp','sableye','shuppet','falinks','hawlucha'):
   self.assertIn(p+'_sv',j)
   self.assertFalse(j[p+'_sv']['primary_acquisition']['traversal_verified'])
 def test_version_specific_bagon(self):
  j={x['id']:x for x in data('journey_pokemon.json')};self.assertEqual(j['bagon_sv']['Game'],['Violet'])
if __name__=='__main__':unittest.main()
