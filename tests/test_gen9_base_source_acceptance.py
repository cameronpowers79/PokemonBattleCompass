"""Project-owner PokéAPI acceptance does not override acquisition-method exclusions."""
import json
import unittest
from pathlib import Path
from tools.audit_gen9_base_learnsets import run_audit

ROOT = Path(__file__).resolve().parents[1]

class Gen9SourceAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.learnsets = json.loads((ROOT/'data/learnsets_sv.json').read_text(encoding='utf-8'))
        cls.tracker = json.loads((ROOT/'data/gen9_learnset_verification.json').read_text(encoding='utf-8'))

    def test_accepted_snapshot_and_414_ready_records(self):
        self.assertEqual(self.learnsets['validation_status'], 'BASE_GAME_SOURCE_ACCEPTED_PENDING_INTEGRATION')
        self.assertEqual(self.tracker['source_sha256'], self.learnsets['source_sha256'])
        self.assertEqual(len(self.tracker['pokemon']), 414)
        self.assertEqual(set(self.tracker['pokemon']), set(self.learnsets['pokemon']))
        self.assertTrue(all(row['ready_for_recommendations'] for row in self.tracker['pokemon'].values()))
        self.assertEqual(run_audit(ROOT)['issues'], [])

    def test_method_exclusions_remain_even_when_ready(self):
        for mon in self.learnsets['pokemon'].values():
            for methods in mon['moves'].values():
                for method in methods:
                    if method['method'] == 'egg' or method['availability'].startswith('dlc_'):
                        self.assertIs(method['supported_for_strategy'], False)
                        self.assertIs(method['supported_for_validation'], False)

if __name__ == '__main__': unittest.main()
