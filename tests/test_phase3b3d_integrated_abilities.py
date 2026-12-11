"""Cross-feature regressions discovered during the combined ability audit."""
import pytest
from copy import deepcopy
from engine.battle_context import BattleContext
from engine.calculations import calculate_move_score, calculate_damage_range
from engine.status_protection import status_block_reason
from engine.strategy_capabilities import _attrition_profile
from engine.tera_selection import battle_snapshot
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped
from ui.viewmodels.battle_compass_vm import load_reference_data, _contact_punishment_plan

SV = BattleContext('Violet')

def sv(p): return battle_snapshot(p, 'Violet')

@pytest.fixture(scope='module')
def refs(): return load_reference_data('Violet')

@pytest.mark.parametrize('ability', ['Good as Gold','Armor Tail','Dazzling','Queenly Majesty'])
def test_own_setup_and_field_moves_not_blocked(refs, ability):
    a=sv(mon('User','Normal',ability='Prankster'))
    b=sv(mon('Target','Dark',ability=ability))
    lookup={m['Move']:m for m in refs['moves_data']}
    for name in ('Swords Dance','Iron Defense','Recover','Reflect','Protect','Haze','Toxic Spikes','Tailwind'):
        assert not status_block_reason(a,b,lookup[name]), name
    assert status_block_reason(a,b,lookup['Toxic'],'poison')


def test_sound_status_and_bypass(refs):
    lookup={m['Move']:m for m in refs['moves_data']}
    a=sv(mon('User','Normal')); b=sv(mon('Target','Water',ability='Soundproof'))
    for name in ('Screech','Sing','Supersonic'):
        assert status_block_reason(a,b,lookup[name])
        assert not status_block_reason(dict(a,Ability='Mold Breaker'),b,lookup[name])
        assert not status_block_reason(dict(a,Ability='Mycelium Might'),b,lookup[name])
    assert not status_block_reason(a,b,lookup['Toxic'],'poison')


def test_starmobile_contact_plan_not_poison(refs):
    lookup={m['Move']:m for m in refs['moves_data']}
    a=sv(equipped(mon('User','Poison'),lookup['Baneful Bunker'],lookup['Venoshock']))
    a.update(MemberID='a',HP=1000)
    b=sv(equipped(mon('Target','Water'),lookup['Tackle']))
    matchups=[{'MemberID':'a','Best Move':'Venoshock','Ratio':2}]
    args=(matchups,refs['moves_data'],refs['items'],refs['ability_rules'])
    assert _contact_punishment_plan([a],b,*args) is not None
    immune=dict(b,StatusImmune=True)
    assert _contact_punishment_plan([a],immune,*args) is None
    # Ordinary protection remains valuable, but no poison-punishment bonus.
    assert _attrition_profile(a,b,{},lookup)[1] == _attrition_profile(a,immune,{},lookup)[1]+1
    assert 'contact punishment' not in _attrition_profile(a,immune,{},lookup)[2]
    assert _attrition_profile(a,immune,{},lookup)[0]=='Baneful Bunker'
    assert _contact_punishment_plan([a],dict(b,Ability='Purifying Salt'),*args) is None


def test_tera_ability_and_priority_interactions():
    a=mon('User','Ground',tera='Electric',ability='Galvanize')
    b=mon('Target','Water',tera='Ground',ability='Armor Tail')
    quick=move('Quick Attack','Normal',40,Priority=1)
    active=BattleContext('Violet',True,True)
    before=deepcopy((a,b,quick))
    assert calculate_move_score(a,b,quick,context=active)==0
    assert calculate_damage_range(a,b,quick,context=active)==(0,0)
    assert calculate_move_score(a,b,dict(quick,Priority=0),context=active)==0
    assert calculate_move_score(a,b,dict(quick,Priority=0),context=BattleContext('Violet',True,False))>0
    assert calculate_move_score(dict(a,Ability='Mold Breaker'),b,quick,context=active)>0
    assert (a,b,quick)==before


def test_ruin_and_tera_immunity_and_power():
    a=mon('User','Dark',tera='Ghost',ability='Sword of Ruin')
    b=mon('Target','Water',tera='Normal',ability='Purifying Salt')
    attack=move('Shadow Claw','Ghost',70)
    ctx=BattleContext('Violet',True,False)
    baseline=calculate_move_score(dict(a,Ability=''),dict(b,Ability=''),attack,context=ctx)
    assert calculate_move_score(a,b,attack,context=ctx)==pytest.approx(baseline*4/3*.5)
    assert calculate_move_score(a,b,attack,context=BattleContext('Violet',True,True))==0
