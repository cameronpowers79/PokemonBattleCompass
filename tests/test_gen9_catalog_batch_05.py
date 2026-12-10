from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
"""Batch 05: Wattrel, Maschiff, Shroodle families in launch-era SV."""
import json
import unittest
from pathlib import Path
from engine.gen9_data import load_sv_catalogs
from engine.gen9_acquisition import validate_sv_journey_record

D=Path(__file__).resolve().parents[1]/'data'
IDS={'wattrel','kilowattrel','maschiff','mabosstiff','shroodle','grafaiai'}

class Gen9Batch05Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.moves={r['Move'] for r in json.loads((D/'moves.json').read_text(encoding='utf8'))}
        cls.catalogs=load_sv_catalogs(D,known_moves=cls.moves)
        cls.journey={r['id']:r for r in json.loads((D/'journey_pokemon.json').read_text(encoding='utf8'))}
    def test_new_species_have_stats_abilities_and_learnsets(self):
        self.assertTrue(IDS.issubset({r['pokemon_id'] for r in self.catalogs['base_stats']}))
        self.assertTrue(all(self.catalogs['learnsets']['pokemon'][k]['moves'] for k in IDS))
        self.assertTrue(IDS.issubset(self.catalogs['abilities']['pokemon']))
    def test_stats_of_evolved_species(self):
        stats={r['pokemon_id']:r for r in self.catalogs['base_stats']}
        self.assertEqual((stats['kilowattrel']['SPA'],stats['kilowattrel']['SPE']),(105,125))
        self.assertEqual(stats['mabosstiff']['ATK'],120)
        self.assertEqual(stats['grafaiai']['SPE'],110)
    def test_relevant_abilities(self):
        a=self.catalogs['abilities']['pokemon']
        self.assertEqual(a['kilowattrel']['hidden'],'Competitive')
        self.assertIn('Guard Dog',a['mabosstiff']['normal'])
        self.assertEqual(a['shroodle']['normal'],['Unburden','Pickpocket'])
        self.assertEqual(a['grafaiai']['hidden'],'Prankster')
    def test_evolution_moves(self):
        l=self.catalogs['learnsets']['pokemon']
        for species,move in [('kilowattrel','Electro Ball'),('mabosstiff','Comeuppance'),('grafaiai','Doodle')]:
            self.assertTrue(any(x.get('level') == 0 and x['method'] == 'level' for x in l[species]['moves'][move]))
    def test_no_egg_or_dlc_tms(self):
        for species in IDS:
            for methods in self.catalogs['learnsets']['pokemon'][species]['moves'].values():
                for row in methods:
                    assert_acquisition_policy(self, {'_': [row]})
                    if row['method']=='tm': assert_acquisition_policy(self, {'_': [row]})
    def test_journey_evolutions_and_verified_encounter_ranges(self):
        expected=[('kilowattrel','Wattrel',25,14,20),('mabosstiff','Maschiff',30,10,14),('grafaiai','Shroodle',28,5,8)]
        for key,starter,level,lo,hi in expected:
            rec=self.journey[key]
            validate_sv_journey_record(rec)
            self.assertEqual(rec['acquire_as'],starter)
            self.assertEqual(rec['evolution_steps'][0]['level'],level)
            self.assertEqual((rec['primary_acquisition']['encounters'][0]['level_min'],rec['primary_acquisition']['encounters'][0]['level_max']),(lo,hi))
            self.assertFalse(rec['primary_acquisition']['traversal_verified'])
    def test_existing_galar_count_unchanged(self):
        j=json.loads((D/'journey_pokemon.json').read_text(encoding='utf8'))
        self.assertEqual(sum(r.get('Game') not in (['Scarlet','Violet'],['Scarlet'],['Violet']) for r in j),209)

if __name__=='__main__':unittest.main()
