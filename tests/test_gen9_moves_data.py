"""Validate the original-release Scarlet/Violet move additions in moves.json."""
import json
import unittest
from pathlib import Path

MOVES_PATH = Path(__file__).resolve().parents[1] / 'data' / 'moves.json'
BASE_SV_NAMES = '''Tera Blast;Silk Trap;Axe Kick;Last Respects;Lumina Crash;Order Up;Jet Punch;Spicy Extract;Spin Out;Population Bomb;Ice Spinner;Glaive Rush;Revival Blessing;Salt Cure;Triple Dive;Mortal Spin;Doodle;Fillet Away;Kowtow Cleave;Flower Trick;Torch Song;Aqua Step;Raging Bull;Make It Rain;Ruination;Collision Course;Electro Drift;Shed Tail;Chilly Reception;Tidy Up;Snowscape;Pounce;Trailblaze;Chilling Water;Hyper Drill;Twin Beam;Rage Fist;Armor Cannon;Bitter Blade;Double Shock;Gigaton Hammer;Comeuppance;Aqua Cutter;Blazing Torque;Wicked Torque;Noxious Torque;Combat Torque;Magical Torque'''.split(';')


class Gen9MoveRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.moves=json.loads(MOVES_PATH.read_text(encoding='utf8'))
        cls.index={m['Move']:m for m in cls.moves}

    def test_no_duplicate_names(self):
        self.assertEqual(len(self.moves),len(self.index))

    def test_all_base_sv_new_moves_present(self):
        self.assertEqual(len(BASE_SV_NAMES),48)
        self.assertFalse(set(BASE_SV_NAMES)-set(self.index))

    def test_all_schema_keys_match(self):
        expected=set(self.moves[0]);self.assertTrue(all(set(move)==expected for move in self.moves))

    def test_valid_types_and_categories(self):
        types={'Normal','Fire','Water','Electric','Grass','Ice','Fighting','Poison','Ground','Flying','Psychic','Bug','Rock','Ghost','Dragon','Dark','Steel','Fairy'}
        for name in BASE_SV_NAMES:
            with self.subTest(move=name):
                r=self.index[name]
                self.assertIn(r['Type'],types)
                self.assertIn(r['Category'],{'Physical','Special','Status'})
                self.assertGreaterEqual(r['Power'],0)
                self.assertGreaterEqual(r['Accuracy'],1)
                self.assertTrue(r['Hits']==0 if r['Category']=='Status' else r['Hits']>=1)

    def test_signature_moves(self):
        self.assertEqual((self.index['Flower Trick']['Power'],self.index['Flower Trick']['Hits']),(70,1))
        self.assertEqual(self.index['Jet Punch']['Priority'],1)
        self.assertEqual(self.index['Twin Beam']['Hits'],2)
        self.assertEqual(self.index['Triple Dive']['Hits'],3)
        self.assertEqual(self.index['Tera Blast']['DamageMethod'],'Variable')

    def test_out_of_scope_post_launch_moves_not_added(self):
        for name in ('Psyblade','Hydro Steam','Ivy Cudgel','Tera Starstorm'):
            self.assertNotIn(name,self.index)


if __name__=='__main__':
    unittest.main()
