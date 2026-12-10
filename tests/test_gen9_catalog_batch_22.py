from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
from engine.gen9_data import load_sv_catalogs
ROOT=Path(__file__).resolve().parents[1]
IDS=('zorua','zoroark','sneasel','weavile','murkrow','honchkrow','gothita','gothorita','gothitelle','sinistea','polteageist','mimikyu','klefki','tropius','fomantis','lurantis','cacnea','cacturne','venonat','venomoth','pineco','forretress','scyther','scizor','heracross')
def data(n):return json.loads((ROOT/'data'/n).read_text())
class Batch22(unittest.TestCase):
 def test_every_species_has_stats_and_ability(self):
  abilities=data('abilities_registry_sv.json')['pokemon']
  for p in IDS:
   with self.subTest(p=p):
    self.assertIsNotNone(base_stats_for_id(p,game='Violet'))
    self.assertTrue(abilities[p]['normal'])
 def test_gen9_learnset_placeholders_are_not_eligible(self):
  moves=data('learnsets_sv.json')['pokemon']
  for p in IDS:
   self.assertIn(p,moves)
   self.assertTrue(moves[p]['moves'])
   assert_verification_accepted(self, data('gen9_learnset_verification.json')['pokemon'], p)
 def test_shared_stats_not_duplicated(self):
  shared={r['pokemon_id'] for r in data('pokemon_base_stats_swsh.json')}
  gen9={r['pokemon_id'] for r in data('pokemon_base_stats_sv.json')}
  for p in IDS:
   if p in shared:self.assertNotIn(p,gen9)
 def test_journey_coverage_and_unverified(self):
  rows={r['id']:r for r in data('journey_pokemon.json')}
  for p in ('zorua','sneasel','murkrow','gothita','sinistea','mimikyu','klefki','tropius','fomantis','cacnea','venonat','pineco','scyther','heracross'):
   self.assertIn(p+'_sv',rows)
   self.assertFalse(rows[p+'_sv']['primary_acquisition']['traversal_verified'])
 def test_galar_unchanged(self):
  old=data('journey_pokemon.json')
  self.assertEqual(len(old),len(set(row['id'] for row in old)))
if __name__=='__main__':unittest.main()
