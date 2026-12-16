"""Cross-generation strike counts, per-hit power, special approximations and real matchups."""
from copy import deepcopy
from functools import lru_cache
import pytest
from engine.battle_context import BattleContext
from engine.calculations import (calculate_move_score, calculate_damage_range,
    get_moves, evaluate_team_matchups, resolve_move_for_matchup)
from engine.mechanics import (modeled_hit_count, multistrike_navigation_text,
    accuracy_dependent_strikes)
from engine.generation_references import move_references
from engine.data_loader import load_json
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped
from ui.viewmodels.battle_compass_vm import load_reference_data

VARIABLE = 'Arm Thrust,Barrage,Bone Rush,Bullet Seed,Comet Punch,Double Slap,Fury Attack,Fury Swipes,Icicle Spear,Pin Missile,Rock Blast,Scale Shot,Spike Cannon,Tail Slap,Water Shuriken'.split(',')
FIXED = dict.fromkeys('Bonemerang,Double Hit,Double Iron Bash,Double Kick,Dragon Darts,Dual Chop,Dual Wingbeat,Gear Grind,Twin Beam,Twineedle'.split(','), 2)
FIXED.update({'Surging Strikes':3, 'Triple Dive':3})
GAMES = ('Sword','Shield','Scarlet','Violet')
RULES = load_json('ability_rules')
RAW = {m['Move']:m for m in load_json('moves')}

@lru_cache(maxsize=4)
def game_refs(game):
    return load_reference_data(game)


@pytest.fixture(params=GAMES, scope="module")
def refs(request):
    game = request.param
    ref = game_refs(game)
    return BattleContext(game), ref, {m['Move']:m for m in ref['moves_data']}


def score(a,b,m,ctx,items=()):
    return calculate_move_score(a,b,m,items,RULES,context=ctx)


def damage(a,b,m,ctx,items=()):
    return calculate_damage_range(a,b,m,items,RULES,context=ctx)


def single(m, power=None):
    return dict(m, Move='Independent strike', Hits=1, Power=m['Power'] if power is None else power, MinHits=None, MaxHits=None)


def test_variable_catalog_and_abilities_all_generations(refs):
    ctx, ref, lookup = refs
    for name in VARIABLE:
        m=lookup[name]; a=mon('User',m['Type']); b=mon('Target','Normal')
        if m['Type']=='Ghost': b['Type1']='Water'
        before=deepcopy((a,b,m))
        assert RAW[name]['Hits']==3
        assert (m['Hits'],m['MinHits'],m['MaxHits'])==(3,2,5)
        assert modeled_hit_count(a,m,ref['items'],context=ctx)==3
        assert modeled_hit_count(dict(a,Ability='Skill Link'),m,ref['items'],context=ctx)==5
        assert score(a,b,m,ctx)==pytest.approx(3*score(a,b,single(m),ctx))
        assert score(dict(a,Ability='Skill Link'),b,m,ctx)==pytest.approx(5*score(a,b,single(m),ctx))
        assert damage(a,b,m,ctx)==pytest.approx(tuple(3*v for v in damage(a,b,single(m),ctx)))
        assert damage(dict(a,Ability='Skill Link'),b,m,ctx)==pytest.approx(tuple(5*v for v in damage(a,b,single(m),ctx)))
        dice=dict(a, **{'Held Item':'Loaded Dice'})
        # Even when deliberately passed the SV item record in Galar, no benefit.
        assert modeled_hit_count(dice,m,game_refs('Violet')['items'],context=ctx)==(4.5 if ctx.mechanics_family=='sv' else 3)
        assert (a,b,m)==before


def test_fixed_catalog_and_per_strike_damage(refs):
    ctx, ref, lookup=refs
    for name,count in FIXED.items():
        m=lookup[name]; a=mon('User',m['Type']); b=mon('Target','Normal')
        assert RAW[name]['Hits']==m['Hits']==count
        assert 'MinHits' not in m
        assert modeled_hit_count(dict(a,Ability='Skill Link'),m,context=ctx)==count
        assert score(a,b,m,ctx)==pytest.approx(count*score(a,b,single(m),ctx))
        assert damage(a,b,m,ctx)==pytest.approx(tuple(count*v for v in damage(a,b,single(m),ctx)))
        # Verify the actual party/opponent extraction, not just raw records.
        extracted=get_moves(equipped(a,m),ref['moves_data'])[0]
        assert extracted['Hits']==count
        assert score(a,b,extracted,ctx)==score(a,b,m,ctx)


