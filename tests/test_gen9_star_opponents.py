import json
from pathlib import Path
from engine.game_support import matches_game
from engine.base_stats_registry import base_stats_for_id
DATA=Path(__file__).resolve().parents[1]/'data'
def load(n): return json.loads((DATA/n).read_text(encoding='utf-8'))
def rows(): return [r for r in load('opponents.json') if r['Trainer'] in ('Giacomo','Mela','Atticus','Ortega','Eri') and r['Game']=='Scarlet and Violet']
def test_star_rosters():
    rs=rows(); assert len(rs)==42
    for trainer,squad,count in [('Giacomo','Segin',2),('Mela','Schedar',2),('Atticus','Navi',4),('Ortega','Ruchbah',4),('Eri','Caph',5)]:
        for order,n in [(1,count),(2,5)]:
            team=[r for r in rs if r['Trainer']==trainer and r['BattleOrder']==order]
            assert [r['Slot'] for r in team]==list(range(1,n+1))
            assert all(r['Battle']==squad+' Squad Base' and r['TeraType'] is None for r in team)
            assert [r['Pokemon'] for r in team if r.get('FixedStats')]==([squad+' Starmobile'] if order==1 else [])
    assert all(matches_game(r,'Scarlet') and matches_game(r,'Violet') and not matches_game(r,'Sword') and not matches_game(r,'Shield') for r in rs)
def test_star_fixed_stats():
    expected={'Segin Starmobile':('Dark','Intimidate',20,160,36,47,35,38,129),'Schedar Starmobile':('Fire','Speed Boost',26,204,49,60,29,51,128),'Navi Starmobile':('Poison','Toxic Debris',32,252,60,80,50,70,130),'Ruchbah Starmobile':('Fairy','Misty Surge',50,380,90,120,70,90,132),'Caph Starmobile':('Fighting','Stamina',56,408,95,120,80,85,131)}
    fixed=[r for r in rows() if r.get('FixedStats')]; assert len(fixed)==5
    for r in fixed:
        assert tuple(r[k] for k in ('Type1','Ability','Level','HP','ATK','DEF','SPA','SPD','SPE'))==expected[r['Pokemon']]
        assert r['StatusImmune'] is True and r['Type2'] is None
    assert not any(r.get('StatusImmune') for r in rows() if not r.get('FixedStats'))
def test_star_references():
    ms={m['Move']:m for m in load('moves.json')}; ab=load('abilities_registry_sv.json')['pokemon']
    for r in rows():
        if not r.get('FixedStats'):
            key=r['Pokemon'].lower(); assert {k:r[k] for k in ('HP','ATK','DEF','SPA','SPD','SPE')}==base_stats_for_id(key,game='Violet')
            assert r['Ability'] in ab[key]['normal']+[ab[key]['hidden']]
        for i in range(1,5):
            k=f'Move{i}'; m=ms[r[k]] if r[k] else dict(Type=None,Category=None,Power=0,Accuracy=100)
            assert all(r[k+f]==m[f] for f in ('Type','Category','Power','Accuracy'))
