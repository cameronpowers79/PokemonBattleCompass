import json
from pathlib import Path
from engine.gen9_team_fields import load_species_types, apply_species_types
from ui.constants import TYPE_COLORS, TYPE_COLORS_GEN8, TYPE_COLORS_GEN9, type_colors_for_game, POKEMON_TYPES
DATA=Path(__file__).resolve().parents[1]/'data'

def test_transfer_species_are_valid_without_changing_journey_roster():
    types=load_species_types(DATA)
    for name,pair in {'Weezing':('Poison',),'Kantonian Weezing':('Poison',),'Galarian Weezing':('Poison','Fairy'),'Goodra':('Dragon',),'Hisuian Goodra':('Steel','Dragon'),'Duraludon':('Steel','Dragon'),'Eternatus':('Poison','Dragon')}.items():
        record={'Pokemon':name,'TeraType':'Fire'}
        assert apply_species_types(record,types)==name
        assert tuple(x for x in (record['Type1'],record['Type2']) if x)==pair
        assert record['TeraType']=='Fire'
    assert 'Missingno' not in types
    assert 'Zigzagoon' not in types
    assert len(json.loads((DATA/'learnsets_sv.json').read_text())['pokemon'])==414

def test_palette_is_generation_specific():
    assert TYPE_COLORS is TYPE_COLORS_GEN8
    assert set(TYPE_COLORS_GEN9)==set(POKEMON_TYPES)
    assert TYPE_COLORS_GEN9['Fire']=='#D21A27'
    assert TYPE_COLORS_GEN9['Poison']=='#9158DC'
    assert type_colors_for_game('Violet') is TYPE_COLORS_GEN9
    assert type_colors_for_game('Sword') is TYPE_COLORS_GEN8
