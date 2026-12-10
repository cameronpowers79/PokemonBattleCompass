import json
from pathlib import Path
from engine.game_support import matches_game
from engine.base_stats_registry import base_stats_for_id
DATA=Path(__file__).resolve().parents[1]/'data'
def load(n):return json.loads((DATA/n).read_text(encoding='utf-8'))
def rows():return [r for r in load('opponents.json') if r['Trainer'] in {'Arven','Clavell','Penny','AI Sada','AI Turo'} and r['Game'] in {'Scarlet','Violet','Scarlet and Violet'} and r['Battle']!='Academy Ace Tournament']
def test_story_rosters():
    rr=rows(); assert len(rr)==37
    for trainer,order,names,tera in [('Arven',1,'Skwovet',None),('Arven',2,'Greedent,Cloyster,Scovillain,Toedscruel,Garganacl,Mabosstiff','Dark'),('Penny',1,'Umbreon,Vaporeon,Jolteon,Flareon,Leafeon,Sylveon','Fairy'),('AI Sada',1,'Slither Wing,Scream Tail,Brute Bonnet,Flutter Mane,Sandy Shocks,Roaring Moon',None),('AI Turo',1,'Iron Moth,Iron Bundle,Iron Hands,Iron Jugulis,Iron Thorns,Iron Valiant',None)]:
        team=[r for r in rr if r['Trainer']==trainer and r['BattleOrder']==order]; assert [r['Pokemon'] for r in team]==names.split(','); assert [r['Slot'] for r in team]==list(range(1,len(team)+1)); assert [r['TeraType'] for r in team]==[None]*(len(team)-1)+[tera]
        for r in team:
            assert matches_game(r,'Scarlet')==(trainer!='AI Turo'); assert matches_game(r,'Violet')==(trainer!='AI Sada'); assert not matches_game(r,'Sword') and not matches_game(r,'Shield')
    assert all('Booster Energy' in r['Notes'] for r in rr if r['Pokemon'] in {'Roaring Moon','Iron Valiant'})
def test_clavell_variants():
    for starter,names,tera in [('Sprigatito','Amoonguss,Gyarados,Skeledirge','Fire'),('Fuecoco','Houndoom,Amoonguss,Quaquaval','Water'),('Quaxly','Gyarados,Houndoom,Meowscarada','Grass')]:
        team=sorted([r for r in rows() if r['Trainer']=='Clavell' and r.get('PlayerStarter',starter)==starter],key=lambda r:r['Slot']); assert [r['Slot'] for r in team]==list(range(1,7)); assert [r['Pokemon'] for r in team]==('Oranguru,Abomasnow,Polteageist,'+names).split(','); assert [r['Level'] for r in team]==[60]*5+[61]; assert [r['TeraType'] for r in team]==[None]*5+[tera]
def test_story_reference_data():
    ms={m['Move']:m for m in load('moves.json')}; ab=load('abilities_registry_sv.json')['pokemon']
    for r in rows():
        pid=r['Pokemon'].lower().replace(' ','_'); assert {k:r[k] for k in ('HP','ATK','DEF','SPA','SPD','SPE')}==base_stats_for_id(pid,game='Violet'); assert r['Ability'] in ab[pid]['normal']+[ab[pid]['hidden']]
        for i in range(1,5):
            k=f'Move{i}'; m=ms[r[k]] if r[k] else dict(Type=None,Category=None,Power=0,Accuracy=100); assert all(r[k+f]==m[f] for f in ('Type','Category','Power','Accuracy'))
    assert sum(bool(r[f'Move{i}']) for r in rows() for i in range(1,5))==147
