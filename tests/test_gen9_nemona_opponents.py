import json
from pathlib import Path
from engine.game_support import matches_game
from engine.base_stats_registry import base_stats_for_id
DATA=Path(__file__).resolve().parents[1]/'data'
def load(n):return json.loads((DATA/n).read_text(encoding='utf-8'))
def rows():return [r for r in load('opponents.json') if r['Trainer']=='Nemona' and r['BattleOrder']<=6]
def test_story_variants():
    rs=rows(); assert len(rs)==32
    for starter,ace in [('Sprigatito','Quaquaval'),('Fuecoco','Meowscarada'),('Quaxly','Skeledirge')]:
        for order,size in enumerate([1,2,3,4,4,6],1):
            team=sorted((r for r in rs if r['BattleOrder']==order and r.get('PlayerStarter') in (None,starter)),key=lambda r:r['Slot'])
            assert [r['Slot'] for r in team]==list(range(1,size+1))
            assert sum(r['TeraType'] is not None for r in team)==(order!=1)
            if order==2:assert team[-1]['Pokemon']=='Pawmi' and team[-1]['TeraType']=='Electric'
            if order>=3:assert team[-1]['TeraType']==team[-1]['Type1']
            if order>=4:assert team[-1]['Pokemon']==ace

def test_reference_and_game_isolation():
    ms={m['Move']:m for m in load('moves.json')}; ab=load('abilities_registry_sv.json')['pokemon']
    for r in rows():
        assert all(matches_game(r,g) for g in ('Scarlet','Violet')) and not any(matches_game(r,g) for g in ('Sword','Shield'))
        p=r['Pokemon'].lower(); assert {k:r[k] for k in ('HP','ATK','DEF','SPA','SPD','SPE')}==base_stats_for_id(p,game='Violet')
        assert r['Ability'] in ab[p]['normal']+[ab[p]['hidden']]
        for i in range(1,5):
            k=f'Move{i}'; m=ms[r[k]] if r[k] else dict(Type=None,Category=None,Power=0,Accuracy=100)
            assert all(r[k+f]==m[f] for f in ('Type','Category','Power','Accuracy'))

def test_representative_source_details():
    rs=rows(); assert [r['Battle'] for r in rs if r.get('PlayerStarter')=='Sprigatito']==['Cabo Poco','South Province (Area One)','Third Gym','Fifth Gym','Seventh Gym','Mesagoza']
    assert any(r['Pokemon']=='Lycanroc' and r['SPE']==112 and r['Ability']=='Sand Rush' for r in rs)
    assert any(r['BattleOrder']==5 and r['Pokemon']=='Pawmot' and r['Level']==42 for r in rs)
    assert any(r['BattleOrder']==6 and r['Pokemon']=='Orthworm' and r['Ability']=='Earth Eater' and r['Move3']=='Earthquake' for r in rs)
