import json
from pathlib import Path
from engine.game_support import matches_game
from engine.base_stats_registry import base_stats_for_id
DATA=Path(__file__).resolve().parents[1]/'data'
def load(n):return json.loads((DATA/n).read_text(encoding='utf-8'))
def rows():return [r for r in load('opponents.json') if 'HPMultiplier' in r and r['Game'] in ('Scarlet','Violet','Scarlet and Violet') and r['Trainer'] in ('Klawf','Bombirdier','Orthworm','Great Tusk','Iron Treads','Dondozo','Tatsugiri')]
def test_titan_stages_and_versions():
    rs=rows(); assert len(rs)==13
    for name in ('Klawf','Bombirdier','Orthworm','Great Tusk','Iron Treads','Dondozo'):
        a,b=sorted((r for r in rs if r['Trainer']==name),key=lambda r:r['BattleOrder'])
        assert [a['Battle'],b['Battle']]==[name+' Stage 1',name+' Stage 2']
        assert [a['HPMultiplier'],b['HPMultiplier']]==[1,2]
        assert a['Level']==b['Level'] and a['HP']==b['HP']
        assert all(a[f'Move{i}']==b[f'Move{i}'] for i in range(1,4))
        assert b['Move4']==('Order Up' if name=='Dondozo' else a['Move4'])
    for game in ('Scarlet','Violet'):
        valid=[r for r in rs if matches_game(r,game)]
        assert len(valid)==11
        assert not any(r['Pokemon']==('Iron Treads' if game=='Scarlet' else 'Great Tusk') for r in valid)
    assert not any(matches_game(r,g) for r in rs for g in ('Sword','Shield'))
def test_titan_reference_fields():
    ms={m['Move']:m for m in load('moves.json')}; ab=load('abilities_registry_sv.json')['pokemon']
    for r in rows():
        key=r['Pokemon'].lower().replace(' ','_')
        assert {k:r[k] for k in ('HP','ATK','DEF','SPA','SPD','SPE')}==base_stats_for_id(key,game='Violet')
        assert r['Ability'] in ab[key]['normal']+[ab[key]['hidden']]
        assert r['Slot']==1 and r['TeraType'] is None
        for i in range(1,5):
            k=f'Move{i}'; m=ms[r[k]] if r[k] else dict(Type=None,Category=None,Power=0,Accuracy=100)
            assert all(r[k+f]==m[f] for f in ('Type','Category','Power','Accuracy'))
def test_titan_source_examples():
    rs=rows(); t=next(r for r in rs if r['Pokemon']=='Tatsugiri'); assert t['Level']==57 and t['HPMultiplier']==1 and t['Move4']=='Dragon Pulse'
    assert all(r['Ability']=='Rocky Payload' and r['Level']==20 for r in rs if r['Pokemon']=='Bombirdier')
    assert all(r['Ability']=='Earth Eater' and r['Level']==29 for r in rs if r['Pokemon']=='Orthworm')
