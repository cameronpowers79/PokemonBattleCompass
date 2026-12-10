from tests.gen9_learnset_test_helpers import assert_acquisition_policy, assert_move_registry_or_blocked_dlc, assert_level_zero_pending, assert_verification_accepted
"""Batch 06: National #0946–#0961, acquisition and launch-era moves."""
import json, unittest
from pathlib import Path
from engine.gen9_data import load_sv_catalogs
from engine.gen9_acquisition import validate_sv_journey_record
D=Path(__file__).resolve().parents[1]/"data"
IDS={"bramblin","brambleghast","toedscool","toedscruel","klawf","capsakid","scovillain","rellor","rabsca","flittle","espathra","tinkatink","tinkatuff","tinkaton","wiglett","wugtrio"}
class Batch06(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.catalog=load_sv_catalogs(D,known_moves={r["Move"] for r in json.loads((D/"moves.json").read_text())})
  cls.journey=json.loads((D/"journey_pokemon.json").read_text())
 def test_all_new_species(self):
  self.assertTrue(IDS.issubset(set(self.catalog["learnsets"]["pokemon"])))
  self.assertTrue(all(self.catalog["learnsets"]["pokemon"][k]["moves"] for k in IDS))
 def test_signatures_and_abilities(self):
  l=self.catalog["learnsets"]["pokemon"];a=self.catalog["abilities"]["pokemon"]
  for species,move in [("tinkaton","Gigaton Hammer"),("espathra","Lumina Crash"),("scovillain","Spicy Extract"),("rabsca","Revival Blessing")]:
   self.assertTrue(any(x.get('level') == 0 and x['method'] == 'level' for x in l[species]["moves"][move]))
  self.assertEqual(a["toedscool"]["normal"],["Mycelium Might"])
  self.assertEqual(a["espathra"]["hidden"],"Speed Boost")
 def test_base_stats(self):
  rows={r["pokemon_id"]:r for r in self.catalog["base_stats"]}
  self.assertEqual(rows["tinkaton"]["SPD"],105)
  self.assertEqual(rows["klawf"]["DEF"],115)
  self.assertEqual(rows["wiglett"]["HP"],10)
 def test_no_egg_or_dlc_tms(self):
  for name in IDS:
   for rows in self.catalog["learnsets"]["pokemon"][name]["moves"].values():
    for row in rows:
     assert_acquisition_policy(self, {'_': [row]})
     if row['method']=='tm': assert_acquisition_policy(self, {'_': [row]})
 def test_journey_integrity(self):
  records=[r for r in self.journey if r.get("Game")==["Scarlet","Violet"] and r["id"] in {"brambleghast","toedscruel","klawf","scovillain","rabsca","espathra","tinkaton","wugtrio"}]
  self.assertEqual(len(records),8)
  for r in records:
   validate_sv_journey_record(r)
   self.assertFalse(r["primary_acquisition"]["traversal_verified"])
  self.assertEqual(next(r for r in records if r["id"]=="tinkaton")["evolution_steps"][1]["level"],38)
 def test_galar_unmodified(self):
  self.assertEqual(sum(r.get("Game") not in (["Scarlet","Violet"],["Scarlet"],["Violet"]) for r in self.journey),209)
if __name__=="__main__":unittest.main()
