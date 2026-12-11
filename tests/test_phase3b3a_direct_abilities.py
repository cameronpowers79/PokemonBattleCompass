"""Deterministic SV damage effects, with Gen VIII isolation."""
import pytest
from copy import deepcopy
from engine.battle_context import BattleContext
from engine.calculations import (calculate_move_score, calculate_damage_range,
    calculate_offensive_multiplier, calculate_incoming_multiplier, resolve_move_for_matchup,
    get_relevant_attack_stat, get_relevant_defense_stat)
from engine.mechanics import get_direct_ability_power_multiplier, move_is_slicing, move_is_wind
from engine.tera_selection import battle_snapshot
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped
from ui.viewmodels.battle_compass_vm import load_reference_data, build_battle_compass_view_model

SV = BattleContext('Violet')
SW = BattleContext('Sword')

@pytest.mark.parametrize('ability,attack,modifier', [
    ('Earth Eater', move('Earthquake','Ground',100), 0),
    ('Well-Baked Body', move('Flamethrower','Fire',90,'Special'), 0),
    ('Wind Rider', move('Petal Blizzard','Grass',90), 0),
    ('Purifying Salt', move('Shadow Ball','Ghost',80,'Special'), .5),
])
def test_defensive_damage_rules(ability, attack, modifier):
    a=mon('Attacker','Water'); b=mon('Defender','Water',ability=ability)
    # Normal type would make Ghost immunity mask Purifying Salt.
    baseline=calculate_move_score(a,dict(b,Ability=''),attack,context=SV)
    assert baseline>0
    assert calculate_move_score(a,b,attack,context=SV)==pytest.approx(baseline*modifier)
    assert calculate_move_score(a,b,attack,context=SW)==pytest.approx(baseline)
    assert calculate_offensive_multiplier(a,b,attack,context=SV)==pytest.approx(calculate_offensive_multiplier(a,dict(b,Ability=''),attack,context=SV)*modifier)
    assert calculate_incoming_multiplier(a,b,attack,context=SV)==pytest.approx(calculate_offensive_multiplier(a,b,attack,context=SV))
    if modifier==0:
        assert calculate_damage_range(a,b,attack,context=SV)==(0,0)
    else:
        expected=calculate_damage_range(a,dict(b,Ability=''),attack,context=SV)
        actual=calculate_damage_range(a,b,attack,context=SV)
        assert all(abs(x-y*modifier)<=1 for x,y in zip(actual,expected))
    for bypass in (dict(a,Ability='Mold Breaker'),dict(a,Ability='Teravolt'),dict(a,Ability='Turboblaze')):
        assert calculate_move_score(bypass,b,attack,context=SV)==pytest.approx(baseline)
    bypass_move=dict(attack,IgnoresDefenderAbility=True)
    assert calculate_move_score(a,b,bypass_move,context=SV)==pytest.approx(baseline)
    # Context can come from either snapshot, even if only one is tagged.
    assert calculate_move_score(a,battle_snapshot(b,'Violet'),attack)==pytest.approx(baseline*modifier)

@pytest.mark.parametrize('ability,attack,sv,sw', [
    ('Sharpness',move('Psycho Cut','Psychic',70),1.5,1),
    ('Sharpness',move('Air Slash','Flying',75,'Special'),1.5,1),
    ('Sharpness',move('Dragon Claw','Dragon',80),1,1),
    ('Rocky Payload',move('Power Gem','Rock',80,'Special'),1.5,1),
    ("Dragon's Maw",move('Dragon Pulse','Dragon',85,'Special'),1.5,1.5),
    ("Dragon’s Maw",move('Dragon Pulse','Dragon',85,'Special'),1.5,1),
    ('Transistor',move('Thunderbolt','Electric',90,'Special'),1.3,1.5),
])
def test_power_modifiers(ability,attack,sv,sw):
    a=mon('Attacker','Normal',ability=ability); b=mon('Defender','Water')
    for ctx,mult in ((SV,sv),(SW,sw)):
        baseline=calculate_move_score(dict(a,Ability=''),b,attack,context=ctx)
        assert calculate_move_score(a,b,attack,context=ctx)==pytest.approx(baseline*mult)
        # Compare the actual formula path with an equivalent pre-adjusted power.
        assert calculate_damage_range(a,b,attack,context=ctx)==calculate_damage_range(dict(a,Ability=''),b,dict(attack,Power=attack['Power']*mult),context=ctx)
    assert calculate_move_score(a,battle_snapshot(b,'Violet'),attack)==pytest.approx(calculate_move_score(a,b,attack,context=SV))

