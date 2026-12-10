import json
from pathlib import Path
from engine.game_support import matches_game
from engine.base_stats_registry import base_stats_for_id
DATA=Path(__file__).resolve().parents[1]/'data'
def load(name): return json.loads((DATA/name).read_text(encoding='utf-8'))
def rows(): return [r for r in load('opponents.json') if r['Battle']=='Academy Ace Tournament']
EXPECTED={
'Arven':(3,67,'Dark','Greedent,Cloyster,Scovillain,Toedscruel,Garganacl,Mabosstiff'),
'Penny':(2,69,'Fairy','Umbreon,Vaporeon,Jolteon,Flareon,Leafeon,Sylveon'),
'Jacq':(1,65,'Psychic','Arcanine,Lurantis,Swalot,Mudsdale,Slowbro,Farigiraf'),
'Dendra':(1,65,'Fighting','Falinks,Tauros (Paldea Blaze),Tauros (Paldea Aqua),Medicham,Hawlucha,Hariyama'),
'Geeta':(2,69,'Rock','Espathra,Gogoat,Veluza,Avalugg,Kingambit,Glimmora'),
'Hassel':(2,67,'Dragon','Noivern,Haxorus,Dragalge,Flapple,Dragonite,Baxcalibur'),
'Miriam':(1,65,'Poison','Hypno,Pincurchin,Sawsbuck,Glalie,Eelektross,Toxapex'),
'Raifort':(1,65,'Ghost','Zoroark,Seviper,Grumpig,Lumineon,Scizor,Gengar'),
'Saguaro':(1,65,'Fairy','Pachirisu,Froslass,Alomomola,Vespiquen,Goodra,Hatterene'),
'Salvatore':(1,65,'Electric','Honchkrow,Persian,Palossand,Glaceon,Gothitelle,Raichu'),
'Tyme':(1,65,'Rock','Lycanroc,Lycanroc (Midnight),Drednaw,Stonjourner,Coalossal,Garganacl')}
def check_team(team,order,level,tera,names):
    assert [r['Slot'] for r in team]==list(range(1,7))
    assert [r['Pokemon'] for r in team]==names.split(',')
    assert [r['Level'] for r in team]==[level]*5+[level+1]
    assert [r['TeraType'] for r in team]==[None]*5+[tera]
    assert all(r['BattleOrder']==order for r in team)
def test_tournament_rosters():
    rr=rows(); assert len(rr)==86
    assert {r['Trainer'] for r in rr}==set(EXPECTED)|{'Clavell','Nemona'}
    for t,(order,lv,tera,names) in EXPECTED.items():
        check_team([r for r in rr if r['Trainer']==t],order,lv,tera,names)
    assert all(matches_game(r,'Scarlet') and matches_game(r,'Violet') and not matches_game(r,'Sword') and not matches_game(r,'Shield') for r in rr)
def test_tournament_starter_variants():
    for starter,nemona,nt,clavell,ct in [('Sprigatito','Quaquaval','Water','Amoonguss,Gyarados,Skeledirge','Fire'),('Fuecoco','Meowscarada','Grass','Houndoom,Amoonguss,Quaquaval','Water'),('Quaxly','Skeledirge','Fire','Gyarados,Houndoom,Meowscarada','Grass')]:
        for t,order,lv,tera,names in [('Nemona',7,71,nt,'Lycanroc,Goodra,Dudunsparce,Orthworm,Pawmot,'+nemona),('Clavell',2,65,ct,'Oranguru,Abomasnow,Polteageist,'+clavell)]:
            team=sorted([r for r in rows() if r['Trainer']==t and r.get('PlayerStarter') in (None,starter)],key=lambda r:r['Slot'])
            check_team(team,order,lv,tera,names)
def test_tournament_references():
    ms={m['Move']:m for m in load('moves.json')}; ab=load('abilities_registry_sv.json')['pokemon']
    for r in rows():
        pid=r['Pokemon'].lower().replace(' (','_').replace(')','').replace(' ','_')
        stats={k:r[k] for k in ('HP','ATK','DEF','SPA','SPD','SPE')}
        if pid=='lycanroc_midnight':
            assert list(stats.values())==[85,115,75,55,75,82] and r['Ability']=='Keen Eye'
        else:
            assert stats==base_stats_for_id(pid,game='Violet')
            assert r['Ability'] in ab[pid]['normal']+[ab[pid]['hidden']]
        for i in range(1,5):
            k=f'Move{i}'; m=ms[r[k]]
            typ=r['Type2'] if r[k]=='Raging Bull' else r['TeraType'] if r[k]=='Tera Blast' else m['Type']
            assert r[k+'Type']==typ
            assert all(r[k+f]==m[f] for f in ('Category','Power','Accuracy'))
    assert sum(bool(r[f'Move{i}']) for r in rows() for i in range(1,5))==344
