from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def load(n):return json.loads((R/'data'/n).read_text())
KEYS=('skwovet','greedent','sunkern','sunflora','kricketot','kricketune','scatterbug','spewpa','vivillon','mareep','flaaffy','ampharos','azurill','marill','azumarill')

def load_effective_stats():
 sv=load('pokemon_base_stats_sv.json')
 common=load('pokemon_base_stats_swsh.json')
 ids=set(load('learnsets_sv.json')['pokemon'])
 merged={r['pokemon_id']:r for r in common if r['pokemon_id'] in ids}
 merged.update({r['pokemon_id']:r for r in sv})
 return list(merged.values())

class Batch11Tests(unittest.TestCase):
 def test_all_species_in_three_catalogs(self):
  s={r['pokemon_id'] for r in load_effective_stats()};a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon']
  for key in KEYS:
   with self.subTest(key=key):
    self.assertIn(key,s);self.assertIn(key,a);self.assertIn(key,l);self.assertTrue(l[key]['moves'])
 def test_abilities_and_forms(self):
  a=load('abilities_registry_sv.json')['pokemon'];self.assertEqual(a['azumarill']['hidden'],'Sap Sipper');self.assertEqual(a['vivillon']['hidden'],'Friend Guard')
 def test_level_up_and_evolution(self):
  l=load('learnsets_sv.json')['pokemon'];self.assertIn('Quiver Dance',l['vivillon']['moves']);self.assertTrue(any(x.get('level') == 0 and x['method'] == 'level' for x in l['ampharos']['moves']['Thunder Punch']))
 def test_acquisition_and_galar_preservation(self):
  j=load('journey_pokemon.json');ids={r['id'] for r in j}
  for key in ('greedent_sv','sunflora','kricketune','vivillon','ampharos','azumarill'):self.assertIn(key,ids)
  self.assertEqual(sum('Sword' in r.get('Game',[]) or 'Shield' in r.get('Game',[]) for r in j),209)
 def test_catalog_grows(self):
  self.assertGreaterEqual(len(load_effective_stats()),137)
  self.assertGreaterEqual(len(load('journey_pokemon.json')),290)
if __name__=='__main__':unittest.main()
