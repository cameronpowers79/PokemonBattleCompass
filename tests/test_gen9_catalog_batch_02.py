"""Batch 02 data checks: early Paldea families, gender variants, and journey coverage."""
import json
import unittest
from pathlib import Path
from engine.gen9_data import load_sv_catalogs
from engine.gen9_acquisition import validate_sv_journey_record
ROOT=Path(__file__).resolve().parents[1]/'data'
NEW={'lechonk','oinkologne-male','oinkologne-female','tarountula','spidops','nymble','lokix'}

class Gen9Batch02Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        moves={x['Move'] for x in json.loads((ROOT/'moves.json').read_text(encoding='utf-8'))}
        cls.catalogs=load_sv_catalogs(ROOT,known_moves=moves)
        cls.journey=json.loads((ROOT/'journey_pokemon.json').read_text(encoding='utf-8'))
    def test_species_forms_present(self):
        self.assertTrue(NEW.issubset({x['pokemon_id'] for x in self.catalogs['base_stats']}))
    def test_oinkologne_gender_stat_differences(self):
        stats={x['pokemon_id']:x for x in self.catalogs['base_stats']}
        self.assertEqual(stats['oinkologne-male']['ATK'],100)
        self.assertEqual(stats['oinkologne-female']['ATK'],90)
        self.assertEqual(stats['oinkologne-female']['SPD'],90)
    def test_gender_abilities(self):
        a=self.catalogs['abilities']['pokemon']
        self.assertIn('Lingering Aroma',a['oinkologne-male']['normal'])
        self.assertIn('Aroma Veil',a['oinkologne-female']['normal'])
    def test_verified_levelup_and_evolution_moves(self):
        l=self.catalogs['learnsets']['pokemon']
        self.assertIn({'method':'evolution','availability':'base_game','supported_for_validation':True,'supported_for_strategy':True},l['lokix']['moves']['Lunge'])
        self.assertIn('Silk Trap',l['spidops']['moves'])
        self.assertTrue(all(l[s]['moves'] for s in NEW))
    def test_only_launch_tms_and_no_egg_recommendations(self):
        for key in NEW:
            for records in self.catalogs['learnsets']['pokemon'][key]['moves'].values():
                for r in records:
                    if r['method']=='tm': self.assertLessEqual(int(r['item'][2:]),171)
                    self.assertNotEqual(r['method'],'egg')
    def test_three_new_journey_families(self):
        rows={r['id']:r for r in self.journey}
        for id in ('oinkologne','spidops','lokix'):
            self.assertIn(id,rows)
            self.assertEqual(rows[id]['primary_acquisition']['traversal_verified'],False)
            validate_sv_journey_record(rows[id])
    def test_galar_records_preserved(self):
        self.assertEqual(sum(not (r.get('Game') in (['Scarlet','Violet'],['Scarlet'],['Violet'])) for r in self.journey),209)

if __name__=='__main__': unittest.main()
