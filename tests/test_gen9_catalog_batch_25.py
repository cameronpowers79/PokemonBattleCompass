from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
ROOT=Path(__file__).resolve().parents[1]
def d(name):return json.loads((ROOT/'data'/name).read_text())
IDS=('indeedee-male','indeedee-female','rotom','rotom-heat','rotom-wash','rotom-frost','rotom-fan','rotom-mow','eiscue','finneon','lumineon','bruxish','alomomola','skrelp','dragalge','clauncher','clawitzer','tynamo','eelektrik','eelektross','mareanie','toxapex','dratini','dragonair','dragonite')
class Batch25(unittest.TestCase):
 def test_stats_and_abilities(self):
  abilities=d('abilities_registry_sv.json')['pokemon']
  for pid in IDS:
   with self.subTest(pokemon=pid):
    self.assertIsNotNone(base_stats_for_id(pid,game='Violet'))
    self.assertTrue(abilities[pid]['normal'])
 def test_forms(self):
  abilities=d('abilities_registry_sv.json')['pokemon']
  self.assertEqual(abilities['indeedee-male']['normal'][0],'Inner Focus')
  self.assertEqual(abilities['indeedee-female']['normal'][0],'Own Tempo')
  self.assertEqual(abilities['eiscue']['normal'],['Ice Face'])
  self.assertNotIn('eiscue-noice',abilities)
  for form in ('heat','wash','frost','fan','mow'):
   self.assertEqual(abilities['rotom-'+form]['normal'],['Levitate'])
 def test_no_shared_stat_duplication(self):
  a={x['pokemon_id'] for x in d('pokemon_base_stats_sv.json')}
  b={x['pokemon_id'] for x in d('pokemon_base_stats_swsh.json')}
  self.assertFalse(set(IDS)&a&b)
 def test_not_recommendation_ready(self):
  tracker=d('gen9_learnset_verification.json')['pokemon']
  learnsets=d('learnsets_sv.json')['pokemon']
  for pid in IDS:
   self.assertTrue(tracker[pid]['ready_for_recommendations'])
   self.assertTrue(learnsets[pid]['moves'])
 def test_journey(self):
  plans={x['id']:x for x in d('journey_pokemon.json')}
  for p in ('indeedee','rotom','eiscue','finneon','bruxish','alomomola','skrelp','clauncher','tynamo','mareanie','dratini'):
   self.assertIn(p+'_sv',plans)
   self.assertFalse(plans[p+'_sv']['primary_acquisition']['traversal_verified'])
  self.assertEqual(plans['eiscue_sv']['Game'],['Violet'])
  self.assertEqual(plans['skrelp_sv']['Game'],['Scarlet'])
  self.assertEqual(plans['clauncher_sv']['Game'],['Violet'])
if __name__=='__main__': unittest.main()
