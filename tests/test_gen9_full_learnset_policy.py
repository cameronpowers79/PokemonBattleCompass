"""Catalog-wide regression for PokéAPI population and owner-accepted base-game source policy."""
import json
import unittest
from pathlib import Path

from tests.gen9_learnset_test_helpers import (
    assert_acquisition_policy,
    assert_move_registry_or_blocked_dlc,
    assert_verification_accepted,
)

DATA = Path(__file__).resolve().parents[1] / 'data'


class Gen9FullLearnsetPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.learnsets = json.loads((DATA / 'learnsets_sv.json').read_text(encoding='utf-8'))['pokemon']
        cls.tracker = json.loads((DATA / 'gen9_learnset_verification.json').read_text(encoding='utf-8'))['pokemon']
        cls.moves = {x['Move'] for x in json.loads((DATA / 'moves.json').read_text(encoding='utf-8'))}

    def test_complete_population_accepts_source_without_unlocking_excluded_methods(self):
        self.assertEqual(len(self.learnsets), 414)
        self.assertEqual(set(self.learnsets), set(self.tracker))
        for pokemon, row in self.learnsets.items():
            with self.subTest(pokemon=pokemon):
                self.assertTrue(row['moves'])
                assert_verification_accepted(self, self.tracker, pokemon)
                assert_acquisition_policy(self, row['moves'])
                assert_move_registry_or_blocked_dlc(self, row['moves'], self.moves)


if __name__ == '__main__':
    unittest.main()
