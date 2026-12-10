"""Reproducible local source-integrity and base-game policy audit for Gen IX.

Uses the CSV snapshot bundled with the project; this is NOT independent
per-species gameplay verification and never changes recommendation readiness.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_audit(root: Path = ROOT) -> dict:
    data = json.loads((root / 'data/learnsets_sv.json').read_text(encoding='utf-8'))
    verify = json.loads((root / 'data/gen9_learnset_verification.json').read_text(encoding='utf-8'))
    csv_dir = root / 'pokeapi_csv'
    issues: list[str] = []
    hashes = {}
    for filename, expected in data.get('source_sha256', {}).items():
        filepath = csv_dir / filename
        good = filepath.is_file() and hashlib.sha256(filepath.read_bytes()).hexdigest() == expected
        hashes[filename] = good
        if not good:
            issues.append(f'CSV source hash mismatch or missing file: {filename}')
    entries = Counter()
    unique_moves: set[str] = set()
    level_zero = []
    reminder_only = []
    form_change = []
    egg_only = []
    dlc_only = []
    eligible = []
    tm_numbers = set()
    for pokemon, row in data['pokemon'].items():
        moves = row.get('moves', {})
        if not moves:
            issues.append(f'Empty learnset: {pokemon}')
        for move, methods in moves.items():
            unique_moves.add(move)
            allowed = []
            for method in methods:
                method_name = method['method']
                avail = method['availability']
                entries[method_name] += 1
                entries['availability:' + avail] += 1
                if method_name == 'level' and method.get('level') == 0:
                    level_zero.append([pokemon,move])
                if method_name == 'reminder':
                    reminder_only.append([pokemon,move])
                if method_name == 'form_change':
                    form_change.append([pokemon,move])
                if method_name == 'tm':
                    item = method.get('item', '')
                    try:
                        n = int(item[2:])
                        if item != f'TM{n:03d}' or not 1 <= n <= 229: raise ValueError
                    except ValueError:
                        issues.append(f'Invalid TM number: {pokemon}/{move}/{item}')
                        continue
                    tm_numbers.add(n)
                    expected = 'base_game' if n <= 171 else 'dlc_teal_mask' if n <= 201 else 'dlc_indigo_disk'
                    if avail != expected:
                        issues.append(f'Incorrect TM availability: {pokemon}/{move}/{item} ({avail})')
                if method_name == 'egg':
                    if avail != 'excluded_egg_move':
                        issues.append(f'Egg method not marked excluded: {pokemon}/{move}')
                if method_name == 'egg' or avail.startswith('dlc_'):
                    if method.get('supported_for_strategy') is not False or method.get('supported_for_validation') is not False:
                        issues.append(f'Excluded method is eligible: {pokemon}/{move}/{method_name}')
                if method.get('supported_for_strategy') is True:
                    allowed.append(method)
            if allowed:
                eligible.append([pokemon,move])
            else:
                if all(m['method'] == 'egg' for m in methods): egg_only.append([pokemon,move])
                if all(m['availability'].startswith('dlc_') for m in methods): dlc_only.append([pokemon,move])
    if set(data['pokemon']) != set(verify['pokemon']):
        issues.append('Verification registry does not match learnset species/forms')
    ready = [key for key, row in verify['pokemon'].items() if row.get('ready_for_recommendations')]
    if ready:
        if data.get('validation_status') != 'BASE_GAME_SOURCE_ACCEPTED_PENDING_INTEGRATION':
            issues.append('Readiness asserted without explicit source acceptance status')
        if len(ready) != len(data['pokemon']):
            issues.append('Partial source acceptance; expected full 414-record set')
        if not all(all(row.get(key) is True for key in ('level_up_verified','evolution_verified','tm_verified','other_methods_verified')) for row in verify['pokemon'].values()):
            issues.append('Ready records missing category acceptance flags')
        if verify.get('source_sha256') != data.get('source_sha256'):
            issues.append('Acceptance source hashes differ from learnset snapshot')
    expected_forms = {'rotom': 'Thunder Shock', 'rotom-fan': 'Air Slash', 'rotom-frost': 'Blizzard',
                      'rotom-heat': 'Overheat', 'rotom-mow': 'Leaf Storm', 'rotom-wash': 'Hydro Pump'}
    for form, move in expected_forms.items():
        methods = data['pokemon'][form]['moves'].get(move, ())
        if not any(m['method'] == 'form_change' for m in methods):
            issues.append(f'Rotom form-change move absent: {form}/{move}')
    # Preserve evolution-triggered level-zero moves; do not blindly convert their source method.
    for form, move in [('meowscarada','Flower Trick'),('skeledirge','Torch Song'),
                       ('quaquaval','Aqua Step'),('tinkaton','Gigaton Hammer'),
                       ('kingambit','Kowtow Cleave'),('baxcalibur','Glaive Rush')]:
        if not any(m['method'] == 'level' and m.get('level') == 0
                   for m in data['pokemon'][form]['moves'].get(move, ())):
            issues.append(f'Expected level-zero evolution move absent: {form}/{move}')
    # The importer must reproduce the exact population when the CSV snapshot is available.
    if all(hashes.values()) and hashes:
        import sys
        sys.path.insert(0, str(root / 'tools'))
        from populate_gen9_learnsets_pokeapi import create_dataset
        regenerated, report = create_dataset(csv_dir, data)
        for field in ('unresolved_pokemon','unresolved_moves','unresolved_methods','missing_machine_numbers'):
            if report[field]: issues.append(f'Source import still unresolved: {field}: {len(report[field])}')
        for key in data['pokemon']:
            if data['pokemon'][key]['moves'] != regenerated['pokemon'][key]['moves']:
                issues.append(f'Source reproduction mismatch: {key}')
    return {
        'audit_scope': 'Import integrity and static base-game acquisition flags; NOT independent gameplay certification',
        'population':len(data['pokemon']), 'unique_move_names':len(unique_moves),
        'pokemon_move_pairs':sum(len(row['moves']) for row in data['pokemon'].values()),
        'methods':{k:v for k,v in sorted(entries.items()) if not k.startswith('availability:')},
        'availability':{k.removeprefix('availability:'):v for k,v in sorted(entries.items()) if k.startswith('availability:')},
        'tm_numbers_present':len(tm_numbers), 'level_zero_records':len(level_zero),
        'reminder_records':len(reminder_only), 'form_change_records':len(form_change),
        'egg_only_pairs':len(egg_only), 'dlc_only_pairs':len(dlc_only),
        'pairs_with_at_least_one_eligible_method':len(eligible),
        'verified_ready_forms':len(ready), 'csv_hash_validity':hashes,
        'issues':issues,
        'notes':['A level-0 source record is not a level requirement; check evolution mechanics for its species.',
                 'Reminder-only entries have no level value; they must not acquire an invented level.',
                 'TM eligibility means method is base-game-compatible, not that the player has acquired that TM.',
                 'Form-change eligibility depends on being in the corresponding form.',
                 'Prior-form-exclusive moves are not always available through Remember Moves after evolution.',
                 'Project owner accepts PokéAPI base-game source; Battle Compass wiring and progression gating are not yet enabled.'],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = run_audit(args.root)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))
    raise SystemExit(1 if result['issues'] else 0)

if __name__ == '__main__': main()
