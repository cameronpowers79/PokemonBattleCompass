"""Gen IX item power, hit-count, contact, recommendation, and lifecycle regression."""
from copy import deepcopy
import pytest
from engine.battle_context import BattleContext
from engine.calculations import (calculate_move_score, calculate_damage_range,
    calculate_offensive_multiplier, resolve_move_for_matchup, evaluate_team_matchups,
    punching_glove_score_multiplier, get_moves)
from engine.mechanics import (move_is_punching, move_has_variable_two_to_five_hits,
    get_direct_ability_power_multiplier, modeled_hit_count, get_item_hit_multiplier)
from engine.item_recommendations import recommend_held_items
from engine.tera_selection import battle_snapshot
from engine.strategy_capabilities import _opponent_has_contact_move, _attrition_profile
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped
from ui.viewmodels.battle_compass_vm import load_reference_data, _contact_punishment_plan, build_battle_compass_view_model

SV = BattleContext('Violet')
SW = BattleContext('Sword')

def held(p, item):
    return dict(p, **{'Held Item':item})

def sv(p):
    return battle_snapshot(p, 'Violet')

@pytest.fixture(scope='module')
def refs():
    return load_reference_data('Violet')

@pytest.fixture(scope='module')
def lookup(refs):
    return {m['Move']:m for m in refs['moves_data']}


def score(a,b,m,refs,ctx=SV):
    return calculate_move_score(a,b,m,refs['items'],refs['ability_rules'],context=ctx)


def damage(a,b,m,refs,ctx=SV):
    return calculate_damage_range(a,b,m,refs['items'],refs['ability_rules'],context=ctx)


def test_reference_catalogs_are_generation_specific(refs, lookup):
    sw=load_reference_data('Sword')
    swlookup={m['Move']:m for m in sw['moves_data']}
    assert {i['Item'] for i in refs['items']} - {i['Item'] for i in sw['items']} == {'Punching Glove','Loaded Dice'}
    assert len(refs['items'])==36 and len(sw['items'])==39
    for name in ('Bullet Seed','Rock Blast','Icicle Spear','Arm Thrust','Water Shuriken','Pin Missile','Scale Shot'):
        assert (lookup[name]['MinHits'],lookup[name]['MaxHits'],lookup[name]['Hits'])==(2,5,3)
    assert (swlookup['Rock Blast']['Hits'], swlookup['Rock Blast']['MinHits'], swlookup['Rock Blast']['MaxHits']) == (3,2,5)
    assert lookup['Double Kick']['Hits']==2 and 'MinHits' not in lookup['Double Kick']
    for item in ('Booster Energy','Ability Shield','Clear Amulet','Covert Cloak','Mirror Herb'):
        assert item not in {i['Item'] for i in refs['items']}


@pytest.mark.parametrize('name', ['Drain Punch','Jet Punch','Headlong Rush','Rage Fist','Ice Hammer'])
def test_glove_power_iron_fist_and_copy(name,refs,lookup):
    attack=lookup[name]
    a=mon('User',attack['Type']); b=mon('Target','Water')
    if attack['Type']=='Water': b['Type1']='Normal'
    glove=held(a,'Punching Glove')
    before=deepcopy((a,b,glove,attack))
    assert move_is_punching(attack)
    assert score(glove,b,attack,refs)==pytest.approx(score(a,b,attack,refs)*1.1)
    # Compare the damage formula with the effective per-hit BP rather than
    # multiplying an already rounded damage range.
    assert damage(glove,b,attack,refs)==damage(a,b,dict(attack,Power=attack['Power']*1.1),refs)
    assert score(dict(glove,Ability='Iron Fist'),b,attack,refs)==pytest.approx(score(a,b,attack,refs)*1.32)
    assert score(glove,b,attack,refs,SW)==score(a,b,attack,refs,SW)
    resolved=resolve_move_for_matchup(glove,b,attack,context=SV)
    assert resolved['MakesContact'] is False
    assert resolve_move_for_matchup(glove,b,resolved,context=SV)==resolved
    assert resolve_move_for_matchup(a,b,resolved,context=SV)==resolve_move_for_matchup(a,b,attack,context=SV)
    assert (a,b,glove,attack)==before


@pytest.mark.parametrize('name', ['Sucker Punch','Double Shock','Close Combat','Bite'])
def test_glove_does_not_match_names_or_all_contact(name,refs,lookup):
    a=mon('User','Dark'); b=mon('Target','Normal'); attack=lookup[name]
    assert not move_is_punching(attack)
    assert score(held(a,'Punching Glove'),b,attack,refs)==score(a,b,attack,refs)
    assert resolve_move_for_matchup(held(a,'Punching Glove'),b,attack,context=SV)['MakesContact']==attack['MakesContact']


