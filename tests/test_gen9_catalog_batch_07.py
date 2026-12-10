from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
"""Batch 07: Paldea #0962–#0978, with Palafin Hero form."""
import json,unittest
from pathlib import Path
from engine.gen9_data import load_sv_catalogs
from engine.gen9_acquisition import validate_sv_journey_record
D=Path(__file__).resolve().parents[1]/'data'
IDS={'bombirdier','finizen','palafin','palafin-hero','varoom','revavroom','cyclizar','orthworm','glimmet','glimmora','greavard','houndstone','flamigo','cetoddle','cetitan','veluza','dondozo','tatsugiri'}
class Batch07(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.c=load_sv_catalogs(D,known_moves={r['Move'] for r in json.loads((D/'moves.json').read_text())})
  cls.j=json.loads((D/'journey_pokemon.json').read_text())
 def test_species_and_forms(self):
  self.assertTrue(IDS.issubset(set(self.c['abilities']['pokemon'])))
  self.assertTrue(all(self.c['learnsets']['pokemon'][k]['moves'] for k in IDS))
 def test_palafin_forms(self):
  d={r['pokemon_id']:r for r in self.c['base_stats']}
  self.assertEqual(d['palafin']['ATK'],70)
  self.assertEqual(d['palafin-hero']['ATK'],160)
  self.assertEqual(self.c['abilities']['pokemon']['palafin']['normal'],['Zero to Hero'])
 def test_signature_species(self):
  self.assertEqual(self.c['abilities']['pokemon']['glimmora']['normal'],['Toxic Debris'])
  self.assertEqual(self.c['abilities']['pokemon']['orthworm']['normal'],['Earth Eater'])
  self.assertEqual(self.c['abilities']['pokemon']['cetitan']['normal'][1],'Slush Rush')
 def test_journey(self):
  rows=[r for r in self.j if r.get('id') in {'bombirdier','palafin','revavroom','cyclizar','orthworm','glimmora','houndstone','flamigo','cetitan','veluza','dondozo','tatsugiri'}]
  self.assertEqual(len(rows),12)
  for r in rows:validate_sv_journey_record(r)
  evo=next(r for r in rows if r['id']=='palafin')['evolution_steps']
  self.assertEqual(evo[0]['method'],'union_circle_level')
  self.assertEqual(next(r for r in rows if r['id']=='cetitan')['required_items'],['Ice Stone'])
 def test_no_egg_or_dlc(self):
  for key in IDS:
   for methods in self.c['learnsets']['pokemon'][key]['moves'].values():
    for method in methods:
     assert_acquisition_policy(self, {'_': [method]})
     if method['method']=='tm': assert_acquisition_policy(self, {'_': [method]})
 def test_galar_preserved(self):
  self.assertEqual(sum(r.get('Game') not in (['Scarlet','Violet'],['Scarlet'],['Violet']) for r in self.j),209)
if __name__=='__main__': unittest.main()
