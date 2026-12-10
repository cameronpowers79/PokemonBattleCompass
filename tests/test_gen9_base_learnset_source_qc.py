"""Checks import fidelity and conservative base-game move eligibility rules."""
import unittest
from pathlib import Path
from tools.audit_gen9_base_learnsets import run_audit

ROOT = Path(__file__).resolve().parents[1]

class Gen9BaseLearnsetSourceQC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = run_audit(ROOT)

    def test_exact_csv_snapshot_and_population(self):
        self.assertEqual(self.result['population'],414)
        self.assertTrue(all(self.result['csv_hash_validity'].values()))
        self.assertEqual(self.result['issues'],[])

    def test_egg_and_dlc_methods_excluded(self):
        self.assertGreater(self.result['egg_only_pairs'],0)
        self.assertGreater(self.result['dlc_only_pairs'],0)
        self.assertEqual(self.result['verified_ready_forms'],414)

    def test_special_acquisition_methods_preserved(self):
        self.assertGreater(self.result['level_zero_records'],0)
        self.assertGreater(self.result['reminder_records'],0)
        self.assertEqual(self.result['form_change_records'],6)
