"""Generation-aware reference presentation, independent of battle modeling."""
from copy import deepcopy
import json
from pathlib import Path
from engine.game_support import mechanics_for
from engine.mechanics import move_has_variable_two_to_five_hits

DATA = Path(__file__).resolve().parents[1] / 'data'


def _read(name, data_dir):
    return json.loads((Path(data_dir) / (name + '.json')).read_text(encoding='utf-8'))


def move_references(game, moves=None, *, data_dir=DATA):
    family = mechanics_for(game)
    rows = deepcopy(_read('moves', data_dir) if moves is None else moves)
    if family == 'sv':
        overrides = _read('move_reference_overrides_sv', data_dir)
        for row in rows:
            row.update(overrides.get(row['Move'], {}))
        existing = {row['Move'] for row in rows}
        rows.extend(row for row in _read('move_reference_additions_sv', data_dir) if row['Move'] not in existing)
    for row in rows:
        if move_has_variable_two_to_five_hits(row):
            row.update(MinHits=2, MaxHits=5)
        elif row["Move"] in {"Triple Axel", "Triple Kick", "Population Bomb"}:
            row.update(MinHits=1, MaxHits=10 if row["Move"] == "Population Bomb" else 3)
    return rows


def ability_descriptions(game, *, data_dir=DATA):
    family = mechanics_for(game)
    rows = {row['Ability']: row['Description'] for row in _read('ability_descriptions_swsh', data_dir)}
    if family == 'sv':
        rows.update({row['Ability']: row['Description'] for row in _read('ability_description_overrides_sv', data_dir)})
    return rows


def modeled_items(game, items=None, *, data_dir=DATA):
    family = mechanics_for(game)
    rows = deepcopy(_read('items', data_dir) if items is None else items)
    # Preserve legacy Galar behavior; SV cannot equip removed items.
    if family == 'sv':
        allowed = {str(name).casefold() for name in _read('item_validation_sv', data_dir)} | {'none'}
        rows = [row for row in rows if row['Item'].casefold() in allowed]
        existing = {row['Item'].casefold() for row in rows}
        rows.extend(row for row in _read('item_reference_additions_sv', data_dir)
                    if row['Item'].casefold() in allowed - existing)
    return rows
