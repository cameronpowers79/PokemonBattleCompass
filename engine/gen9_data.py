"""Base Scarlet/Violet reference-data contract (not a populated Pokédex).

Gen IX abilities and learnsets remain game-specific. Identical base stats can
be resolved from the shared Sword/Shield stat registry, but unknown forms fail.
This module does not yet wire the reference data into Battle Compass UI.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

STAT_KEYS = ('HP', 'ATK', 'DEF', 'SPA', 'SPD', 'SPE')
CATALOGS = {
    'base_stats': 'pokemon_base_stats_sv.json',
    'learnsets': 'learnsets_sv.json',
    'abilities': 'abilities_registry_sv.json',
}
ALLOWED_METHODS = frozenset({'level', 'tm', 'reminder', 'evolution', 'form_change', 'egg', 'other'})


class Gen9DataError(ValueError):
    """An SV dataset is missing, malformed, or inconsistent."""


def _fail(message: str) -> None:
    raise Gen9DataError(message)


def _unique_keys(records: list[dict], *, label: str) -> set[str]:
    seen: set[str] = set()
    for n, row in enumerate(records):
        if not isinstance(row, dict):
            _fail(f'{label}[{n}]: expected object')
        key = row.get('pokemon_id')
        if not isinstance(key, str) or not key or key != key.strip() or key.lower() != key:
            _fail(f'{label}[{n}]: invalid pokemon_id')
        if key in seen:
            _fail(f'{label}: duplicate pokemon_id {key}')
        seen.add(key)
    return seen


def validate_sv_catalogs(base_stats: Any, learnsets: Any, abilities: Any, *,
                         known_moves: set[str] | None = None,
                         shared_base_stats: Any = None) -> dict[str, int]:
    """Validate the shared species/form keys and the existing SwSh-shaped schema.

    `known_moves` validates move-name references when supplied. Not every
    available Pokemon must have all three entries until the catalogs are
    complete; strict equality of the *populated* keys prevents silent gaps.
    """
    if not isinstance(base_stats, list):
        _fail('base_stats: expected list')
    species = _unique_keys(base_stats, label='base_stats')
    for row in base_stats:
        for stat in STAT_KEYS:
            value = row.get(stat)
            if type(value) is not int or not 1 <= value <= 255:
                _fail(f"{row['pokemon_id']}: invalid {stat} base stat")

    # Explicit shared stats participate in validation, but do not replace SV
    # ability or learnset eligibility. SV overrides take precedence.
    shared = {}
    if shared_base_stats is not None:
        if not isinstance(shared_base_stats, list):
            _fail('shared_base_stats: expected list')
        for row in shared_base_stats:
            if not isinstance(row, dict) or not isinstance(row.get('pokemon_id'), str):
                _fail('shared_base_stats: invalid row')
            if row['pokemon_id'] in shared:
                _fail(f"shared_base_stats: duplicate {row['pokemon_id']}")
            if any(type(row.get(k)) is not int or not 1 <= row[k] <= 255 for k in STAT_KEYS):
                _fail(f"shared_base_stats: invalid stats for {row['pokemon_id']}")
            shared[row['pokemon_id']] = row
    covered_species = species | set(shared)

    for label, registry in [('learnsets', learnsets), ('abilities', abilities)]:
        if not isinstance(registry, dict) or not isinstance(registry.get('pokemon'), dict):
            _fail(f'{label}: expected object with pokemon registry')
        if registry.get('schema_version') != 1:
            _fail(f'{label}: schema_version must be 1')
        if registry.get('game') != 'Scarlet/Violet':
            _fail(f'{label}: game must be Scarlet/Violet')

    learnset_rows = learnsets['pokemon']
    ability_rows = abilities['pokemon']
    for label, rows in [('learnsets', learnset_rows), ('abilities', ability_rows)]:
        if not all(isinstance(k, str) and k and k == k.strip() and k == k.lower() for k in rows):
            _fail(f'{label}: invalid canonical form ID')
        if not species.issubset(set(rows)) or not set(rows).issubset(covered_species):
            missing, extra = sorted(species - set(rows)), sorted(set(rows) - covered_species)
            _fail(f'{label}: form IDs differ from base_stats (missing={missing[:5]}, extra={extra[:5]})')

    for key, row in learnset_rows.items():
        if not isinstance(row, dict) or not isinstance(row.get('moves'), dict):
            _fail(f'{key}: missing learnset moves dictionary')
        for move, methods in row['moves'].items():
            if not isinstance(move, str) or not move:
                _fail(f'{key}: invalid move name')
            if known_moves is not None and move not in known_moves:
                # Preserve DLC-only learnability rows even if their battle mechanics
                # are not in the base-game move registry; never recommend them.
                dlc_only_unmodeled = all(
                    isinstance(entry, dict)
                    and entry.get('availability') in ('dlc_teal_mask', 'dlc_indigo_disk')
                    and entry.get('supported_for_validation') is False
                    and entry.get('supported_for_strategy') is False
                    for entry in methods
                ) if isinstance(methods, list) and methods else False
                if not dlc_only_unmodeled:
                    _fail(f'{key}: unknown move {move}')
            if not isinstance(methods, list) or not methods:
                _fail(f'{key}/{move}: methods must be a nonempty list')
            for method in methods:
                if not isinstance(method, dict) or method.get('method') not in ALLOWED_METHODS:
                    _fail(f'{key}/{move}: invalid method')
                if method['method'] == 'level' and (type(method.get('level')) is not int or not 0 <= method['level'] <= 100):
                    _fail(f'{key}/{move}: invalid level')
                if method['method'] == 'tm' and not isinstance(method.get('item'), str):
                    _fail(f'{key}/{move}: TM needs item identifier')
                if any(type(method.get(f)) is not bool for f in ('supported_for_validation', 'supported_for_strategy')):
                    _fail(f'{key}/{move}: explicit eligibility booleans required')
                if method.get('availability') in ('dlc_teal_mask', 'dlc_indigo_disk') and (method['supported_for_strategy'] or method['supported_for_validation']):
                    _fail(f'{key}/{move}: DLC-only acquisition must not be supported')
                if method['method'] == 'egg' and (method['supported_for_strategy'] or method['supported_for_validation']):
                    _fail(f'{key}/{move}: egg methods excluded by Compass policy')

    for key, row in ability_rows.items():
        if not isinstance(row, dict) or not isinstance(row.get('normal'), list):
            _fail(f'{key}: normal abilities must be list')
        if not row['normal'] or not all(isinstance(a, str) and a.strip() for a in row['normal']):
            _fail(f'{key}: requires normal ability names')
        if row.get('hidden') is not None and not isinstance(row['hidden'], str):
            _fail(f'{key}: hidden ability must be string or null')
    return {'forms': len(species), 'learnsets': len(learnset_rows), 'abilities': len(ability_rows)}


def load_sv_catalogs(data_dir: str | Path | None = None, *,
                     known_moves: set[str] | None = None,
                     include_supplemental: bool = False) -> dict:
    """Load validated Gen IX registries; optionally merge the transfer catalog."""
    root = Path(data_dir) if data_dir is not None else Path(__file__).resolve().parents[1] / 'data'
    catalogs = {}
    for kind, name in CATALOGS.items():
        path = root / name
        if not path.is_file():
            _fail(f'Gen IX {kind} not available: {path}')
        try:
            catalogs[kind] = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise Gen9DataError(f'Invalid Gen IX {kind} JSON at {path}: {exc}') from exc
    shared_path = root / 'pokemon_base_stats_swsh.json'
    try:
        shared = json.loads(shared_path.read_text(encoding='utf-8')) if shared_path.is_file() else []
    except (OSError, ValueError) as exc:
        raise Gen9DataError(f'Invalid shared base stats JSON: {exc}') from exc
    validate_sv_catalogs(**catalogs, known_moves=known_moves, shared_base_stats=shared)
    # Resolve only existing species/form IDs; never substitute another form.
    active = set(catalogs['learnsets']['pokemon'])
    resolved = {r['pokemon_id']: r for r in shared if r['pokemon_id'] in active}
    resolved.update({r['pokemon_id']: r for r in catalogs['base_stats']})
    catalogs['base_stats'] = [resolved[k] for k in sorted(resolved)]
    if include_supplemental:
        extra = load_sv_supplemental(root, known_moves=known_moves)
        if extra is not None:
            ids = set(extra['learnsets']['pokemon'])
            if ids & active:
                _fail('Supplemental catalog overlaps certified Paldea IDs')
            catalogs['base_stats'].extend(extra['base_stats'])
            for kind in ('learnsets', 'abilities'):
                catalogs[kind]['pokemon'].update(extra[kind]['pokemon'])
    return catalogs


def load_sv_supplemental(data_dir: str | Path, *, known_moves: set[str] | None = None) -> dict | None:
    """Optional single-file supplemental catalog; reject incomplete or unsafe data."""
    path = Path(data_dir) / 'pokemon_battle_extra_sv.json'
    if not path.is_file():
        return None
    try:
        extra = json.loads(path.read_text(encoding='utf-8'))
        if extra.get('schema_version') != 1 or extra.get('game') != 'Scarlet/Violet':
            _fail('Invalid supplemental catalog version/game')
        validate_sv_catalogs(extra['base_stats'], extra['learnsets'], extra['abilities'])
        ids = {row['pokemon_id'] for row in extra['base_stats']}
        if set(extra['source_ids']) != ids or len(set(extra['source_ids'].values())) != len(ids):
            _fail('Supplemental source IDs are incomplete or duplicated')
        policy_path = Path(data_dir) / 'supplemental_move_policy_sv.json'
        if policy_path.is_file() and known_moves is not None:
            policy = json.loads(policy_path.read_text(encoding='utf-8'))
            for row in extra['learnsets']['pokemon'].values():
                moves = row['moves']
                for alias, canonical in policy['aliases'].items():
                    if alias in moves and canonical in known_moves:
                        moves.setdefault(canonical, []).extend(moves.pop(alias))
                for name, methods in moves.items():
                    for method in methods:
                        if name in known_moves and method.get('reference_block') == 'missing_move_registry' and method.get('availability') == 'base_game' and method['method'] != 'egg':
                            if name in policy['validation_and_strategy'] or name in policy['validation_only']:
                                method['supported_for_validation'] = True
                                method['supported_for_strategy'] = name in policy['validation_and_strategy']
                                method.pop('reference_block')
        if known_moves is not None:
            for key, row in extra['learnsets']['pokemon'].items():
                for move, methods in row['moves'].items():
                    if move not in known_moves and any(m['supported_for_validation'] or m['supported_for_strategy'] for m in methods):
                        _fail(f'{key}: eligible unknown supplemental move {move}')
        return extra
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Gen9DataError(f'Invalid supplemental catalog: {exc}') from exc
