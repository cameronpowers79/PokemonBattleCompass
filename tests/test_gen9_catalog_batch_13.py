from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def load(n):return json.loads((R/'data'/n).read_text())
KEYS=('buizel','floatzel','psyduck','golduck','chewtle','drednaw','igglybuff','jigglypuff','wigglytuff','ralts','kirlia','gardevoir','gallade','drowzee','hypno')

def load_effective_stats():
 sv=load('pokemon_base_stats_sv.json')
 common=load('pokemon_base_stats_swsh.json')
 ids=set(load('learnsets_sv.json')['pokemon'])
 merged={r['pokemon_id']:r for r in common if r['pokemon_id'] in ids}
 merged.update({r['pokemon_id']:r for r in sv})
 return list(merged.values())

class Batch13Tests(unittest.TestCase):
 def test_species_presence(self):
  s={x['pokemon_id'] for x in load_effective_stats()};a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon']
  for k in KEYS:
   with self.subTest(pokemon=k):
    self.assertIn(k,s);self.assertIn(k,a);self.assertIn(k,l);self.assertTrue(l[k]['moves'])
 def test_gen9_ability_change(self):
  a=load('abilities_registry_sv.json')['pokemon'];self.assertIn('Sharpness',a['gallade']['normal'])
 def test_evolution_moves(self):
  l=load('learnsets_sv.json')['pokemon'];self.assertTrue(any(x.get('level') == 0 and x['method'] == 'level' for x in l['gallade']['moves']['Slash']))
 def test_gallade_male_requirement(self):
  r=next(j for j in load('journey_pokemon.json')[209:] if j['pokemon']=='Gallade');self.assertIn('male only',r['evolution_summary'])
 def test_unverified_traversal(self):
  j=load('journey_pokemon.json')
  for key in ('floatzel','golduck','drednaw','wigglytuff','gardevoir','gallade','hypno'):
   r=next(x for x in j[209:] if x['pokemon']==key.capitalize());self.assertFalse(r['primary_acquisition']['traversal_verified'])
 def test_galar_unchanged_count(self):
  j=load('journey_pokemon.json');self.assertEqual(sum('Sword' in str(x.get('Game','')) or 'Shield' in str(x.get('Game','')) for x in j),209)
if __name__=='__main__':unittest.main()
