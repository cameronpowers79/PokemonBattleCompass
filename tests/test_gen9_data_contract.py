"""Base Scarlet/Violet reference schema tests; no production catalog yet."""
import json
import tempfile
import unittest
from pathlib import Path

from engine.gen9_data import Gen9DataError, load_sv_catalogs, validate_sv_catalogs


def sample():
    stats = [{'pokemon_id': 'wooper-paldea', 'HP': 55, 'ATK': 45, 'DEF': 45,
              'SPA': 25, 'SPD': 25, 'SPE': 15}]
    learnsets = {'schema_version': 1, 'game': 'Scarlet/Violet', 'pokemon': {
        'wooper-paldea': {'name': 'Paldean Wooper', 'gender': None, 'moves': {
            'Tackle': [{'method': 'level', 'level': 1, 'availability': 'base_game',
                        'supported_for_validation': True, 'supported_for_strategy': True}],
            'Counter': [{'method': 'egg', 'availability': 'excluded_egg_move',
                         'supported_for_validation': False, 'supported_for_strategy': False}],
        }}
    }}
    abilities = {'schema_version': 1, 'game': 'Scarlet/Violet', 'pokemon': {
        'wooper-paldea': {'normal': ['Poison Point', 'Water Absorb'], 'hidden': 'Unaware'}
    }}
    return stats, learnsets, abilities


class TestGen9Contract(unittest.TestCase):
    def test_valid(self):
        a, b, c = sample()
        self.assertEqual(validate_sv_catalogs(a, b, c, known_moves={'Tackle', 'Counter'})['forms'], 1)

    def test_missing_form(self):
        a, b, c = sample()
        del b['pokemon']['wooper-paldea']
        with self.assertRaisesRegex(Gen9DataError, 'form IDs differ'):
            validate_sv_catalogs(a, b, c)

    def test_bad_stat(self):
        a, b, c = sample()
        a[0]['ATK'] = 0
        with self.assertRaisesRegex(Gen9DataError, 'invalid ATK'):
            validate_sv_catalogs(a, b, c)

    def test_unknown_move(self):
        a, b, c = sample()
        with self.assertRaisesRegex(Gen9DataError, 'unknown move'):
            validate_sv_catalogs(a, b, c, known_moves={'Tackle'})

    def test_egg_policy(self):
        a, b, c = sample()
        b['pokemon']['wooper-paldea']['moves']['Counter'][0]['supported_for_strategy'] = True
        with self.assertRaisesRegex(Gen9DataError, 'egg methods excluded'):
            validate_sv_catalogs(a, b, c)

    def test_missing_file_never_falls_back_to_galar(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(Gen9DataError, 'not available'):
                load_sv_catalogs(folder)

    def test_load_round_trip(self):
        a, b, c = sample()
        with tempfile.TemporaryDirectory() as folder:
            for name, payload in [('pokemon_base_stats_sv.json', a),
                                  ('learnsets_sv.json', b),
                                  ('abilities_registry_sv.json', c)]:
                (Path(folder) / name).write_text(json.dumps(payload), encoding='utf-8')
            rows = load_sv_catalogs(folder, known_moves={'Tackle', 'Counter'})
            self.assertEqual(rows['base_stats'][0]['pokemon_id'], 'wooper-paldea')


if __name__ == '__main__':
    unittest.main()
