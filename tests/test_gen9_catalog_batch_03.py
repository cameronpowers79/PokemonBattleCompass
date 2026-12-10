from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
"""Batch 03: Fidough and Smoliv families, SV base-game move restrictions."""
import json
import unittest
from pathlib import Path
from engine.gen9_data import load_sv_catalogs
from engine.gen9_acquisition import validate_sv_journey_record
ROOT=Path(__file__).resolve().parents[1]/'data'
NEW={'fidough','dachsbun','smoliv','dolliv','arboliva'}
class Gen9Batch03Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  moves={x['Move'] for x in json.loads((ROOT/'moves.json').read_text(encoding='utf-8'))}
  cls.catalogs=load_sv_catalogs(ROOT,known_moves=moves)
  cls.journey={r['id']:r for r in json.loads((ROOT/'journey_pokemon.json').read_text(encoding='utf-8'))}
 def test_five_new_species_all_have_data(self):
  s={r['pokemon_id'] for r in self.catalogs['base_stats']}
  self.assertTrue(NEW.issubset(s))
  self.assertTrue(all(self.catalogs['learnsets']['pokemon'][x]['moves'] for x in NEW))
 def test_base_stats_and_abilities(self):
  s={r['pokemon_id']:r for r in self.catalogs['base_stats']}
  self.assertEqual((s['dachsbun']['DEF'],s['arboliva']['SPA']),(115,125))
  a=self.catalogs['abilities']['pokemon']
  self.assertEqual(a['dachsbun']['normal'],['Well-Baked Body'])
  self.assertEqual(a['arboliva']['normal'],['Seed Sower'])
 def test_level_and_tm_examples(self):
  l=self.catalogs['learnsets']['pokemon']
  self.assertTrue(any(m['level']==18 for m in l['fidough']['moves']['Play Rough'] if m['method']=='level'))
  self.assertTrue(any(m['item']=='TM089' for m in l['dachsbun']['moves']['Body Press'] if m['method']=='tm'))
  self.assertTrue(any(m['item']=='TM074' for m in l['arboliva']['moves']['Reflect'] if m['method']=='tm'))
 def test_launch_tms_and_no_egg_moves(self):
  for x in NEW:
   for rows in self.catalogs['learnsets']['pokemon'][x]['moves'].values():
    for row in rows:
     assert_acquisition_policy(self, {'_': [row]})
     if row['method']=='tm': assert_acquisition_policy(self, {'_': [row]})
 def test_journey_family_plan_locations_and_unverified(self):
  for key,base,area in [('dachsbun','Fidough','South Province (Area One)'),('arboliva','Smoliv','South Province (Area Two)')]:
   rec=self.journey[key]
   self.assertEqual(rec['acquire_as'],base)
   self.assertEqual(rec['primary_acquisition']['location'],area)
   self.assertIs(rec['primary_acquisition']['traversal_verified'],False)
   validate_sv_journey_record(rec)
 def test_preserve_209_galar_records(self):
  rows=json.loads((ROOT/'journey_pokemon.json').read_text(encoding='utf-8'))
  self.assertEqual(sum(not (r.get('Game') in (['Scarlet','Violet'],['Scarlet'],['Violet'])) for r in rows),209)
if __name__=='__main__':unittest.main()
