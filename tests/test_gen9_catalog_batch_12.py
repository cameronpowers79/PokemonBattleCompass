from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def load(n): return json.loads((R/'data'/n).read_text())
KEYS=('combee','vespiquen','rookidee','corvisquire','corviknight','happiny','chansey','blissey','surskit','masquerain')

def load_effective_stats():
 sv=load('pokemon_base_stats_sv.json')
 common=load('pokemon_base_stats_swsh.json')
 ids=set(load('learnsets_sv.json')['pokemon'])
 merged={r['pokemon_id']:r for r in common if r['pokemon_id'] in ids}
 merged.update({r['pokemon_id']:r for r in sv})
 return list(merged.values())

class Batch12Tests(unittest.TestCase):
 def test_species_across_catalogs(self):
  s={x['pokemon_id'] for x in load_effective_stats()};a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon']
  for key in KEYS:
   with self.subTest(key=key):
    self.assertIn(key,s);self.assertIn(key,a);self.assertIn(key,l);self.assertTrue(l[key]['moves'])
 def test_evolution_moves(self):
  l=load('learnsets_sv.json')['pokemon'];self.assertTrue(any(x.get('level') == 0 and x['method'] == 'level' for x in l['corviknight']['moves']['Steel Wing']));self.assertTrue(any(x.get('level') == 0 and x['method'] == 'level' for x in l['vespiquen']['moves']['Slash']))
 def test_female_evolution(self):
  j=load('journey_pokemon.json');r=next(x for x in j if x['id']=='vespiquen_sv');self.assertIn('female only',r['evolution_summary'])
 def test_encounters_and_legacy(self):
  j=load('journey_pokemon.json');self.assertTrue(any(x['id']=='masquerain' for x in j));self.assertEqual(sum('Sword' in x.get('Game',[]) or 'Shield' in x.get('Game',[]) for x in j),209)
 def test_ability_differences(self):
  a=load('abilities_registry_sv.json')['pokemon'];self.assertEqual(a['happiny']['hidden'],'Friend Guard');self.assertEqual(a['chansey']['hidden'],'Healer');self.assertEqual(a['corviknight']['hidden'],'Mirror Armor')
 def test_not_recommendation_ready_without_tm(self):
  l=load('learnsets_sv.json')['pokemon'];t=load('gen9_learnset_verification.json')['pokemon']
  for k in KEYS:
   assert_acquisition_policy(self, l[k]['moves']);assert_verification_accepted(self,t,k)
if __name__=='__main__':unittest.main()
