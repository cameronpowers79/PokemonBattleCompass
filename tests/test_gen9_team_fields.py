import json
from pathlib import Path
from engine.gen9_team_fields import load_species_types, canonical_option, apply_species_types

DATA = Path(__file__).resolve().parents[1] / 'data'

def test_all_catalog_display_names_resolve():
    types = load_species_types(DATA)
    catalog = json.loads((DATA / 'learnsets_sv.json').read_text(encoding='utf-8'))['pokemon']
    assert len(catalog) == 414
    assert all(1 <= len(types[row['name']]) <= 2 for row in catalog.values())
    assert types['Rotom Heat'] == ('Electric', 'Fire')
    assert types['Paldean Wooper'] == ('Poison', 'Ground')
    assert types['Gimmighoul (Chest Form)'] == ('Ghost',)

def test_natural_types_replace_stale_values_without_touching_tera():
    types = load_species_types(DATA)
    row = {'Pokemon': ' meowscarada ', 'Type1': 'Fire', 'Type2': None, 'TeraType': 'Flying'}
    assert apply_species_types(row, types) == 'Meowscarada'
    assert (row['Type1'], row['Type2'], row['TeraType']) == ('Grass', 'Dark', 'Flying')
    row['Pokemon'] = 'Sprigatito'
    apply_species_types(row, types)
    assert (row['Type1'], row['Type2'], row['TeraType']) == ('Grass', None, 'Flying')
    row['Pokemon'] = 'Typo'
    assert apply_species_types(row, types) is None
    assert row['Type1'] is None and row['Type2'] is None

def test_reference_validation_rejects_typos_and_accepts_case():
    items = json.loads((DATA / 'item_validation_sv.json').read_text(encoding='utf-8'))
    assert canonical_option(' punching glove ', items) == 'Punching Glove'
    assert canonical_option('Punching Glov', items) is None
    assert canonical_option('odd incense', items) is None
    assert canonical_option('fIrE', ['Fire', 'Water']) == 'Fire'
    assert canonical_option('Fier', ['Fire', 'Water']) is None
