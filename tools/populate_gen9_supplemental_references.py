"""Build a separate, exact-ID SV transfer reference catalog. No base catalog writes."""
from __future__ import annotations
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from engine.gen9_identity import FORM_IDENTITIES, SOURCE_ALIASES
from engine.gen9_data import validate_sv_catalogs
from tools import populate_gen9_learnsets_pokeapi as source

FILES = source.FILES + ('pokemon_stats.csv', 'pokemon_abilities.csv', 'ability_names.csv')
STAT_NAMES = dict(zip(range(1, 7), ('HP','ATK','DEF','SPA','SPD','SPE')))
OUTPUT = 'pokemon_battle_extra_sv.json'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def targets(data):
    base = read_json(data/'learnsets_sv.json')['pokemon']
    extra = read_json(data/'pokemon_team_extra_sv.json')['pokemon']
    result = {}
    def add(key, label, identifier):
        if key in base:
            return
        if key in result and result[key]['source_id'] != identifier:
            raise ValueError(f'Conflicting source IDs for {key}')
        result.setdefault(key, {'name':label,'source_id':identifier,'gender':None})
    for label, row in extra.items():
        identifier = row['source_id']
        add(SOURCE_ALIASES.get(identifier, identifier),label,identifier)
    for label,(key,_,_) in FORM_IDENTITIES.items():
        add(key,label,source.ALIASES.get(key,key))
    for key, row in result.items():
        if key.startswith(('meowstic-','indeedee-','oinkologne-')):
            row['gender'] = key.rsplit('-',1)[-1].title()
    return dict(sorted(result.items()))


def build_learnsets(folder, data):
    mapping = targets(data)
    # Reuse the certified acquisition parser, with explicit mappings scoped to this import.
    old = dict(source.ALIASES)
    try:
        source.ALIASES.update({k:r['source_id'] for k,r in mapping.items()})
        learnsets, report = source.create_dataset(folder, {'schema_version':1,'game':'Scarlet/Violet',
            'pokemon':{k:{'name':r['name'],'gender':r['gender'],'moves':{}} for k,r in mapping.items()}})
    finally:
        source.ALIASES.clear(); source.ALIASES.update(old)
    issues = {k:v for k,v in report.items() if k != 'populated' and v}
    if issues or len(report['populated']) != len(mapping):
        raise ValueError(f'Unresolved supplemental learnsets: {issues}')
    known = {r['Move'] for r in read_json(data/'moves.json')}
    unmodeled = defaultdict(set)
    for key,row in learnsets['pokemon'].items():
        for move,methods in row['moves'].items():
            if move not in known:
                for method in methods:
                    if method['supported_for_validation'] or method['supported_for_strategy']:
                        unmodeled[move].add(key)
                        method['supported_for_validation'] = False
                        method['supported_for_strategy'] = False
                        method['reference_block'] = 'missing_move_registry'
    learnsets['validation_status'] = 'SUPPLEMENTAL_SOURCE_IMPORTED_PENDING_INTEGRATION'
    return mapping, learnsets, {k:sorted(v) for k,v in sorted(unmodeled.items())}


def build(folder, data):
    mapping, learnsets, unmodeled = build_learnsets(folder,data)
    identifiers = {r['identifier']:int(r['id']) for r in source.read_csv(folder,'pokemon.csv')}
    ids = {identifiers[r['source_id']]:k for k,r in mapping.items()}
    if len(ids) != len(mapping):
        raise ValueError('Multiple canonical records map to one source ID')
    stats = defaultdict(dict)
    for row in source.read_csv(folder,'pokemon_stats.csv'):
        pid = int(row['pokemon_id']); stat = STAT_NAMES.get(int(row['stat_id']))
        if pid in ids and stat:
            if stat in stats[pid]: raise ValueError(f'Duplicate stat {pid}/{stat}')
            stats[pid][stat] = int(row['base_stat'])
    names = {int(r['ability_id']):r['name'] for r in source.read_csv(folder,'ability_names.csv') if r['local_language_id']=='9'}
    ability_slots = defaultdict(dict)
    for row in source.read_csv(folder,'pokemon_abilities.csv'):
        pid = int(row['pokemon_id'])
        if pid not in ids: continue
        slot = int(row['slot']); hidden = row['is_hidden']
        if slot in ability_slots[pid] or hidden not in ('0','1'):
            raise ValueError(f'Invalid ability slot {pid}/{slot}')
        ability_slots[pid][slot] = (names[int(row['ability_id'])],hidden=='1')
    base_stats=[]; abilities={}
    for pid,key in sorted(ids.items(),key=lambda v:v[1]):
        if set(stats[pid]) != set(STAT_NAMES.values()): raise ValueError(f'Incomplete stats for {key}')
        base_stats.append({'pokemon_id':key,**stats[pid]})
        normal=[]; hidden=[]
        for name,is_hidden in (v for _,v in sorted(ability_slots[pid].items())):
            (hidden if is_hidden else normal).append(name)
        if not normal or len(hidden)>1: raise ValueError(f'Invalid ability assignment for {key}')
        abilities[key]={'normal':normal,'hidden':hidden[0] if hidden else None}
    ability_catalog={'schema_version':1,'game':'Scarlet/Violet','pokemon':abilities}
    # Validate the complete exact-key reference contract. Unknown moves are retained
    # but separately checked for disabled eligibility rather than treated as modeled.
    validate_sv_catalogs(base_stats,learnsets,ability_catalog)
    known={r['Move'] for r in read_json(data/'moves.json')}
    for key,row in learnsets['pokemon'].items():
        for move,methods in row['moves'].items():
            if move not in known and any(m['supported_for_validation'] or m['supported_for_strategy'] for m in methods):
                raise ValueError(f'Unmodeled eligible move: {key}/{move}')
    return {'schema_version':1,'game':'Scarlet/Violet','source':'PokéAPI CSV',
            'source_sha256':{f:hashlib.sha256((folder/f).read_bytes()).hexdigest() for f in FILES},
            'source_ids':{k:r['source_id'] for k,r in mapping.items()},'base_stats':base_stats,
            'learnsets':learnsets,'abilities':ability_catalog,'unmodeled_move_candidates':unmodeled}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv-dir',type=Path,default=ROOT/'pokeapi_csv')
    parser.add_argument('--download',action='store_true',help='download only missing CSV files')
    args=parser.parse_args()
    args.csv_dir.mkdir(parents=True,exist_ok=True)
    for f in FILES:
        path=args.csv_dir/f
        if not path.is_file() and args.download:
            print('Downloading',f,flush=True)
            with urlopen(source.BASE+f,timeout=120) as response:
                content=response.read()
            tmp=path.with_suffix('.tmp'); tmp.write_bytes(content); tmp.replace(path)
    missing=[f for f in FILES if not (args.csv_dir/f).is_file()]
    if missing: parser.error('Missing CSVs: '+', '.join(missing))
    bundle=build(args.csv_dir,ROOT/'data')
    path=ROOT/'data'/OUTPUT; tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(bundle,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); tmp.replace(path)
    print(f"Imported {len(bundle['base_stats'])} supplemental Pokémon/forms (stats, abilities, learnsets).")
    print(f"{len(bundle['unmodeled_move_candidates'])} unmodeled move names blocked pending reference audit.")
    print('Written:',path)

if __name__=='__main__': main()
