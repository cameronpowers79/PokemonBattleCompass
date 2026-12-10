"""Reference-backed fields for the SV team editor; no battle logic."""
import json
from engine.gen9_identity import FORM_IDENTITIES
from pathlib import Path

FORM_ALIASES = {
    'Gimmighoul (Chest Form)': 'Gimmighoul', 'Palafin (Zero Form)': 'Palafin',
    'Palafin (Hero Form)': 'Palafin', 'Tatsugiri (Curly Form)': 'Tatsugiri',
    'Toxtricity (Amped Form)': 'Toxtricity', 'Toxtricity (Low Key Form)': 'Toxtricity',
}

def load_species_types(data_dir: Path):
    families = json.loads((data_dir / 'journey_pokemon.json').read_text(encoding='utf-8'))
    catalog = json.loads((data_dir / 'learnsets_sv.json').read_text(encoding='utf-8'))['pokemon']
    types = {}
    for family in families:
        if not any(game in family.get('Game', []) for game in ('Scarlet', 'Violet')):
            continue
        for name, values in family.get('types', {}).items():
            pair = tuple(values)
            if name in types and types[name] != pair:
                raise ValueError(f'Conflicting SV types: {name}')
            types[name] = pair
    result = {entry['name']: types[FORM_ALIASES.get(entry['name'], entry['name'])] for entry in catalog.values()}
    # Legacy tracker saves may use the unqualified family display name.
    for alias in set(FORM_ALIASES.values()):
        result[alias] = types[alias]
    extra_path = data_dir / "pokemon_team_extra_sv.json"
    if extra_path.exists():
        extra = json.loads(extra_path.read_text(encoding="utf-8"))["pokemon"]
        for name, row in extra.items():
            result.setdefault(name, tuple(row["types"]))
    for label, (_, pair, _) in FORM_IDENTITIES.items():
        result.setdefault(label, pair)
    return result

def canonical_option(value, options):
    value = str(value or '').strip().casefold()
    if not value:
        return None
    return next((option for option in options if option.casefold() == value), None)

def apply_species_types(record, species_types):
    name = canonical_option(record.get('Pokemon'), species_types)
    types = species_types.get(name, ())
    record['Type1'] = types[0] if types else None
    record['Type2'] = types[1] if len(types) > 1 else None
    if name:
        record['Pokemon'] = name
    return name