@pytest.mark.parametrize('ability,category,owner,ratio', [
    ('Sword of Ruin','Physical','attacker',4/3),
    ('Beads of Ruin','Special','attacker',4/3),
    ('Tablets of Ruin','Physical','defender',.75),
    ('Vessel of Ruin','Special','defender',.75),
])
def test_ruin_abilities(ability,category,owner,ratio):
    a=mon('Attacker','Normal'); b=mon('Defender','Water')
    attack=move('Neutral','Normal',80,category)
    baseline=calculate_move_score(a,b,attack,context=SV)
    aa,bb=(dict(a,Ability=ability),b) if owner=='attacker' else (a,dict(b,Ability=ability))
    assert calculate_move_score(aa,bb,attack,context=SV)==pytest.approx(baseline*ratio)
    assert calculate_move_score(aa,bb,attack,context=SW)==pytest.approx(baseline)
    assert calculate_move_score(dict(a,Ability=ability),dict(b,Ability=ability),attack,context=SV)==pytest.approx(baseline)
    assert calculate_move_score(aa,bb,dict(attack,IgnoresDefenderAbility=True),context=SV)==pytest.approx(baseline*ratio)
    opposite=dict(attack,Category='Special' if category=='Physical' else 'Physical')
    assert calculate_move_score(aa,bb,opposite,context=SV)==pytest.approx(calculate_move_score(a,b,opposite,context=SV))
    refa,refb=(a,dict(b,**{('DEF' if category=='Physical' else 'SPD'):75})) if owner=='attacker' else (dict(a,**{('ATK' if category=='Physical' else 'SPA'):90}),b)
    assert calculate_damage_range(aa,bb,attack,context=SV)==calculate_damage_range(refa,refb,attack,context=SV)


def test_ruin_custom_stat_moves():
    a=mon('Attacker','Normal',ability='Sword of Ruin'); b=mon('Defender','Water',ability='Beads of Ruin')
    assert get_relevant_defense_stat(b,move('Psyshock','Psychic',80,'Special',DamageMethod='TargetDEFasSPD'),attacker=a,context=SV)==75
    assert get_relevant_attack_stat(a,move('Body Press','Fighting',80,DamageMethod='UseDEF'),target=dict(b,Ability='Sword of Ruin'),context=SV)==100  # same ability exemption
    assert get_relevant_attack_stat(dict(a,Ability=''),move('Body Press','Fighting',80,DamageMethod='UseDEF'),target=dict(b,Ability='Sword of Ruin'),context=SV)==100
    assert get_relevant_attack_stat(dict(a,Ability=''),move('Body Press','Fighting',80,DamageMethod='UseDEF'),target=dict(b,Ability='Tablets of Ruin'),context=SV)==75
    assert get_relevant_attack_stat(dict(a,Ability='Tablets of Ruin'),move('Foul Play','Dark',95,DamageMethod='TargetATK'),target=b,context=SV)==120
    assert get_relevant_attack_stat(dict(a,Ability=''),move('Foul Play','Dark',95,DamageMethod='TargetATK'),target=dict(b,Ability='Tablets of Ruin'),context=SV)==90


def test_galvanize_stab_immunity_and_tera_blast():
    a=mon('Golem','Electric',ability='Galvanize',tera='Normal'); b=mon('Defender','Water')
    attack=move('Tackle','Normal',40)
    electric=dict(attack,Type='Electric',Power=48)
    before=deepcopy((a,b,attack))
    resolved=resolve_move_for_matchup(a,b,attack,context=SV)
    assert resolved['Type']=='Electric' and resolved['_galvanized']
    assert resolve_move_for_matchup(a,b,resolved,context=SV)==resolved
    assert calculate_move_score(a,b,resolved,context=SV)==pytest.approx(calculate_move_score(dict(a,Ability=''),b,electric,context=SV))
    assert calculate_damage_range(a,b,attack,context=SV)==calculate_damage_range(dict(a,Ability=''),b,electric,context=SV)
    assert calculate_move_score(a,dict(b,Type1='Ground'),attack,context=SV)==0
    assert calculate_move_score(a,dict(b,Ability='Volt Absorb'),attack,ability_rules=[{'Ability':'Volt Absorb','Effect':'Immunity','TargetType':'Electric','Modifier':0}],context=SV)==0
    assert resolve_move_for_matchup(a,b,attack,context=SW)['Type']=='Normal'
    blast=move('Tera Blast','Normal',80,'Special')
    active=BattleContext('Violet',attacker_terastallized=True)
    assert resolve_move_for_matchup(a,b,blast,context=SV)['Type']=='Electric'
    active_blast=resolve_move_for_matchup(a,b,blast,context=active)
    assert active_blast['Type']=='Normal' and not active_blast.get('_galvanized')
    assert get_direct_ability_power_multiplier(a,active_blast,context=active)==1
    assert get_direct_ability_power_multiplier(a,resolve_move_for_matchup(a,b,blast,context=SV),context=SV)==1.2
    assert resolve_move_for_matchup(a,b,move('Growl','Normal',0,'Status'),context=SV)['Type']=='Normal'
    assert (a,b,attack)==before


