import json
from pathlib import Path

from engine.gen9_identity import FORM_IDENTITIES, SOURCE_ALIASES, resolve_sv_candidates
from engine.pokemon_identity import resolve_pokemon_id
from engine.gen9_team_fields import load_species_types
from engine.gen9_evolution_info import load_evolution_families, evolution_info
from engine.gen9_editor_validation import move_verified
from engine.learnsets import strategy_move_is_supported

DATA = Path(__file__).resolve().parents[1] / 'data'
BASE = json.loads((DATA / 'learnsets_sv.json').read_text())
EXTRA = json.loads((DATA / 'pokemon_team_extra_sv.json').read_text())['pokemon']


def test_all_certified_and_supplemental_labels_map_to_correct_keys():
    for pid, row in BASE['pokemon'].items():
        assert pid in resolve_sv_candidates(row['name'], gender=row.get('gender')), pid
    for label, row in EXTRA.items():
        expected = SOURCE_ALIASES.get(row['source_id'], row['source_id'])
        assert expected in resolve_sv_candidates(label), label


def test_regional_defaults_and_exact_forms():
    cases = {'Great Tusk': 'great_tusk', 'Paldean Wooper': 'wooper-paldea',
             'Wooper': 'wooper-paldea', 'Johtonian Wooper': 'wooper',
             'Meowth': 'meowth', 'Galarian Meowth': 'meowth-galar',
             'Weezing': 'weezing', 'Kantonian Weezing': 'weezing',
             'Galarian Weezing': 'weezing-galar', 'Lycanroc': 'lycanroc',
             'Lycanroc (Midnight)': 'lycanroc-midnight', 'Eiscue': 'eiscue',
             'Oinkologne (Female)': 'oinkologne-female',
             'Tauros (Paldea Blaze)': 'tauros_paldea_blaze',
             'Oricorio (Pom-Pom)': 'oricorio-pom-pom', 'Rotom Heat': 'rotom-heat',
             'Palafin': 'palafin', 'Tatsugiri': 'tatsugiri', 'Flabébé': 'flabebe'}
    for game in ('Scarlet', 'Violet', 'Scarlet and Violet'):
        for label, expected in cases.items():
            assert resolve_pokemon_id(label, game=game) == expected, label
    assert resolve_pokemon_id('Weezing', game='Sword') == 'weezing-galar'
    assert resolve_pokemon_id('Meowth', game='Shield') == 'meowth-galar'
    assert resolve_pokemon_id('Lycanroc', game='Sword') == 'lycanroc-midday'
    assert resolve_pokemon_id('Eiscue', game='Shield') == 'eiscue-ice'
    assert resolve_pokemon_id('Not a Pokemon', game='Violet') is None
    assert resolve_pokemon_id('Zigzagoon', game='Violet') is None


def test_ambiguity_is_conservative_and_explicit_forms_work():
    for name in ('Indeedee', 'Oinkologne', 'Meowstic', 'Squawkabilly', 'Toxtricity'):
        assert resolve_pokemon_id(name, game='Violet') is None
    assert resolve_pokemon_id('Toxtricity', nature='Adamant', game='Violet') is None
    assert resolve_pokemon_id('Toxtricity', nature='Adamant', game='Sword') == 'toxtricity-amped'
    assert resolve_pokemon_id('Toxtricity', form='Low Key', game='Violet') == 'toxtricity-low-key'
    assert resolve_pokemon_id('Indeedee', gender='Female', game='Violet') == 'indeedee-female'
    assert resolve_pokemon_id('Indeedee Female', gender='Male', game='Violet') is None
    assert resolve_pokemon_id('Lycanroc', form='Midnight', game='Violet') == 'lycanroc-midnight'
    assert resolve_pokemon_id('Squawkabilly', form='White Plumage', game='Violet') == 'squawkabilly-white'
    assert resolve_pokemon_id('Oricorio', form='Pom-Pom Style', game='Violet') == 'oricorio-pom-pom'


def test_new_forms_have_types_and_evolution_info_without_borrowing_learnsets():
    types = load_species_types(DATA)
    families = load_evolution_families(DATA)
    for label, (pid, pair, _) in FORM_IDENTITIES.items():
        assert types[label] == pair
        assert evolution_info(families, label)[0], label
        assert resolve_pokemon_id(label, game='Violet') == pid
    assert not move_verified({'Pokemon': 'Lycanroc (Midnight)'}, 'Rock Slide', BASE['pokemon'])
    assert strategy_move_is_supported({'Pokemon':'Lycanroc (Midnight)'}, 'Rock Slide', BASE) is None
    assert strategy_move_is_supported({'Pokemon':'Great Tusk'}, 'Earthquake', BASE) is True


def test_all_non_starmobile_opponents_have_a_canonical_candidate():
    for row in json.loads((DATA / 'opponents.json').read_text()):
        if row.get('Game') not in ('Scarlet', 'Violet', 'Scarlet and Violet'):
            continue
        if row.get('FixedStats'):
            assert not resolve_sv_candidates(row['Pokemon'])
        else:
            assert resolve_sv_candidates(row['Pokemon']), row['Pokemon']
