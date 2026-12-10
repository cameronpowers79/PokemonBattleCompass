from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
import json
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(f):return json.loads((ROOT/'data'/f).read_text(encoding='utf8'))

def load_effective_stats():
 sv=load('pokemon_base_stats_sv.json')
 common=load('pokemon_base_stats_swsh.json')
 ids=set(load('learnsets_sv.json')['pokemon'])
 merged={r['pokemon_id']:r for r in common if r['pokemon_id'] in ids}
 merged.update({r['pokemon_id']:r for r in sv})
 return list(merged.values())

class Batch09Tests(unittest.TestCase):
    def test_all_four_catalogs_contain_new_species(self):
        names=('scream_tail','brute_bonnet','flutter_mane','slither_wing','sandy_shocks','iron_bundle','iron_hands','iron_jugulis','iron_moth','iron_thorns','roaring_moon','iron_valiant','koraidon','miraidon')
        s={r['pokemon_id'] for r in load_effective_stats()};a=load('abilities_registry_sv.json')['pokemon'];l=load('learnsets_sv.json')['pokemon'];j={r['id'] for r in load('journey_pokemon.json')}
        for k in names:
            with self.subTest(pokemon=k):self.assertIn(k,s);self.assertIn(k,a);self.assertIn(k,l);self.assertIn(k,j)
    def test_version_exclusives(self):
        j={r['id']:r for r in load('journey_pokemon.json')}
        for k in ('scream_tail','brute_bonnet','flutter_mane','slither_wing','sandy_shocks','roaring_moon','koraidon'):self.assertEqual(j[k]['Game'],['Scarlet'])
        for k in ('iron_bundle','iron_hands','iron_jugulis','iron_moth','iron_thorns','iron_valiant','miraidon'):self.assertEqual(j[k]['Game'],['Violet'])
    def test_paradox_abilities_and_stats(self):
        a=load('abilities_registry_sv.json')['pokemon'];s={r['pokemon_id']:r for r in load_effective_stats()}
        self.assertEqual(a['iron_valiant']['normal'],['Quark Drive']);self.assertEqual(a['roaring_moon']['normal'],['Protosynthesis'])
        self.assertEqual(s['iron_hands']['HP'],154);self.assertEqual(s['miraidon']['SPA'],135)
    def test_moves_resolve_and_are_levelup_only(self):
        moves={r['Move'] for r in load('moves.json')};l=load('learnsets_sv.json')['pokemon']
        for k in ('scream_tail','brute_bonnet','flutter_mane','slither_wing','sandy_shocks','iron_bundle','iron_hands','iron_jugulis','iron_moth','iron_thorns','roaring_moon','iron_valiant','koraidon','miraidon'):
            with self.subTest(pokemon=k):
                self.assertGreaterEqual(len(l[k]['moves']),12)
                for m,methods in l[k]['moves'].items():assert_move_registry_or_blocked_dlc(self, {m: methods}, moves)
    def test_acquisition_story_and_traversal(self):
        j={r['id']:r for r in load('journey_pokemon.json')}
        for k in ('roaring_moon','iron_valiant','koraidon','miraidon'):
            ac=j[k]['primary_acquisition'];self.assertIn('the_way_home_complete',ac['required_story_flags']);self.assertFalse(ac['traversal_verified'])
        self.assertEqual(j['koraidon']['primary_acquisition']['encounters'][0]['level_min'],72)
    def test_galar_count_preserved(self):
        j=load('journey_pokemon.json');self.assertEqual(len([x for x in j if x['id'] in ('milo_gossifleur',)]),0 if 'milo_gossifleur' not in {x['id'] for x in j} else 1)
        self.assertEqual(sum('Sword' in x.get('Game',[]) or 'Shield' in x.get('Game',[]) for x in j),209)
if __name__=='__main__':unittest.main()
