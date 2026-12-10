"""Evolution guidance from Paldea families and tracker-only supplemental references."""
import json
from engine.gen9_team_fields import FORM_ALIASES
from engine.gen9_identity import FORM_IDENTITIES
import re


def load_evolution_families(data_dir):
    """Keep supplemental tracker data out of the Journey acquisition catalog."""
    families = json.loads((data_dir / 'journey_pokemon.json').read_text(encoding='utf-8'))
    extra = json.loads((data_dir / 'evolutions_extra_sv.json').read_text(encoding='utf-8'))
    for name, record in extra['pokemon'].items():
        families.append({'Game': ['Scarlet', 'Violet'], 'types': {name: []},
                         'evolution_steps': record['evolution_steps']})
    return families


# These species have later evolutionary stages but cannot evolve in SV itself.
# Do not describe them as terminal or offer an in-game evolution action.
EXTERNAL_EVOLUTIONS = {'Stantler': 'Wyrdeer', 'Ursaring': 'Ursaluna'}


def external_evolution_target(name):
    return EXTERNAL_EVOLUTIONS.get(name)


def _requirement(step):
    method = step['method']
    level = step.get('level')
    if method == 'level': return f'Reach Lv. {level}'
    if method in ('item', 'stone'): return f'Use {step["item"]}'
    if method == 'special': return step['condition']
    if method == 'walk_1000_steps_then_level': return 'Walk 1,000 steps in Let’s Go mode, then level up'
    if method == 'union_circle_level': return f'Level up at Lv. {level} or higher in a Union Circle'
    if method == 'level_at_night': return f'Level up at Lv. {level} or higher at night'
    if method == 'use_move_20_times_then_level': return f'Use {step["move"]} {step["count"]} times, then level up'
    if method == 'level_knowing_move': return f'Level up knowing {step["move"]}'
    if method == 'defeat_leader_crest_bisharp_then_level': return f'Defeat {step["count"]} Bisharp holding a Leader’s Crest, then level up'
    if method == 'level_with_coins': return f'Level up with {step["coins"]} Gimmighoul Coins'
    return method


def evolution_steps(families, name, gender=None):
    """Normalize plain level requirements only; never infer special conditions."""
    name = FORM_IDENTITIES.get(name, (None, None, name))[2]
    name = FORM_ALIASES.get(name, name)
    name = {'Wooper': 'Paldean Wooper', 'Kantonian Meowth': 'Meowth',
            'Kantonian Slowpoke': 'Slowpoke', 'Kantonian Slowbro': 'Slowbro',
            'Johtonian Slowking': 'Slowking', 'Kantonian Persian': 'Persian'}.get(name, name)
    known, options = False, {}
    for family in families:
        if not any(g in family.get('Game', []) for g in ('Scarlet', 'Violet')):
            continue
        known |= name in family.get('types', {})
        for step in family.get('evolution_steps', []):
            if step.get('from') != name: continue
            known = True
            requirement = _requirement(step)
            if (gender or '').lower() == 'male' and ('female only' in requirement.lower() or 'female snorunt' in requirement.lower()): continue
            if (gender or '').lower() == 'female' and 'male only' in requirement.lower() and 'female only' not in requirement.lower(): continue
            normalized = dict(step, display_text=requirement)
            match = re.fullmatch(r'Level (\d+)', step['method'], re.IGNORECASE)
            if match:
                normalized.update(method='level', level=int(match.group(1)), display_text=f'Reach Lv. {match.group(1)}')
            # Pure gender-gated level evolutions can be normalized only for a known eligible gender.
            match = re.fullmatch(r'Level (\d+), female only|Female only; Level (\d+)', step['method'], re.IGNORECASE)
            if match and (gender or '').lower() == 'female':
                normalized.update(method='level', level=int(match.group(1) or match.group(2)))
            options.setdefault(step['to'], normalized)
    return known, list(options.values())


def evolution_info(families, name, gender=None):
    known, steps = evolution_steps(families, name, gender)
    return known, [(step['to'], step['display_text']) for step in steps]
