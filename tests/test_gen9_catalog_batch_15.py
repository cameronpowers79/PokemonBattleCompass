from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/'data'/n).read_text())
KEYS=('bounsweet','steenee','tsareena','bonsly','sudowoodo','rolycoly','carkol','coalossal','shinx','luxio','luxray','starly','staravia','staraptor','shroomish','breloom')
class Gen9Batch15Tests(unittest.TestCase):
 def test_stats_resolve_all_sixteen(self):
  for k in KEYS:
   with self.subTest(k=k):self.assertIsNotNone(base_stats_for_id(k,game='Violet'))
 def test_shared_stats_not_duplicated(self):
  sv={r['pokemon_id'] for r in load('pokemon_base_stats_sv.json')}
  for k in ('tsareena','sudowoodo','coalossal'):self.assertNotIn(k,sv)
 def test_species_abilities_and_moves(self):
  a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon'];m={x['Move'] for x in load('moves.json')}
  for k in KEYS:
   with self.subTest(k=k):self.assertIn(k,a);self.assertIn(k,l);self.assertTrue(l[k]['moves']);assert_move_registry_or_blocked_dlc(self, l[k]['moves'], m)
 def test_special_evolutions(self):
  l=load('learnsets_sv.json')['pokemon']
  for k,m in [('tsareena','Trop Kick'),('sudowoodo','Slam'),('carkol','Flame Charge'),('coalossal','Tar Shot'),('staraptor','Close Combat'),('breloom','Mach Punch')]:
   self.assertTrue(any(x.get('level') == 0 and x['method'] == 'level' for x in l[k]['moves'][m]))
 def test_breloom_spore_reminder(self):
  self.assertTrue(any(x['method']=='reminder' for x in load('learnsets_sv.json')['pokemon']['breloom']['moves']['Spore']))
 def test_journey_plans(self):
  j=load('journey_pokemon.json')
  for k in ('tsareena','sudowoodo','coalossal','luxray','staraptor','breloom'):
   self.assertTrue(any(x['pokemon'].lower()==k and x['Game']==['Scarlet','Violet'] and x['primary_acquisition']['traversal_verified'] is False for x in j[209:]))
 def test_original_galar_count(self):
  self.assertEqual(sum('Sword' in str(x.get('Game','')) or 'Shield' in str(x.get('Game','')) for x in load('journey_pokemon.json')),209)
if __name__=='__main__':unittest.main()
