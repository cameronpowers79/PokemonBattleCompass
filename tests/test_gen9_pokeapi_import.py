import csv
import tempfile
import unittest
from pathlib import Path
from tools.populate_gen9_learnsets_pokeapi import create_dataset,FILES,ALIASES,METHODS

class Gen9PokeapiImportTests(unittest.TestCase):
    def test_known_default_form_aliases_and_breeding_method(self):
        expected = {
            'deerling':'deerling', 'sawsbuck':'sawsbuck',
            'dudunsparce':'dudunsparce-two-segment', 'eiscue':'eiscue-ice',
            'maushold':'maushold-family-of-four', 'mimikyu':'mimikyu-disguised',
            'palafin':'palafin-zero', 'pyroar':'pyroar-male',
            'tatsugiri':'tatsugiri-curly', 'toxtricity':'toxtricity-amped',
        }
        for key, expected_name in expected.items():
            self.assertEqual(ALIASES.get(key,key),expected_name)
        self.assertEqual(METHODS['light-ball-egg'],'egg')

    def test_import_methods_and_separate_source_provenance(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            rows={
              'pokemon.csv':(["id","identifier"],[[25,"pikachu"]]),
              'moves.csv':(["id","identifier"],[[33,"tackle"],[85,"thunderbolt"],[92,"toxic"]]),
              'move_names.csv':(["move_id","local_language_id","name"],[[33,9,"Tackle"],[85,9,"Thunderbolt"],[92,9,"Toxic"]]),
              'pokemon_moves.csv':(["pokemon_id","version_group_id","move_id","pokemon_move_method_id","level","order"],[[25,25,33,1,1,1],[25,25,85,4,0,0],[25,25,92,2,0,0],[25,20,33,1,30,0]]),
              'machines.csv':(["machine_number","version_group_id","item_id","move_id"],[[126,25,1,85]]),
              'pokemon_move_methods.csv':(["id","identifier"],[[1,"level-up"],[2,"egg"],[4,"machine"]]),
              'version_groups.csv':(["id","identifier"],[[25,"scarlet-violet"],[20,"sword-shield"]]),
            }
            for filename in FILES:
                columns, values=rows[filename]
                with (d/filename).open('w',newline='') as f:
                    writer=csv.writer(f);writer.writerow(columns);writer.writerows(values)
            output, report=create_dataset(d,{'pokemon':{'pikachu':{'name':'Pikachu','moves':{}}}})
            self.assertEqual(len(report['populated']),1)
            self.assertEqual(report['unresolved_pokemon'],[])
            moves=output['pokemon']['pikachu']['moves']
            self.assertEqual(moves['Tackle'][0]['level'],1)
            self.assertEqual(moves['Thunderbolt'][0]['item'],'TM126')
            self.assertFalse(moves['Toxic'][0]['supported_for_strategy'])
            self.assertTrue(output['source_sha256']['pokemon.csv'])
            self.assertNotIn('Sword',str(output))

if __name__=='__main__':unittest.main()