def test_technician_per_hit_power(refs):
    ctx, ref, lookup=refs
    for name in ['Rock Blast','Double Iron Bash','Dual Wingbeat','Triple Axel','Triple Kick','Population Bomb']:
        m=lookup[name]; a=mon('User',m['Type']); b=mon('Target','Normal')
        assert score(dict(a,Ability='Technician'),b,m,ctx)==pytest.approx(1.5*score(a,b,m,ctx))


@pytest.mark.parametrize('name,count', [('Triple Kick',3),('Triple Axel',3),('Population Bomb',10)])
def test_accuracy_dependent_strikes(name,count,refs):
    ctx, ref, lookup=refs; m=lookup[name]; a=mon('User',m['Type']); b=mon('Target','Normal')
    factors=[1]*count if name=='Population Bomb' else [1,2,3]
    weights=[.9**i for i in range(count)]
    for ability,target in [('',b),('Skill Link',b),('No Guard',b),('',dict(b,Ability='No Guard'))]:
        user=dict(a,Ability=ability)
        probabilities=[1]*count if ability or target.get('Ability') else weights
        individual=[single(m,m['Power']*factor) for factor in factors]
        assert score(user,target,m,ctx)==pytest.approx(sum(score(user,target,s,ctx)*w for s,w in zip(individual,probabilities)))
        values=[damage(user,target,s,ctx) for s in individual]
        assert damage(user,target,m,ctx)==pytest.approx(tuple(sum(v[i]*w for v,w in zip(values,probabilities)) for i in range(2)))
    assert modeled_hit_count(a,m,context=ctx)==pytest.approx(sum(weights))
    assert 'Up to' in multistrike_navigation_text(m,gen9=ctx.mechanics_family=='sv')
    assert score(dict(a, **{'Held Item':'Loaded Dice'}),b,m,ctx,ref['items'])==score(a,b,m,ctx,ref['items'])


def test_tera_floor_excludes_multistrike():
    ctx=BattleContext('Violet',attacker_terastallized=True)
    for name in ['Rock Blast','Dual Wingbeat','Triple Axel','Triple Kick','Population Bomb','Surging Strikes']:
        m=RAW[name]; a=mon('User',m['Type'],tera=m['Type']); b=mon('Target','Normal')
        assert score(a,b,m,ctx)==pytest.approx(score(a,b,m,BattleContext('Violet'))*2/1.5)


def test_max_moves_not_multiplied():
    ctx=BattleContext('Sword'); a=mon('User','Rock',ability='Skill Link'); b=mon('Target','Normal')
    assert all(m['Hits']==(0 if m['Category']=='Status' else 1) for n,m in RAW.items() if n.startswith(('Max ','G-Max ')))
    m=dict(RAW['Max Rockfall'],Power=130)
    assert modeled_hit_count(a,m,context=ctx)==1
    assert score(a,b,m,ctx)==score(a,b,single(m),ctx)
    assert damage(a,b,m,ctx)==damage(a,b,single(m),ctx)


def test_real_galar_opponents_and_notes():
    ref=game_refs('Sword'); ctx=BattleContext('Sword'); lookup={m['Move']:m for m in ref['moves_data']}
    target=equipped(mon('User','Normal'),lookup['Tackle']); target['MemberID']='a'
    gigalith=next(r for r in ref['opponents'] if r['Trainer']=='Raihan' and r['Pokemon']=='Gigalith')
    rock=next(m for m in get_moves(gigalith,ref['moves_data']) if m['Move']=='Rock Blast')
    assert rock['Hits']==3
    assert score(gigalith,target,rock,ctx)==pytest.approx(3*score(gigalith,target,single(rock),ctx))
    hitmontop=next(r for r in ref['opponents'] if r['Trainer']=='Bea' and r['Pokemon']=='Hitmontop')
    kick=next(m for m in get_moves(hitmontop,ref['moves_data']) if m['Move']=='Triple Kick')
    assert sum(f*w for f,w in accuracy_dependent_strikes(hitmontop,kick,target))==pytest.approx(5.23)
    linked=equipped(mon('User','Rock',ability='Skill Link'),lookup['Rock Blast']); linked['MemberID']='a'
    row=evaluate_team_matchups([linked],target,ref['items'],ref['ability_rules'],ref['moves_data'])[0]
    assert 'Skill Link guarantees five hits' in str(row)


def test_reference_wording_and_beat_up_scope():
    m=RAW['Rock Blast']
    assert '2–5' in multistrike_navigation_text(m)
    assert 'Loaded Dice' not in multistrike_navigation_text(m)
    assert 'Loaded Dice' in multistrike_navigation_text(m,gen9=True)
    assert 'not modeled' in multistrike_navigation_text(RAW['Beat Up'])
    assert RAW['Beat Up']['Power']==0
    assert score(mon('User','Dark'),mon('Target','Normal'),RAW['Beat Up'],BattleContext('Sword'))==0
