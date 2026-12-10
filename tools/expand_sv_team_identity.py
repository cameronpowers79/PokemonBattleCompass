"""Expand tracker-only default/regional species using PokéAPI CSVs.
Not a battle catalog importer; deliberately excludes nonregional alternate forms
unless already curated. Requires same pokemon.csv and pokemon_moves.csv used
for learnset population, plus pokemon_types.csv and pokemon_species_names.csv.
"""
import argparse
import csv
import json
from pathlib import Path
from urllib.request import urlretrieve

ROOT=Path(__file__).resolve().parents[1]
BASE='https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/'
TYPES='Normal Fighting Flying Poison Ground Rock Bug Ghost Steel Fire Water Grass Electric Psychic Ice Dragon Dark Fairy'.split()
REGIONS={'alola':'Alolan','galar':'Galarian','hisui':'Hisuian','paldea':'Paldean'}

def expand(csv_dir, existing, protected):
    def rows(name):
        with (csv_dir/name).open(encoding='utf-8',newline='') as f:
            return list(csv.DictReader(f))
    pokemon=rows('pokemon.csv')
    legal={r['pokemon_id'] for r in rows('pokemon_moves.csv') if r['version_group_id']=='25'}
    names={r['pokemon_species_id']:r['name'] for r in rows('pokemon_species_names.csv') if r['local_language_id']=='9'}
    types={}
    for r in rows('pokemon_types.csv'):
        if 1<=int(r['type_id'])<=18:
            types.setdefault(r['pokemon_id'],[]).append((int(r['slot']),TYPES[int(r['type_id'])-1]))
    out=dict(existing)
    represented={r['source_id'] for r in out.values()}
    reserved={x.casefold() for x in protected}|{x.casefold() for x in out}
    for r in pokemon:
        pid,identifier=r['id'],r['identifier']
        if pid not in legal or identifier in represented: continue
        if r['is_default']=='1':
            label=names.get(r['species_id'])
        elif identifier.rsplit('-',1)[-1] in REGIONS:
            label=REGIONS[identifier.rsplit('-',1)[-1]]+' '+names[r['species_id']]
        else:
            continue
        if not label or label.casefold() in reserved: continue
        pair=[t for _,t in sorted(types.get(pid,[]))]
        if not 1<=len(pair)<=2: raise ValueError(f'Missing natural types for {identifier}')
        out[label]={'source_id':identifier,'types':pair}
        reserved.add(label.casefold()); represented.add(identifier)
    return dict(sorted(out.items()))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv-dir',type=Path,default=ROOT/'pokeapi_csv')
    parser.add_argument('--download',action='store_true')
    args=parser.parse_args()
    if args.download:
        args.csv_dir.mkdir(parents=True,exist_ok=True)
        for name in ('pokemon_types.csv','pokemon_species_names.csv'):
            if not (args.csv_dir/name).exists(): urlretrieve(BASE+name,args.csv_dir/name)
    path=ROOT/'data/pokemon_team_extra_sv.json'
    existing=json.loads(path.read_text(encoding='utf-8'))
    catalog=json.loads((ROOT/'data/learnsets_sv.json').read_text(encoding='utf-8'))['pokemon']
    protected={row['name'] for row in catalog.values()}
    # Existing Paldea names and curated entries remain authoritative.
    updated=expand(args.csv_dir,existing['pokemon'],protected)
    existing['pokemon']=updated
    existing['source']+='; expanded from PokéAPI pokemon_types.csv and pokemon_species_names.csv'
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(existing,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); tmp.replace(path)
    print(f'{len(updated)} supplemental tracker labels; no Journey or battle catalog modified.')

if __name__=='__main__': main()
