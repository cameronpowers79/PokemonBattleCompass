"""Populate Paldea learnsets from *locally downloaded* upstream PokéAPI CSVs.

Usage:
 python tools/populate_gen9_learnsets_pokeapi.py --csv-dir path/to/pokeapi/data/v2/csv

Fetch with --download only on machines with internet; source hashes are recorded.
This is deliberately conservative: no overwriting of a complete existing record without
unambiguous Pokémon ID and move mapping, and no automatic verified-ready promotion.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/'
FILES = ('pokemon.csv','moves.csv','move_names.csv','pokemon_moves.csv','machines.csv','pokemon_move_methods.csv','version_groups.csv')
# Explicit form correspondences; never infer alternate forms from base species.
ALIASES = {
 'brute_bonnet':'brute-bonnet', 'flutter_mane':'flutter-mane', 'great_tusk':'great-tusk',
 'iron_bundle':'iron-bundle','iron_hands':'iron-hands','iron_jugulis':'iron-jugulis',
 'iron_moth':'iron-moth','iron_thorns':'iron-thorns','iron_treads':'iron-treads',
 'iron_valiant':'iron-valiant','roaring_moon':'roaring-moon','sandy_shocks':'sandy-shocks',
 'scream_tail':'scream-tail','slither_wing':'slither-wing',
 'tauros_paldea_combat':'tauros-paldea-combat-breed',
 'tauros_paldea_blaze':'tauros-paldea-blaze-breed',
 'tauros_paldea_aqua':'tauros-paldea-aqua-breed',
 'wooper-paldea':'wooper-paldea',
 'dudunsparce':'dudunsparce-two-segment',
 'eiscue':'eiscue-ice',
 'maushold':'maushold-family-of-four',
 'mimikyu':'mimikyu-disguised',
 'palafin':'palafin-zero',
 'pyroar':'pyroar-male',
 'tatsugiri':'tatsugiri-curly',
 'toxtricity':'toxtricity-amped',
 'lycanroc':'lycanroc-midday', 'basculin':'basculin-red-striped',
 'oricorio':'oricorio-baile', 'deerling':'deerling',
 'sawsbuck':'sawsbuck', 'squawkabilly-blue':'squawkabilly-blue-plumage',
 'squawkabilly-green':'squawkabilly-green-plumage',
 'squawkabilly-white':'squawkabilly-white-plumage',
 'squawkabilly-yellow':'squawkabilly-yellow-plumage',
}
METHODS = {'level-up':'level','machine':'tm','egg':'egg','tutor':'tutor',
           'reminder':'reminder','form-change':'form_change',
           'light-ball-egg':'egg'}

def read_csv(folder, name):
    with (folder/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def create_dataset(folder, existing):
    by_name={r['identifier']:int(r['id']) for r in read_csv(folder,'pokemon.csv')}
    pokemon_names={int(r['id']):r['identifier'] for r in read_csv(folder,'pokemon.csv')}
    move_ids={int(r['id']):r['identifier'] for r in read_csv(folder,'moves.csv')}
    names={int(r['move_id']):r['name'] for r in read_csv(folder,'move_names.csv') if r['local_language_id']=='9'}
    methods={int(r['id']):r['identifier'] for r in read_csv(folder,'pokemon_move_methods.csv')}
    groups={r['identifier']:int(r['id']) for r in read_csv(folder,'version_groups.csv')}
    if 'scarlet-violet' not in groups:raise ValueError('Scarlet/Violet absent from source version groups')
    vg=groups['scarlet-violet']
    machine_index=defaultdict(list)
    for r in read_csv(folder,'machines.csv'):
        if int(r['version_group_id'])==vg:
            machine_index[int(r['move_id'])].append(int(r['machine_number']))
    # Source may carry separate method records for the same move.
    move_rows=defaultdict(list)
    for r in read_csv(folder,'pokemon_moves.csv'):
        if int(r['version_group_id'])==vg:
            move_rows[int(r['pokemon_id'])].append(r)
    output=json.loads(json.dumps(existing))
    report={'populated':[], 'unresolved_pokemon':[], 'unresolved_moves':[], 'unresolved_methods':[], 'missing_machine_numbers':[]}
    for key, record in output['pokemon'].items():
        source_name=ALIASES.get(key,key)
        ident=by_name.get(source_name)
        if ident is None:
            report['unresolved_pokemon'].append({'key':key,'source_identifier':source_name})
            continue
        rows=move_rows.get(ident,[])
        if not rows:
            report['unresolved_pokemon'].append({'key':key,'source_identifier':source_name,'reason':'no Scarlet/Violet move rows'})
            continue
        parsed=defaultdict(list)
        for r in rows:
            move_id=int(r['move_id'])
            move=names.get(move_id)
            if not move:
                report['unresolved_moves'].append({'pokemon':key,'move_id':move_id,'slug':move_ids.get(move_id)})
                continue
            src_method=methods.get(int(r['pokemon_move_method_id']))
            method=METHODS.get(src_method)
            if method is None:
                report['unresolved_methods'].append({'pokemon':key,'move':move,'method':src_method})
                continue
            availability='excluded_egg_move' if method=='egg' else 'base_game' if method in ('level','tm','reminder','form_change') else 'unknown'
            common={'method':method,'availability':availability,
                    'supported_for_validation':method in ('level','tm','reminder','form_change'),
                    'supported_for_strategy':method in ('level','tm','reminder','form_change')}
            entries=[]
            if method=='level':
                entries=[{'level':int(r['level']),**common}]
            elif method=='tm':
                machine_numbers=machine_index.get(move_id,[])
                if not machine_numbers:
                    report['missing_machine_numbers'].append({'pokemon':key,'move':move})
                    entries=[{**common,'availability':'unknown','supported_for_strategy':False,'supported_for_validation':False}]
                else:
                    entries=[]
                    for number in sorted(set(machine_numbers)):
                        row_common=dict(common)
                        if number >= 172:
                            row_common['availability'] = ('dlc_teal_mask' if number <= 201 else 'dlc_indigo_disk')
                            row_common['supported_for_validation'] = False
                            row_common['supported_for_strategy'] = False
                        entries.append({'item':f'TM{number:03d}',**row_common})
            else:
                entries=[common]
            for entry in entries:
                if entry not in parsed[move]:parsed[move].append(entry)
        if not parsed:
            report['unresolved_pokemon'].append({'key':key,'reason':'all move rows unresolved'})
            continue
        # Original dataset is a non-verified skeleton; source rows replace placeholders.
        record['moves']={name:parsed[name] for name in sorted(parsed)}
        report['populated'].append({'key':key,'move_count':len(parsed)})
    output.update({'source':'PokeAPI/pokeapi CSV', 'version_group':'scarlet-violet',
        'source_urls':[BASE+x for x in FILES],
        'source_sha256':{x:hashlib.sha256((folder/x).read_bytes()).hexdigest() for x in FILES},
        'validation_status':'POPULATED_PENDING_INDEPENDENT_QC',
        'method_policy':'Egg and DLC-only methods excluded from automated recommendations; TM172-201 Teal Mask, TM202-229 Indigo Disk; TM entries require machine numbers.'})
    return output,report

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--csv-dir',type=Path,required=True)
    parser.add_argument('--download',action='store_true',help='download original CSVs from PokeAPI GitHub')
    parser.add_argument('--output',type=Path,default=ROOT/'data/learnsets_sv.json')
    parser.add_argument('--report',type=Path,default=ROOT/'audit_reports/paldea/pokeapi_import_report.json')
    args=parser.parse_args()
    args.csv_dir.mkdir(parents=True,exist_ok=True)
    if args.download:
        for filename in FILES:
            with urlopen(BASE+filename,timeout=90) as response:
                (args.csv_dir/filename).write_bytes(response.read())
    missing=[x for x in FILES if not (args.csv_dir/x).is_file()]
    if missing:parser.error('Missing required CSVs: '+', '.join(missing))
    existing=json.loads((ROOT/'data/learnsets_sv.json').read_text(encoding='utf-8'))
    output,report=create_dataset(args.csv_dir,existing)
    # No partial data write: each of the catalog records needs unambiguous matching.
    if report['unresolved_pokemon'] or report['unresolved_moves'] or report['unresolved_methods'] or report['missing_machine_numbers']:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        raise SystemExit('Source data has unresolved mappings; learnsets NOT overwritten. See '+str(args.report))
    if len(report['populated'])!=len(existing['pokemon']):
        raise SystemExit('Not all Pokémon populated; refusing to write incomplete output')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('Populated',len(report['populated']),'Pokémon records. QC remains pending.')

if __name__=='__main__':main()
