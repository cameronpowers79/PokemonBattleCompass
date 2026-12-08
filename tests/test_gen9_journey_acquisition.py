import json
import unittest
from pathlib import Path
from engine.gen9_acquisition import (
    TRAVERSAL_ABILITIES, TRAVERSAL_CAUTION, validate_traversal,
    traversal_notice, catch_penalty_notice, validate_sv_journey_record,
)

ROOT = Path(__file__).resolve().parents[1]

class Gen9AcquisitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ROOT / "data/journey_pokemon.json").read_text(encoding="utf8"))
        cls.sv = [x for x in cls.rows if x.get("Game") in (["Scarlet", "Violet"], ["Scarlet"], ["Violet"])]

    def test_galar_rows_unchanged_count(self):
        self.assertEqual(len(self.rows)-len(self.sv),209)
    def test_first_batch_has_eight_targets(self):
        self.assertGreaterEqual(len(self.sv),8)
        self.assertTrue({"Meowscarada", "Skeledirge", "Quaquaval", "Pawmot", "Garganacl", "Armarouge", "Ceruledge", "Clodsire"}.issubset({r["pokemon"] for r in self.sv}))
    def test_all_sv_records_validate(self):
        for r in self.sv:
            with self.subTest(r=r["id"]):validate_sv_journey_record(r)
    def test_unknown_traversal_caution(self):
        self.assertEqual(traversal_notice({"traversal_verified":False,"required_traversal":[]},set()), TRAVERSAL_CAUTION)
    def test_all_titans_suppress_unknown_caution(self):
        self.assertIsNone(traversal_notice({"traversal_verified":False,"required_traversal":[]},set(TRAVERSAL_ABILITIES)))
    def test_verified_accessible(self):
        self.assertIsNone(traversal_notice({"traversal_verified":True,"required_traversal":[]},set()))
    def test_verified_requirement_and_unlock(self):
        a={"traversal_verified":True,"required_traversal":["swim"]}
        self.assertIn("swim",traversal_notice(a,set()))
        self.assertIsNone(traversal_notice(a,{"swim"}))
    def test_invalid_state_rejected(self):
        with self.assertRaises(ValueError):validate_traversal({"traversal_verified":False,"required_traversal":["climb"]})
    def test_penalty_does_not_block_catching(self):
        self.assertFalse(catch_penalty_notice(20,0))
        self.assertTrue(catch_penalty_notice(21,0))
        self.assertFalse(catch_penalty_notice(100,8))
    def test_starter_choice_variants(self):
        starters=[r for r in self.sv if r["primary_acquisition"]["method"]=="starter_choice"]
        self.assertEqual(len(starters),3)
    def test_charcadet_version_armor(self):
        a=next(r for r in self.sv if r["id"]=="armarouge")
        c=next(r for r in self.sv if r["id"]=="ceruledge")
        self.assertEqual(a["Game"],["Scarlet"])
        self.assertEqual(c["Game"],["Violet"])
        self.assertEqual(a["required_items"],["Auspicious Armor"])
        self.assertEqual(c["required_items"],["Malicious Armor"])
if __name__=="__main__":unittest.main()