def test_glove_contact_and_fluffy_and_tough_claws(refs,lookup):
    a=mon('User','Fighting'); b=mon('Target','Normal',ability='Fluffy'); attack=lookup['Drain Punch']
    glove=held(a,'Punching Glove')
    assert score(glove,b,attack,refs)==pytest.approx(score(a,b,attack,refs)*2.2)
    assert calculate_offensive_multiplier(glove,b,attack,refs['items'],refs['ability_rules'],context=SV)==2
    claws=dict(a,Ability='Tough Claws')
    neutral=dict(b,Ability='')
    assert score(claws,neutral,attack,refs)==pytest.approx(score(a,neutral,attack,refs)*1.3)
    assert score(held(claws,'Punching Glove'),neutral,attack,refs)==pytest.approx(score(a,neutral,attack,refs)*1.1)
    assert punching_glove_score_multiplier(held(claws,'Punching Glove'),neutral,attack,refs['items'],refs['ability_rules'],context=SV)==pytest.approx(1.1/1.3)
    # Fluffy's Fire vulnerability remains independent of the contact flag.
    fire=lookup['Fire Punch']
    assert score(glove,b,fire,refs)==pytest.approx(score(glove,neutral,fire,refs)*2)


def test_glove_respects_tera_floor_and_priority(refs,lookup):
    a=mon('User','Fighting',tera='Fighting'); b=mon('Target','Normal')
    ctx=BattleContext('Violet',attacker_terastallized=True)
    punch=move('Power-Up Punch','Fighting',40,MakesContact=True)
    glove=held(a,'Punching Glove')
    assert score(glove,b,punch,refs,ctx)==score(a,b,punch,refs,ctx)
    assert punching_glove_score_multiplier(glove,b,punch,refs['items'],refs['ability_rules'],context=ctx)==pytest.approx(1)
    assert damage(glove,b,punch,refs,ctx)==damage(a,b,punch,refs,ctx)
    assert score(glove,b,lookup['Mach Punch'],refs,ctx)==pytest.approx(score(a,b,lookup['Mach Punch'],refs,ctx)*1.1)


@pytest.mark.parametrize('name',['Bullet Seed','Rock Blast','Icicle Spear','Arm Thrust','Water Shuriken','Scale Shot'])
def test_loaded_dice_changes_hit_count_not_per_hit_power(name,refs,lookup):
    attack=lookup[name]; a=mon('User',attack['Type']); b=mon('Target','Normal')
    dice=held(a,'Loaded Dice'); before=deepcopy((a,b,dice,attack))
    assert move_has_variable_two_to_five_hits(attack)
    assert modeled_hit_count(a,attack,refs['items'],context=SV)==3
    assert modeled_hit_count(dice,attack,refs['items'],context=SV)==4.5
    assert score(dice,b,attack,refs)==pytest.approx(score(a,b,attack,refs)*1.5)
    assert damage(dice,b,attack,refs)==pytest.approx(tuple(v*1.5 for v in damage(a,b,attack,refs)))
    assert get_item_hit_multiplier(dice,attack,refs['items'],context=SV)==1.5
    assert score(dice,b,attack,refs,SW)==score(a,b,attack,refs,SW)
    assert (a,b,dice,attack)==before


@pytest.mark.parametrize('name',['Double Kick','Dragon Darts','Triple Dive','Triple Kick','Triple Axel','Population Bomb','Tackle','Beat Up'])
def test_loaded_dice_does_not_boost_other_move_classes(name,refs,lookup):
    attack=lookup[name]; a=mon('User','Normal'); b=mon('Target','Water')
    assert not move_has_variable_two_to_five_hits(attack)
    assert get_item_hit_multiplier(held(a,'Loaded Dice'),attack,refs['items'],context=SV)==1
    assert score(held(a,'Loaded Dice'),b,attack,refs)==score(a,b,attack,refs)
    assert damage(held(a,'Loaded Dice'),b,attack,refs)==damage(a,b,attack,refs)


def test_skill_link_and_tera_multistrike_no_floor(refs,lookup):
    a=mon('User','Grass',tera='Grass'); b=mon('Target','Normal'); attack=lookup['Bullet Seed']
    linked=dict(a,Ability='Skill Link'); dice=held(linked,'Loaded Dice')
    assert modeled_hit_count(linked,attack,refs['items'],context=SV)==5
    assert modeled_hit_count(dice,attack,refs['items'],context=SV)==5
    assert score(linked,b,attack,refs)==pytest.approx(score(a,b,attack,refs)*5/3)
    assert score(dice,b,attack,refs)==score(linked,b,attack,refs)
    # The new average cannot make a low-power multistrike eligible for Tera's floor.
    ctx=BattleContext('Violet',attacker_terastallized=True)
    rock=lookup['Rock Blast']; rockuser=mon('User','Rock',tera='Rock')
    assert score(rockuser,b,rock,refs,ctx)==pytest.approx(score(rockuser,b,rock,refs)*2/1.5)
    assert score(held(rockuser,'Loaded Dice'),b,rock,refs,ctx)==pytest.approx(score(rockuser,b,rock,refs,ctx)*1.5)


