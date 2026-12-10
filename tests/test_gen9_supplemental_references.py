import csv
import json
from pathlib import Path
import shutil
import pytest
from engine.gen9_data import load_sv_catalogs, load_sv_supplemental, Gen9DataError
from tools.populate_gen9_supplemental_references import targets, build_learnsets, build, OUTPUT

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data'
CSV = ROOT/'pokeapi_csv'


def test_target_scope_and_existing_csv_learnsets():
    mapping = targets(DATA)
    assert len(mapping) == 380
    assert not set(mapping) & set(json.loads((DATA/'learnsets_sv.json').read_text())['pokemon'])
    for key in ('weezing-galar','duraludon','eternatus','lycanroc-midnight','oricorio-pom-pom','meowstic-female'):
        assert key in mapping
    if not (CSV/'pokemon_moves.csv').exists(): pytest.skip('local source CSVs unavailable')
    _, learnsets, unknown = build_learnsets(CSV, DATA)
    assert len(learnsets['pokemon']) == 380
    assert sum(len(r['moves']) for r in learnsets['pokemon'].values()) == 21827
    assert 'Electro Shot' in unknown
    for row in learnsets['pokemon'].values():
        for methods in row['moves'].values():
            for method in methods:
                if method['method']=='egg' or method['availability'].startswith('dlc_') or method.get('reference_block'):
                    assert not method['supported_for_strategy'] and not method['supported_for_validation']


def test_full_import_and_optional_merge_with_synthetic_stats_and_abilities(tmp_path):
    # Test fixture only: synthetic stats/abilities deliberately not shipped as game data.
    if not (CSV/'pokemon_moves.csv').exists(): pytest.skip('local source CSVs unavailable')
    folder=tmp_path/'csv'; folder.mkdir()
    from tools.populate_gen9_learnsets_pokeapi import FILES
    for name in FILES: shutil.copyfile(CSV/name,folder/name)
    wanted={r['source_id'] for r in targets(DATA).values()}
    with (folder/'pokemon.csv').open() as f:
        ids=[r['id'] for r in csv.DictReader(f) if r['identifier'] in wanted]
    (folder/'pokemon_stats.csv').write_text('pokemon_id,stat_id,base_stat,effort\n'+''.join(f'{pid},{stat},50,0\n' for pid in ids for stat in range(1,7)))
    (folder/'pokemon_abilities.csv').write_text('pokemon_id,ability_id,is_hidden,slot\n'+''.join(f'{pid},1,0,1\n{pid},2,1,3\n' for pid in ids))
    (folder/'ability_names.csv').write_text('ability_id,local_language_id,name\n1,9,Static\n2,9,Levitate\n')
    bundle=build(folder,DATA)
    assert len(bundle['base_stats'])==380
    assert bundle['abilities']['pokemon']['weezing-galar']=={'normal':['Static'],'hidden':'Levitate'}
    dest=tmp_path/'data'; dest.mkdir()
    for name in ('learnsets_sv.json','pokemon_base_stats_sv.json','pokemon_base_stats_swsh.json','abilities_registry_sv.json'):
        shutil.copyfile(DATA/name,dest/name)
    (dest/OUTPUT).write_text(json.dumps(bundle),encoding='utf-8')
    known={r['Move'] for r in json.loads((DATA/'moves.json').read_text())}
    assert len(load_sv_catalogs(dest)['learnsets']['pokemon'])==414
    assert len(load_sv_catalogs(dest,include_supplemental=True,known_moves=known)['learnsets']['pokemon'])==794
    bundle['base_stats'].pop()
    (dest/OUTPUT).write_text(json.dumps(bundle),encoding='utf-8')
    with pytest.raises(Gen9DataError): load_sv_supplemental(dest)
