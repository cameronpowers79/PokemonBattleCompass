import unittest,json
from pathlib import Path
from engine.base_stats_registry import base_stats_for_id
ROOT=Path(__file__).resolve().parents[1]
IDS=('eevee','vaporeon','jolteon','flareon','espeon','umbreon','leafeon','glaceon','sylveon','dunsparce','deerling','sawsbuck','girafarig','grimer','muk')
class Batch20Tests(unittest.TestCase):
 def test_all_stats_resolve(self):
  for pid in IDS:
   with self.subTest(pokemon=pid): self.assertIsNotNone(base_stats_for_id(pid,game='Violet'))
 def test_abilities_and_moves_exist(self):
  a=json.loads((ROOT/'data/abilities_registry_sv.json').read_text())['pokemon'];l=json.loads((ROOT/'data/learnsets_sv.json').read_text())['pokemon']
  for pid in IDS:
   with self.subTest(pokemon=pid):self.assertIn(pid,a);self.assertIn(pid,l);self.assertTrue(l[pid]['moves'])
 def test_shared_stats_not_duplicated(self):
  g={r['pokemon_id'] for r in json.loads((ROOT/'data/pokemon_base_stats_swsh.json').read_text())};s={r['pokemon_id'] for r in json.loads((ROOT/'data/pokemon_base_stats_sv.json').read_text())}
  for pid in IDS:
   if pid in g:self.assertNotIn(pid,s)
 def test_evolution_source_preserved(self):
  j=json.loads((ROOT/'data/journey_pokemon.json').read_text());p=next(x for x in j if x['id']=='eevee_sv');self.assertEqual(len(p['evolution_steps']),8)
 def test_traversal_unverified(self):
  j=json.loads((ROOT/'data/journey_pokemon.json').read_text())
  for p in j:
   if p['id'] in ('eevee_sv','sawsbuck_sv','muk_sv'):self.assertFalse(p['primary_acquisition']['traversal_verified'])
if __name__=='__main__':unittest.main()
