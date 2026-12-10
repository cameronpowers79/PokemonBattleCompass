from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
"""Batch 08 — new evolutions, ruins, pseudo-legendary, and version-exclusive Titan species."""
import json, unittest
from pathlib import Path
from engine.gen9_data import load_sv_catalogs
from engine.gen9_acquisition import validate_sv_journey_record
D=Path(__file__).resolve().parents[1]/'data'
IDS={'annihilape','farigiraf','dudunsparce','kingambit','great_tusk','iron_treads','frigibax','arctibax','baxcalibur','gimmighoul','gholdengo','wo-chien','chien-pao','ting-lu','chi-yu'}
class Batch08(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.data=load_sv_catalogs(D,known_moves={r['Move'] for r in json.loads((D/'moves.json').read_text())})
  cls.j=json.loads((D/'journey_pokemon.json').read_text())
 def test_new_species_present(self):
  self.assertTrue(IDS.issubset(self.data['abilities']['pokemon']))
  self.assertTrue(all(self.data['learnsets']['pokemon'][k]['moves'] for k in IDS))
 def test_key_stats_and_abilities(self):
  s={r['pokemon_id']:r for r in self.data['base_stats']}
  self.assertEqual(s['baxcalibur']['ATK'],145)
  self.assertEqual(s['gholdengo']['SPA'],133)
  self.assertEqual(self.data['abilities']['pokemon']['kingambit']['normal'][1],'Supreme Overlord')
  self.assertEqual(self.data['abilities']['pokemon']['iron_treads']['normal'],['Quark Drive'])
 def test_evolution_mechanics(self):
  r={x['id']:x for x in self.j}
  self.assertEqual(r['annihilape']['evolution_steps'][-1]['count'],20)
  self.assertEqual(r['baxcalibur']['evolution_steps'][-1]['level'],54)
  self.assertEqual(r['gholdengo']['evolution_steps'][0]['coins'],999)
  self.assertEqual(r['kingambit']['evolution_steps'][-1]['count'],3)
 def test_version_exclusivity(self):
  r={x['id']:x for x in self.j}
  self.assertEqual(r['great_tusk']['Game'],['Scarlet'])
  self.assertEqual(r['iron_treads']['Game'],['Violet'])
 def test_ruins_shrine_flags(self):
  r={x['id']:x for x in self.j}
  for k in ('wo-chien','chien-pao','ting-lu','chi-yu'):
   self.assertEqual(r[k]['required_badge'],8)
   self.assertEqual(len(r[k]['primary_acquisition']['required_story_flags']),1)
 def test_traversal_unverified(self):
  rows=[r for r in self.j if r['id'] in IDS]
  for r in rows:
   validate_sv_journey_record(r)
   self.assertFalse(r['primary_acquisition']['traversal_verified'])
 def test_galar_unchanged(self):
  self.assertEqual(sum(r.get('Game') not in (['Scarlet','Violet'],['Scarlet'],['Violet']) for r in self.j),209)
 def test_no_eggs_or_dlc_tms(self):
  for k in IDS:
   for methods in self.data['learnsets']['pokemon'][k]['moves'].values():
    for method in methods:
     assert_acquisition_policy(self, {'_': [method]})
     if method['method']=='tm': assert_acquisition_policy(self, {'_': [method]})
if __name__=='__main__':unittest.main()
