"""Canonical SV identity, independent of Galar defaults and artwork.

The certified Paldea keys are authoritative. Supplemental keys are exact
PokéAPI IDs unless an explicit correspondence to a certified key exists.
Identity does not imply that battle references or acquisition are available.
"""
from functools import lru_cache
import json
from pathlib import Path
import unicodedata
import re

DATA = Path(__file__).resolve().parents[1] / 'data'

# Explicit form labels for distinct stat/type/ability profiles. These are not
# additional Journey entries. Reference population is a separate milestone.
FORM_IDENTITIES = {
    'Lycanroc (Midnight)': ('lycanroc-midnight', ('Rock',), 'Lycanroc'),
    'Lycanroc (Dusk)': ('lycanroc-dusk', ('Rock',), 'Lycanroc'),
    'Oricorio (Pom-Pom)': ('oricorio-pom-pom', ('Electric', 'Flying'), 'Oricorio'),
    'Oricorio (Pa’u)': ('oricorio-pau', ('Psychic', 'Flying'), 'Oricorio'),
    'Oricorio (Sensu)': ('oricorio-sensu', ('Ghost', 'Flying'), 'Oricorio'),
    'Meowstic Female': ('meowstic-female', ('Psychic',), 'Meowstic'),
    'Meowstic Male': ('meowstic-male', ('Psychic',), 'Meowstic'),
    **{f'Oinkologne ({g.title()})': (f'oinkologne-{g}', ('Normal',), 'Oinkologne') for g in ('male','female')},
    **{f'Squawkabilly ({c.title()})': (f'squawkabilly-{c}', ('Normal','Flying'), 'Squawkabilly') for c in ('blue','green','white','yellow')},
}

# Source IDs differing from the existing certified reference IDs.
SOURCE_ALIASES = {
    'palafin-zero': 'palafin', 'tatsugiri-curly': 'tatsugiri',
    'toxtricity-amped': 'toxtricity', 'lycanroc-midday': 'lycanroc',
    'oricorio-baile': 'oricorio',
}

def _key(value):
    s = unicodedata.normalize('NFKD', str(value or '')).casefold().replace('♀',' female').replace('♂',' male')
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()

@lru_cache(maxsize=1)
def _catalog():
    base = json.loads((DATA / 'learnsets_sv.json').read_text(encoding='utf-8'))['pokemon']
    extra = json.loads((DATA / 'pokemon_team_extra_sv.json').read_text(encoding='utf-8'))['pokemon']
    index = {}
    def add(label, pid):
        index.setdefault(_key(label), set()).add(pid)
    for pid, row in base.items():
        add(row['name'], pid)
        add(pid, pid)
    for label, row in extra.items():
        pid = SOURCE_ALIASES.get(row['source_id'], row['source_id'])
        add(label, pid)
        add(pid, pid)
    for label, (pid, _, _) in FORM_IDENTITIES.items():
        add(label, pid)
        add(pid, pid)
    return index


def resolve_sv_candidates(name, *, gender=None, nature=None, form=None):
    """Return exact candidates; ambiguity is preserved, never guessed from nature."""
    n, g, f = _key(name), _key(gender), _key(form)
    if n in ('indeedee','meowstic','oinkologne'):
        return (f'{n}-{g}',) if g in ('male','female') else (f'{n}-female',f'{n}-male')
    if n == 'toxtricity':
        if f in ('amped','amped form'): return ('toxtricity',)
        if f in ('low key','low key form','lowkey'): return ('toxtricity-low-key',)
        return ('toxtricity','toxtricity-low-key')
    if n == 'squawkabilly':
        c = f.replace(' plumage','')
        return (f'squawkabilly-{c}',) if c in ('blue','green','white','yellow') else tuple(f'squawkabilly-{c}' for c in ('blue','green','white','yellow'))
    if n in ('lycanroc','oricorio') and f:
        f = f.removesuffix(' form').removesuffix(' style')
        return resolve_sv_candidates(f'{n} {f}', gender=gender)
    aliases = {'wooper':'paldean wooper', 'lycanroc midday':'lycanroc', 'oricorio baile':'oricorio',
               'palafin zero':'palafin zero form', 'palafin hero':'palafin hero form',
               'toxtricity amped':'toxtricity amped form', 'toxtricity low key':'toxtricity low key form',
               'tatsugiri curly':'tatsugiri curly form', 'gimmighoul chest':'gimmighoul chest form',
               'oricorio pau':'oricorio pa u'}
    matches = tuple(sorted(_catalog().get(aliases.get(n,n), ())))
    # Explicit gender labels must not conflict with a supplied gender.
    if g in ('male','female') and any(p.startswith(('indeedee-','meowstic-','oinkologne-')) for p in matches):
        matches = tuple(p for p in matches if p.endswith('-'+g))
    return matches


def resolve_sv_id(name, **kwargs):
    candidates = resolve_sv_candidates(name, **kwargs)
    return candidates[0] if len(candidates) == 1 else None
