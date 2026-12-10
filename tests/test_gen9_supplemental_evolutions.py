import json
from pathlib import Path
from engine.gen9_evolution_info import (load_evolution_families, evolution_info,
                                         evolution_steps, external_evolution_target)
from engine.gen9_team_fields import load_species_types

DATA = Path(__file__).resolve().parents[1] / 'data'
FAMILIES = load_evolution_families(DATA)

def test_all_current_team_labels_have_evolution_reference():
    extras = json.loads((DATA / 'pokemon_team_extra_sv.json').read_text())['pokemon']
    types = load_species_types(DATA)
    for name in extras:
        known, options = evolution_info(FAMILIES, name)
        assert known, name
        assert all(target in types for target, _ in options), name
    for name in ('Weezing', 'Kantonian Weezing', 'Galarian Weezing', 'Eternatus'):
        assert evolution_info(FAMILIES, name) == (True, [])
    assert evolution_info(FAMILIES, 'Not a Pokemon') == (False, [])

def test_regional_evolution_routes():
    assert evolution_info(FAMILIES, 'Koffing') == (True, [('Weezing', 'Reach Lv. 35')])
    assert evolution_info(FAMILIES, 'Johtonian Wooper') == (True, [('Quagsire', 'Reach Lv. 20')])
    assert evolution_info(FAMILIES, 'Wooper') == (True, [('Clodsire', 'Reach Lv. 20')])
    assert evolution_info(FAMILIES, 'Galarian Meowth') == (True, [('Perrserker', 'Reach Lv. 28')])
    assert evolution_steps(FAMILIES, 'Hisuian Zorua')[1][0]['level'] == 30
    assert evolution_info(FAMILIES, 'Hisuian Qwilfish')[1][0][0] == 'Overqwil'
    assert len(evolution_info(FAMILIES, 'Galarian Slowpoke')[1]) == 2

def test_sv_specific_routes_and_external_evolutions():
    assert evolution_info(FAMILIES, 'Duraludon')[1] == [('Archaludon', 'Use a Metal Alloy (DLC item)')]
    assert evolution_info(FAMILIES, 'Dipplin')[1][0][0] == 'Hydrapple'
    assert 'Double Hit' in evolution_info(FAMILIES, 'Aipom')[1][0][1]
    assert 'Ancient Power' in evolution_info(FAMILIES, 'Yanma')[1][0][1]
    assert external_evolution_target('Stantler') == 'Wyrdeer'
    assert external_evolution_target('Ursaring') == 'Ursaluna'
    assert not evolution_steps(FAMILIES, 'Stantler')[1]
    assert not evolution_steps(FAMILIES, 'Ursaring')[1]
