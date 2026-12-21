"""Acquisition catalog, map integration, and version/access boundaries."""
import hashlib
import json
import unittest
from pathlib import Path

from engine.gen9_acquisition import validate_sv_journey_record
from engine.paldea_locations import paldea_locations
from engine.paldea_objectives import ObjectiveCatalog, serebii_locations_url
from engine.paldea_readiness import Progress, assess

DATA = Path(__file__).resolve().parents[1] / "data"


class Phase4CAcquisitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((DATA / "journey_pokemon.json").read_text(encoding="utf8"))
        cls.sv = [r for r in cls.rows if isinstance(r["Game"], list)]
        cls.catalogs = {g: ObjectiveCatalog(g) for g in ("Scarlet", "Violet")}

    def test_galar_records_preserved(self):
        galar = [r for r in self.rows if not isinstance(r["Game"], list)]
        self.assertEqual(len(galar), 209)
        canonical = json.dumps(galar, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        # Snapshot of the pre-4C Galar rows, rather than of the entire shared file.
        self.assertEqual(hashlib.sha256(canonical.encode()).hexdigest(),
                         "1a8ac7a3232d5a5fea214f5166fe45b0658b8577612ae1b297db7b525aac3ba4")

    def test_all_acquisition_sources_and_versioned_previews(self):
        self.assertGreaterEqual(len(self.sv), 214)
        for row in self.sv:
            with self.subTest(id=row["id"]):
                validate_sv_journey_record(row)
                sources = [row["primary_acquisition"], *row.get("alternate_acquisitions", [])]
                self.assertIn(len(sources), (1, 2))
                self.assertEqual(row["locations_url"], serebii_locations_url(row["acquire_as"]))
                for source in sources:
                    self.assertTrue(source["encounters"])
                    self.assertTrue(all(e["level_min"] is not None for e in source["encounters"]))
                    self.assertTrue(all(paldea_locations().require(i).point is not None
                                        for i in source["map_locations"]))
                for game, catalog in self.catalogs.items():
                    objective = catalog.preview(row["id"])
                    if game not in row["Game"]:
                        self.assertIsNone(objective)
                    else:
                        self.assertFalse(objective.missing)
                        self.assertEqual(len(objective.markers), len(sources))
                        self.assertEqual(len(set(m.point for m in objective.markers)), len(sources))
                        self.assertTrue(all(m.encounter_levels is not None for m in objective.markers))

    def test_early_routes_and_later_fixed_spawn(self):
        catalog = self.catalogs["Violet"]
        for id_, locations in {
            "pawmot": ("poco_path", "south_province_area_one"),
            "garchomp": ("west_province_area_one", "alfornada_cavern"),
            "dreepy_sv": ("south_province_area_five", "south_province_area_four"),
            "bagon_sv": ("west_province_area_one", "south_province_area_five"),
            "glimmora": ("east_province_area_three", "west_province_area_two"),
            "baxcalibur": ("east_province_area_three", "glaseado_mountain"),
        }.items():
            with self.subTest(id=id_):
                self.assertEqual(tuple(m.location_id for m in catalog.preview(id_).markers), locations)
        fixed = catalog.preview("baxcalibur").markers[1]
        self.assertEqual((fixed.method, fixed.precision, fixed.encounter_levels),
                         ("fixed_spawn", "region", (25, 40)))

    def test_fixed_precision_and_regional_sources(self):
        c = self.catalogs["Violet"]
        a, b = c.preview("farigiraf").markers
        self.assertEqual((a.precision, b.precision), ("region", "exact"))
        self.assertEqual(b.encounter_levels, (25, 25))
        for id_, level in (("pachirisu_sv", 5), ("gholdengo", 5)):
            m = c.preview(id_).markers[0]
            self.assertEqual(m.encounter_levels, (level, level))
            self.assertEqual(m.precision, "region")
            self.assertIn("not its exact position", m.detail)
        m = c.preview("finneon_sv").markers[0]
        self.assertEqual((m.location_id, m.precision), ("west_paldean_sea", "region"))

    def test_version_specific_titan_and_story_access(self):
        for game, id_ in (("Scarlet", "great_tusk"), ("Violet", "iron_treads")):
            a, b = self.catalogs[game].preview(id_).markers
            self.assertEqual((a.location_id, a.encounter_levels), ("asado_desert", (45, 45)))
            self.assertEqual(assess(a, Progress()).access, "unavailable")
            self.assertEqual(assess(a, Progress(frozenset({"quaking_earth"}))).access, "unverified")
            self.assertEqual(b.requirements.story_flags, ("the_way_home_complete",))
            self.assertEqual(assess(b, Progress()).access, "unavailable")
        for m in self.catalogs["Violet"].preview("orthworm").markers:
            self.assertEqual(m.requirements.story_flags, ("titan-steel",))
            self.assertEqual(assess(m, Progress()).access, "unavailable")

    def test_form_specific_sources(self):
        c = self.catalogs["Violet"]
        green = c.preview("squawkabilly-green").markers[0]
        self.assertEqual((green.location_id, green.encounter_levels), ("cabo_poco", (2, 2)))
        for color in ("green", "blue", "yellow", "white"):
            for m in c.preview("squawkabilly-" + color).markers:
                self.assertIn(color.title() + " Plumage", m.detail)
        self.assertIsNone(c.preview("tauros_paldea_blaze"))
        self.assertIn("Aqua Breed", c.preview("tauros_paldea_aqua").markers[0].detail)


if __name__ == "__main__":
    unittest.main()
