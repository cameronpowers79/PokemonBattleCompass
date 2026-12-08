"""Tests for the read-only Paldea Pokédex reconciliation."""
import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'tools' / 'audit_paldea_coverage.py'
spec = importlib.util.spec_from_file_location('audit_paldea_coverage', SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class PaldeaCoverageAuditTests(unittest.TestCase):
    def test_canonical_roster_is_400_unique_species(self):
        with (ROOT/'data'/'paldea_base_400.csv').open(encoding='utf8') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),400)
        self.assertEqual(len({audit.norm(r['name']) for r in rows}),400)
        self.assertEqual(rows[0]['name'],'Sprigatito')
        self.assertEqual(rows[-1]['name'],'Miraidon')

    def test_audit_produces_reports_without_modifying_catalogs(self):
        originals = [ROOT/'data'/name for name in ('pokemon_base_stats_sv.json','abilities_registry_sv.json','learnsets_sv.json','journey_pokemon.json')]
        before = [x.read_bytes() for x in originals]
        with tempfile.TemporaryDirectory() as t:
            rows,counts,forms = audit.run(ROOT, Path(t), ROOT/'data'/'paldea_base_400.csv')
            self.assertEqual(len(rows),400)
            self.assertTrue((Path(t)/'paldea_coverage.csv').is_file())
            self.assertTrue((Path(t)/'paldea_missing_priority.csv').is_file())
            self.assertTrue((Path(t)/'PALDEA_COVERAGE_SUMMARY.md').is_file())
            self.assertTrue(any(r['species']=='Tandemaus' and r['stats_present'] for r in rows))
            self.assertTrue(any(r['species']=='Meowscarada' and r['stats_present'] for r in rows))
            self.assertTrue(any(r['species']=='Meowscarada' and r['journey_family_plan_present'] for r in rows))
        self.assertEqual(before,[x.read_bytes() for x in originals])

if __name__ == '__main__':unittest.main()
