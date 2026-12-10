from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def load(n):return json.loads((R/'data'/n).read_text())
KEYS=('gastly','haunter','gengar','pichu','pikachu','raichu','slakoth','vigoroth','slaking','diglett','dugtrio','meowth','persian','growlithe','arcanine')

def load_effective_stats():
 sv=load('pokemon_base_stats_sv.json')
 common=load('pokemon_base_stats_swsh.json')
 ids=set(load('learnsets_sv.json')['pokemon'])
 merged={r['pokemon_id']:r for r in common if r['pokemon_id'] in ids}
 merged.update({r['pokemon_id']:r for r in sv})
 return list(merged.values())

class Batch14Tests(unittest.TestCase):
 def test_species_and_learnset_presence(self):
  s={x['pokemon_id'] for x in load_effective_stats()};a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon']
  for k in KEYS:
   with self.subTest(pokemon=k):
    self.assertIn(k,s);self.assertIn(k,a);self.assertIn(k,l);self.assertTrue(l[k]['moves'])
 def test_generation_specific_abilities(self):
  a=load('abilities_registry_sv.json')['pokemon'];self.assertEqual(a['gengar']['normal'],['Cursed Body']);self.assertEqual(a['vigoroth']['normal'],['Vital Spirit']);self.assertEqual(a['slaking']['normal'],['Truant'])
 def test_special_evolution_moves(self):
  l=load('learnsets_sv.json')['pokemon']
  for name,move in (('haunter','Shadow Punch'),('dugtrio','Sand Tomb'),('persian','Power Gem'),('arcanine','Extreme Speed')):
   self.assertTrue(any(x.get('level') == 0 and x['method'] == 'level' for x in l[name]['moves'][move]))
 def test_acquisition_family_coverage(self):
  j=load('journey_pokemon.json')
  for k in ('gengar','raichu','slaking','dugtrio','persian','arcanine'):
   r=next(x for x in j[209:] if x['pokemon'].lower()==k);self.assertFalse(r['primary_acquisition']['traversal_verified'])
 def test_galar_record_count(self):
  j=load('journey_pokemon.json');self.assertEqual(sum('Sword' in str(x.get('Game','')) or 'Shield' in str(x.get('Game','')) for x in j),209)
 def test_move_registry_validation(self):
  m={x['Move'] for x in load('moves.json')};l=load('learnsets_sv.json')['pokemon']
  for k in KEYS:assert_move_registry_or_blocked_dlc(self, l[k]['moves'], m)
if __name__=='__main__':unittest.main()