def test_move_classes_and_weather_ball_conversion():
    assert move_is_slicing(move('Bitter Blade','Fire')) and move_is_slicing(move('Air Cutter','Flying'))
    assert not move_is_slicing(move('Metal Claw','Steel'))
    assert move_is_wind(move('Air Cutter','Flying')) and not move_is_wind(move('Air Slash','Flying'))
    assert not move_is_wind(move('Sandstorm','Rock',0,'Status'))
    a=mon('Golem','Electric',ability='Galvanize'); b=mon('Defender','Water')
    ball=move('Weather Ball','Normal',50,'Special')
    assert calculate_move_score(a,b,ball,weather_override='Rain',context=SV)==calculate_move_score(dict(a,Ability=''),b,ball,weather_override='Rain',context=SV)


def test_live_vm_uses_actual_bombirdier_and_orthworm():
    refs=load_reference_data('Violet')
    bomb=next(r for r in refs['opponents'] if r['Pokemon']=='Bombirdier' and r['Trainer']=='Bombirdier')
    rock=move('Rock Throw','Rock',50)
    target=mon('Tester','Normal')
    assert calculate_move_score(bomb,target,rock,context=SV)==pytest.approx(calculate_move_score(dict(bomb,Ability=''),target,rock,context=SV)*1.5)
    worm=next(r for r in refs['opponents'] if r['Pokemon']=='Orthworm' and r['Trainer']=='Orthworm')
    p=equipped(mon('Tester','Ground'),move('Earthquake','Ground',100),move('Flamethrower','Fire',90,'Special'))
    p['MemberID']='tester'
    model=build_battle_compass_view_model(team_data=[p],opponent=worm,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet')
    assert model.recommendation.best_move['Move']=='Flamethrower'
    assert any('Earth Eater' in n.text and 'Earthquake' in n.text for n in model.recommendation.battle_notes)


def test_wind_rider_notes_and_mold_breaker_warning():
    from engine.notes import build_durability_reason, get_ability_bypass_note
    from engine.data_loader import load_json
    rules=load_json('ability_rules')
    a=battle_snapshot(mon('Attacker','Water'),'Violet')
    b=battle_snapshot(mon('Brambleghast','Grass',ability='Wind Rider'),'Violet')
    heat=move('Heat Wave','Fire',95,'Special'); flame=move('Flamethrower','Fire',90,'Special')
    assert 'Wind Rider blocks Heat Wave' in build_durability_reason(b,a,rules,[heat,flame])
    assert calculate_move_score(a,b,heat,context=SV)==0
    assert calculate_move_score(a,b,flame,context=SV)>0
    assert 'bypasses Wind Rider' in get_ability_bypass_note(attacker=dict(a,Ability='Mold Breaker'),defender=b,move=heat,ability_rules=rules)['text']


def test_galvanize_vm_and_tera_floor():
    # Converted low-power moves qualify for an active matching Tera Type.
    a=equipped(mon('Alolan Golem','Rock','Electric',tera='Electric',ability='Galvanize'),move('Tackle','Normal',40))
    a['MemberID']='golem'
    b=equipped(mon('Opponent','Water'),move('Water Gun','Water',40,'Special'))
    refs=load_reference_data('Violet')
    model=build_battle_compass_view_model(team_data=[a],opponent=b,items=[],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet',terastallized_member_id='golem')
    assert model.recommendation.best_move['Type']=='Electric'
    attack=move('Tackle','Normal',40)
    tera=BattleContext('Violet',attacker_terastallized=True)
    # 40 * 1.2 < 60, so the Tera minimum applies once, not on top of 1.2.
    expected=calculate_move_score(dict(a,Ability=''),b,dict(attack,Type='Electric',Power=60),context=tera)
    assert calculate_move_score(a,b,attack,context=tera)==pytest.approx(expected)
    assert calculate_move_score(a,b,attack,context=SV)<expected
