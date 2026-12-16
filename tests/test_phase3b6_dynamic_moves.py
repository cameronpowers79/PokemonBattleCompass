from copy import deepcopy
import pytest
from engine.battle_context import BattleContext
from engine.calculations import calculate_move_score, calculate_damage_range, resolve_move_for_matchup, get_moves
from engine.generation_references import move_references
from engine.tera_selection import battle_snapshot
from engine.team_coverage import team_coverage
from engine.data_loader import load_json
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped
from ui.viewmodels.battle_compass_vm import _screen_damage_max

SV=BattleContext('Violet')
ACTIVE=BattleContext('Violet',attacker_terastallized=True)
REF={m['Move']:m for m in move_references('Violet')}

@pytest.mark.parametrize('breed,secondary,expected',[('Combat','', 'Fighting'),('Blaze','Fire','Fire'),('Aqua','Water','Water')])
def test_raging_bull(breed,secondary,expected):
    a=mon(f'Tauros (Paldea {breed})','Fighting',secondary,tera='Ghost'); b=mon('Target','Normal'); m=REF['Raging Bull']; before=deepcopy((a,b,m))
    assert resolve_move_for_matchup(a,b,m,context=SV)['Type']==expected
    assert resolve_move_for_matchup(a,b,m,context=ACTIVE)['Type']==expected
    assert (a,b,m)==before
    assert resolve_move_for_matchup(mon('Tauros','Normal'),b,m,context=SV)['Type']=='Normal'
    assert resolve_move_for_matchup(a,b,m,context=BattleContext('Sword'))['Type']=='Normal'

@pytest.mark.parametrize('typ',['Fire','Electric','Psychic','Ghost'])
def test_revelation_dance_reversible(typ):
    a=mon('Oricorio',typ,'Flying',tera='Water'); b=mon('Target','Ground'); m=REF['Revelation Dance']
    first=resolve_move_for_matchup(a,b,m,context=SV)
    second=resolve_move_for_matchup(a,b,first,context=ACTIVE)
    assert first['Type']==typ and second['Type']=='Water'
    assert resolve_move_for_matchup(a,b,second,context=SV)['Type']==typ

@pytest.mark.parametrize('name,typ,weak,neutral,immune',[('Collision Course','Fighting','Steel','Water','Ghost'),('Electro Drift','Electric','Water','Normal','Ground')])
def test_super_effective_bonus(name,typ,weak,neutral,immune):
    a=mon('User',typ); m=REF[name]; normal=dict(m,Move='Control')
    for t,mult in [(weak,5461/4096),(neutral,1),(immune,0)]:
        b=mon('Target',t)
        assert calculate_move_score(a,b,m,context=SV)==pytest.approx(calculate_move_score(a,b,normal,context=SV)*mult)
        assert calculate_damage_range(a,b,m,context=SV)==calculate_damage_range(a,b,dict(normal,Power=100*mult),context=SV) if mult else calculate_damage_range(a,b,m,context=SV)==(0,0)
    b=mon('Target',neutral,tera=weak)
    ctx=BattleContext('Scarlet',defender_terastallized=True)
    assert calculate_move_score(a,b,m,context=ctx)==pytest.approx(calculate_move_score(a,b,normal,context=ctx)*5461/4096)
    assert calculate_move_score(a,b,m,context=BattleContext('Sword'))==calculate_move_score(a,b,normal,context=BattleContext('Sword'))

def test_double_shock_active_typing():
    a=mon('Pawmot','Electric','Fighting',tera='Fighting'); b=mon('Target','Water'); m=REF['Double Shock']
    assert calculate_move_score(a,b,m,context=SV)>0
    assert calculate_move_score(a,b,m,context=ACTIVE)==0
    assert calculate_damage_range(a,b,m,context=ACTIVE)==(None,None)
    assert calculate_move_score(dict(a,TeraType='Electric'),b,m,context=ACTIVE)>0
    assert calculate_move_score(dict(a,Type1='Normal'),b,m,context=SV)==0

def test_actual_opponents_and_screen():
    rows=load_json('opponents'); b=battle_snapshot(mon('Target','Normal'),'Violet')
    for r in rows:
        if r.get('Pokemon') not in {'Tauros (Paldea Blaze)','Tauros (Paldea Aqua)','Oricorio (Pom-Pom)'}: continue
        a=battle_snapshot(r,'Violet'); m=next(m for m in get_moves(a,list(REF.values())) if m['Move'] in {'Raging Bull','Revelation Dance'})
        assert m['Type']==(r['Type2'] if m['Move']=='Raging Bull' else r['Type1'])
        if m['Move']=='Raging Bull':
            assert _screen_damage_max(a,b,m,{'Reflect'},[],[])==_screen_damage_max(a,b,m,set(),[],[])

def test_team_coverage_uses_breed_and_primary_type():
    a=equipped(mon('Tauros (Paldea Blaze)','Fighting','Fire'),REF['Raging Bull']); b=equipped(mon('Oricorio','Electric','Flying'),REF['Revelation Dance'])
    result=team_coverage([a,b],load_json('type_chart'),list(REF.values()),gen9=True)
    assert result['planned_attacks']==2
    assert not result['warnings']


def test_type_booster_recommendation():
    from engine.item_recommendations import recommend_held_items
    from engine.generation_references import modeled_items
    a=equipped(mon('Tauros (Paldea Blaze)','Fighting','Fire'),REF['Raging Bull'])
    recs=recommend_held_items(pokemon=a,moves_data=list(REF.values()),items_data=modeled_items('Violet'),gen9=True)
    assert 'Charcoal' in {r.item for r in recs}
    assert 'Silk Scarf' not in {r.item for r in recs}


def test_actual_matchup_and_caveats():
    from engine.calculations import evaluate_team_matchups
    a=battle_snapshot(equipped(mon('Koraidon','Fighting','Dragon'),REF['Collision Course']),'Violet')
    b=battle_snapshot(equipped(mon('Opponent','Steel'),REF['Rage Fist'],REF['Ruination']),'Violet')
    result=evaluate_team_matchups([a],b,[],[],list(REF.values()))[0]
    assert result['Best Move']=='Collision Course'
    text=' '.join(n['text'] for n in result['Battle Notes'])
    assert 'additional super-effective power bonus' in text
    assert 'prior hits are not tracked' in text
    assert 'remaining target HP' in text


def test_naturally_active_coverage_does_not_assume_tera():
    a=equipped(mon('Oricorio','Electric','Flying',tera='Ghost'),REF['Revelation Dance'])
    result=team_coverage([a],load_json('type_chart'),list(REF.values()),gen9=True)
    assert result['offensive']['Water']['best_multiplier']==2
    assert result['offensive']['Normal']['best_multiplier']==1
