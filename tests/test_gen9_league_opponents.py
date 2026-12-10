import json
from pathlib import Path
from engine.game_support import matches_game
from engine.base_stats_registry import base_stats_for_id

DATA=Path(__file__).resolve().parents[1]/'data'
def load(name): return json.loads((DATA/name).read_text(encoding='utf-8'))
def rows(): return [r for r in load('opponents.json') if r['Game']=='Scarlet and Violet' and r['Battle']=='Pokémon League']

def test_league_rosters():
    expected={'Rika':(57,'Ground','Whiscash,Camerupt,Donphan,Dugtrio,Clodsire'),'Poppy':(58,'Steel','Copperajah,Magnezone,Bronzong,Corviknight,Tinkaton'),'Larry':(59,'Flying','Tropius,Oricorio (Pom-Pom),Altaria,Staraptor,Flamigo'),'Hassel':(60,'Dragon','Noivern,Haxorus,Dragalge,Flapple,Baxcalibur'),'Geeta':(61,'Rock','Espathra,Gogoat,Veluza,Avalugg,Kingambit,Glimmora')}
    assert len(rows())==26
    for trainer,(level,tera,roster) in expected.items():
        team=[r for r in rows() if r['Trainer']==trainer]; names=roster.split(',')
        assert [r['Pokemon'] for r in team]==names
        assert [r['Slot'] for r in team]==list(range(1,len(names)+1))
        assert [r['Level'] for r in team]==[level]*(len(names)-1)+[level+1]
        assert [r['TeraType'] for r in team]==[None]*(len(names)-1)+[tera]
        assert all(r['BattleOrder']==(3 if trainer=='Larry' else 1) for r in team)
        assert all(matches_game(r,'Scarlet') and matches_game(r,'Violet') and not matches_game(r,'Sword') and not matches_game(r,'Shield') for r in team)

def test_league_reference_data():
    ms={m['Move']:m for m in load('moves.json')}; ab=load('abilities_registry_sv.json')['pokemon']
    for r in rows():
        pid='oricorio' if r['Pokemon']=='Oricorio (Pom-Pom)' else r['Pokemon'].lower()
        assert {k:r[k] for k in ('HP','ATK','DEF','SPA','SPD','SPE')}==base_stats_for_id(pid,game='Violet')
        assert r['Ability'] in ab[pid]['normal']+[ab[pid]['hidden']]
        for i in range(1,5):
            k=f'Move{i}'; m=ms[r[k]] if r[k] else dict(Type=None,Category=None,Power=0,Accuracy=100)
            expected_type={'Revelation Dance':'Electric','Tera Blast':'Rock'}.get(r[k],m['Type'])
            assert r[k+'Type']==expected_type
            assert all(r[k+f]==m[f] for f in ('Category','Power','Accuracy'))
    assert sum(bool(r[f'Move{i}']) for r in rows() for i in range(1,5))==103

def test_league_special_cases():
    oricorio=next(r for r in rows() if r['Pokemon']=='Oricorio (Pom-Pom)')
    assert (oricorio['Type1'],oricorio['Type2'],oricorio['Move1'],oricorio['Move1Type'])==('Electric','Flying','Revelation Dance','Electric')
    glimmora=next(r for r in rows() if r['Pokemon']=='Glimmora')
    assert (glimmora['Type1'],glimmora['Type2'],glimmora['TeraType'],glimmora['Move1'],glimmora['Move1Type'])==('Rock','Poison','Rock','Tera Blast','Rock')
    bax=next(r for r in rows() if r['Pokemon']=='Baxcalibur')
    assert bax['Move4'] is None
    assert len([r for r in load('opponents.json') if r['Trainer']=='Larry' and r['Battle']=='Medali Gym'])==8
