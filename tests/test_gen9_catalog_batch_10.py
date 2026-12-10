from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/'data'/n).read_text(encoding='utf8'))
KEYS=('tandemaus','maushold','tauros_paldea_combat','tauros_paldea_blaze','tauros_paldea_aqua','hoppip','skiploom','jumpluff','fletchling','fletchinder','talonflame','houndour','houndoom','yungoos','gumshoos')

def load_effective_stats():
 sv=load('pokemon_base_stats_sv.json')
 common=load('pokemon_base_stats_swsh.json')
 ids=set(load('learnsets_sv.json')['pokemon'])
 merged={r['pokemon_id']:r for r in common if r['pokemon_id'] in ids}
 merged.update({r['pokemon_id']:r for r in sv})
 return list(merged.values())

class Batch10Tests(unittest.TestCase):
 def test_all_15_species_across_references(self):
  s={r['pokemon_id'] for r in load_effective_stats()};a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon']
  for k in KEYS:
   with self.subTest(k=k):self.assertIn(k,s);self.assertIn(k,a);self.assertIn(k,l)
 def test_tauros_forms(self):
  a=load('abilities_registry_sv.json')['pokemon'];s={r['pokemon_id']:r for r in load_effective_stats()};j={r['id']:r for r in load('journey_pokemon.json')}
  for form in ('combat','blaze','aqua'):
   k='tauros_paldea_'+form
   self.assertEqual(a[k]['hidden'],'Cud Chew');self.assertEqual(s[k]['ATK'],110)
  self.assertEqual(j['tauros_paldea_blaze']['Game'],['Scarlet']);self.assertEqual(j['tauros_paldea_aqua']['Game'],['Violet'])
 def test_family_plans(self):
  j={r['id']:r for r in load('journey_pokemon.json')}
  for k in ('maushold','jumpluff','talonflame','houndoom','gumshoos'):
   self.assertFalse(j[k]['primary_acquisition']['traversal_verified'])
  self.assertEqual(len(j['jumpluff']['evolution_steps']),2)
 def test_moves_and_galar(self):
  m={r['Move'] for r in load('moves.json')};l=load('learnsets_sv.json')['pokemon'];j=load('journey_pokemon.json')
  for k in KEYS:
   self.assertGreaterEqual(len(l[k]['moves']),8)
   assert_move_registry_or_blocked_dlc(self, l[k]['moves'], m)
  self.assertEqual(sum('Sword' in rec.get('Game',[]) or 'Shield' in rec.get('Game',[]) for rec in j),209)
 def test_coverage_counts(self):
  self.assertGreaterEqual(len(load_effective_stats()),122)
  self.assertGreaterEqual(len(load('journey_pokemon.json')),284)
if __name__=='__main__':unittest.main()
