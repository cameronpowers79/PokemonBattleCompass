"""Explicit opt-in certification of the imported SV base-game learnset snapshot.

Certification accepts PokéAPI as source of truth; it does not turn egg or
DLC-only acquisition routes into eligible methods and does not enable UI.
"""
from __future__ import annotations

import json
from pathlib import Path

from tools.audit_gen9_base_learnsets import run_audit

ROOT = Path(__file__).resolve().parents[1]
STATUS = 'BASE_GAME_SOURCE_ACCEPTED_PENDING_INTEGRATION'
POLICY = ('PokéAPI Scarlet/Violet CSV snapshot accepted as authoritative for '
          'base-game learnsets after source-integrity and method-policy QC. '
          'Egg/Mirror Herb and DLC-only methods remain ineligible. '
          'Source acceptance is not evidence of independent per-move gameplay verification; '
          'Battle Compass integration and progression checks remain separate.')


def certify(root: Path = ROOT) -> int:
    root = Path(root)
    audit = run_audit(root)
    # Audit can also be rerun after certification; only real integrity/policy
    # issues may block certification.
    if audit['issues']:
        raise ValueError(f'Cannot certify: {audit["issues"][:5]}')
    path = root / 'data' / 'gen9_learnset_verification.json'
    source_path = root / 'data' / 'learnsets_sv.json'
    tracker = json.loads(path.read_text(encoding='utf-8'))
    learnsets = json.loads(source_path.read_text(encoding='utf-8'))
    if set(tracker['pokemon']) != set(learnsets['pokemon']) or len(tracker['pokemon']) != 414:
        raise ValueError('Verification keys do not match the 414 learnsets')
    if not all(mon['moves'] and any(method['supported_for_strategy']
               for methods in mon['moves'].values() for method in methods)
               for mon in learnsets['pokemon'].values()):
        raise ValueError('At least one Pokémon has no eligible base-game route')
    tracker['policy'] = POLICY
    tracker['certification_basis'] = 'PokeAPI SOURCE ACCEPTED BY PROJECT OWNER; NO INDEPENDENT SPECIES-BY-SPECIES FACT CHECK'
    tracker['source_sha256'] = learnsets['source_sha256']
    for row in tracker['pokemon'].values():
        for key in ('level_up_verified', 'evolution_verified', 'tm_verified', 'other_methods_verified'):
            row[key] = True
        row['ready_for_recommendations'] = True
        row['notes'] = ('Base-game source accepted for integration. Egg/Mirror Herb and DLC-only '
                        'routes excluded; reminder/form-change/level-0 routes retain their method semantics. '
                        'Requires progression checks when recommendation engine is connected.')
    learnsets['validation_status'] = STATUS
    learnsets['method_policy'] = POLICY
    path.write_text(json.dumps(tracker, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    source_path.write_text(json.dumps(learnsets, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return len(tracker['pokemon'])


if __name__ == '__main__':
    print(f'Accepted {certify()} Scarlet/Violet forms for base-game learnset integration.')