def test_my_team_recommendations_use_same_classes(refs,lookup):
    def recs(*names,ability=''):
        p=equipped(mon('User','Normal',ability=ability),*(lookup[n] for n in names))
        return {r.item:r for r in recommend_held_items(pokemon=p,moves_data=refs['moves_data'],items_data=refs['items'])}
    rec=recs('Drain Punch','Icicle Spear','Tackle')
    assert 'Punching Glove' in rec and 'Loaded Dice' in rec
    assert 'Drain Punch' in rec['Punching Glove'].reasons[0]
    assert '4.5' in rec['Loaded Dice'].reasons[0]
    assert 'Tough Claws' in ' '.join(recs('Drain Punch',ability='Tough Claws')['Punching Glove'].reasons)
    assert not {'Punching Glove','Loaded Dice'} & set(recs('Sucker Punch','Double Kick','Population Bomb'))
    assert 'Loaded Dice' not in recs('Bullet Seed',ability='Skill Link')


def test_actual_matchup_item_breakdown_and_notes(refs,lookup):
    a=sv(equipped(mon('User','Grass'),lookup['Bullet Seed'])); b=sv(equipped(mon('Enemy','Water'),lookup['Tackle']))
    a['MemberID']='a'
    base=evaluate_team_matchups([a],b,refs['items'],refs['ability_rules'],refs['moves_data'])[0]
    boosted=evaluate_team_matchups([held(a,'Loaded Dice')],b,refs['items'],refs['ability_rules'],refs['moves_data'])[0]
    assert boosted['Item Boosted'] and boosted['Item Multiplier']==1.5
    assert boosted['Base MoveScore']==base['Best MoveScore']
    assert boosted['Best MoveScore']==pytest.approx(base['Best MoveScore']*1.5,abs=.02)
    assert boosted['Item Bonus Amount']==pytest.approx(boosted['Best MoveScore']-base['Best MoveScore'],abs=.02)
    model=build_battle_compass_view_model(team_data=[held(a,'Loaded Dice')],opponent=b,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet')
    assert model.recommendation.item_boosted and model.recommendation.item_multiplier==1.5
    assert 'Loaded Dice' in str(model.recommendation)


def test_glove_suppresses_contact_notes_and_strategy_projection(refs,lookup):
    a=sv(equipped(mon('User','Fighting'),lookup['Drain Punch']))
    b=sv(equipped(mon('Enemy','Normal',ability='Rough Skin'),lookup['Tackle']))
    b=held(b,'Rocky Helmet')
    def notes(p):
        row=evaluate_team_matchups([p],b,refs['items'],refs['ability_rules'],refs['moves_data'])[0]
        return str(row)
    assert 'will trigger Rocky Helmet' in notes(a)
    assert 'will trigger Rough Skin' in notes(a)
    boosted=notes(held(a,'Punching Glove'))
    assert 'will trigger Rocky Helmet' not in boosted and 'will trigger Rough Skin' not in boosted
    assert 'Punching Glove prevents' in boosted
    # A contact-punishing plan must not assume a glove-wearing opponent's punch makes contact.
    poison=sv(equipped(mon('User','Poison'),lookup['Baneful Bunker'],lookup['Venoshock']))
    poison.update(MemberID='a',HP=1000)
    enemy=sv(equipped(mon('Enemy','Water'),lookup['Drain Punch']))
    matchups=[{'MemberID':'a','Best Move':'Venoshock','Ratio':2}]
    args=(matchups,refs['moves_data'],refs['items'],refs['ability_rules'])
    assert _contact_punishment_plan([poison],enemy,*args) is not None
    assert _opponent_has_contact_move(enemy,lookup)
    glove=held(enemy,'Punching Glove')
    assert not _opponent_has_contact_move(glove,lookup)
    assert not get_moves(glove,refs['moves_data'])[0]['MakesContact']
    assert _contact_punishment_plan([poison],glove,*args) is None
    assert _attrition_profile(poison,glove,{},lookup)[1] < _attrition_profile(poison,enemy,{},lookup)[1]


def test_arven_cloyster_incoming_multistrike(refs,lookup):
    cloyster=next(r for r in refs['opponents'] if r['Trainer']=='Arven' and r['Pokemon']=='Cloyster')
    assert cloyster['Ability']=='Skill Link'
    target=mon('User','Grass')
    for attack in get_moves(cloyster,refs['moves_data']):
        if attack['Move'] in ('Icicle Spear','Rock Blast'):
            assert score(cloyster,target,attack,refs)==pytest.approx(score(dict(cloyster,Ability=''),target,attack,refs)*5/3)
            assert modeled_hit_count(cloyster,attack,refs['items'],context=SV)==5


def test_glove_score_breakdown_includes_actual_contact_benefit(refs,lookup):
    a=sv(equipped(mon('User','Fighting'),lookup['Drain Punch'])); a['MemberID']='a'
    b=sv(equipped(mon('Enemy','Normal',ability='Fluffy'),lookup['Tackle']))
    base=evaluate_team_matchups([a],b,refs['items'],refs['ability_rules'],refs['moves_data'])[0]
    boosted=evaluate_team_matchups([held(a,'Punching Glove')],b,refs['items'],refs['ability_rules'],refs['moves_data'])[0]
    assert boosted['Item Boosted'] and boosted['Item Multiplier']==2.2
    assert boosted['Base MoveScore']==base['Best MoveScore']
    assert boosted['Best MoveScore']==pytest.approx(base['Best MoveScore']*2.2,abs=.02)
