"""Regression checks for complete imported SV learnsets and DLC method policy."""
import json
from pathlib import Path
import unittest
from engine.gen9_data import Gen9DataError, load_sv_catalogs, validate_sv_catalogs

ROOT = Path(__file__).resolve().parents[1]

class PopulatedLearnsetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ROOT / 'data'
        cls.dataset = json.loads((cls.data / 'learnsets_sv.json').read_text(encoding='utf-8'))
        cls.moves = json.loads((cls.data / 'moves.json').read_text(encoding='utf-8'))

    def test_complete_dataset_loads_with_modeled_move_registry(self):
        catalogs = load_sv_catalogs(self.data, known_moves={r['Move'] for r in self.moves})
        self.assertEqual(len(catalogs['learnsets']['pokemon']), 414)

    def test_form_change_and_zero_level_preserved(self):
        mons = self.dataset['pokemon']
        self.assertTrue(any(e['method'] == 'form_change'
                            for e in mons['rotom-wash']['moves']['Hydro Pump']))
        self.assertTrue(any(e['method'] == 'level' and e['level'] == 0
                            for e in mons['dragapult']['moves']['Dragon Darts']))

    def test_dlc_tm_acquisition_ineligible_but_base_routes_preserved(self):
        for species, mon in self.dataset['pokemon'].items():
            for move, methods in mon['moves'].items():
                for method in methods:
                    if method['method'] == 'tm' and int(method['item'][2:]) >= 172:
                        self.assertFalse(method['supported_for_strategy'], (species, move))
                        self.assertFalse(method['supported_for_validation'], (species, move))
        abomasnow = self.dataset['pokemon']['abomasnow']['moves']
        self.assertTrue(any(e['supported_for_strategy'] for e in abomasnow['Ice Punch']))

    def test_egg_routes_ineligible(self):
        for species, mon in self.dataset['pokemon'].items():
            for move, methods in mon['moves'].items():
                for method in methods:
                    if method['method'] == 'egg':
                        self.assertFalse(method['supported_for_validation'], (species, move))
                        self.assertFalse(method['supported_for_strategy'], (species, move))

    def test_unknown_base_move_still_fails(self):
        from copy import deepcopy
        stats = [{'pokemon_id': 'toy', **{v: 50 for v in ('HP','ATK','DEF','SPA','SPD','SPE')}}]
        abilities = {'schema_version':1,'game':'Scarlet/Violet','pokemon':{'toy':{'normal':['Static'],'hidden':None}}}
        learnsets = {'schema_version':1,'game':'Scarlet/Violet','pokemon':{'toy':{'moves':{'Imaginary Attack':[{'method':'level','level':1,'availability':'base_game','supported_for_validation':True,'supported_for_strategy':True}]}}}}
        with self.assertRaises(Gen9DataError):
            validate_sv_catalogs(stats,learnsets,abilities,known_moves={'Tackle'})

    def test_unknown_dlc_move_must_be_ineligible(self):
        stats = [{'pokemon_id': 'toy', **{v: 50 for v in ('HP','ATK','DEF','SPA','SPD','SPE')}}]
        abilities = {'schema_version':1,'game':'Scarlet/Violet','pokemon':{'toy':{'normal':['Static'],'hidden':None}}}
        method={'method':'tm','item':'TM227','availability':'dlc_indigo_disk','supported_for_validation':False,'supported_for_strategy':False}
        learnsets = {'schema_version':1,'game':'Scarlet/Violet','pokemon':{'toy':{'moves':{'Alluring Voice':[method]}}}}
        validate_sv_catalogs(stats,learnsets,abilities,known_moves={'Tackle'})
        method['supported_for_strategy'] = True
        with self.assertRaises(Gen9DataError):
            validate_sv_catalogs(stats,learnsets,abilities,known_moves={'Tackle'})

if __name__=='__main__': unittest.main()
