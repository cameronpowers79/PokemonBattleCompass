"""SV status/priority eligibility and strategy integration regressions."""
import pytest
from engine.battle_context import BattleContext
from engine.calculations import calculate_move_score, calculate_damage_range, calculate_offensive_multiplier
from engine.status_protection import status_block_reason, mycelium_last
from engine.strategy_capabilities import _direct_poison_sources, _toxic_spikes_can_poison, _conditional_poison_move_score, _attrition_profile
from engine.tera_selection import battle_snapshot
from ui.viewmodels.battle_compass_vm import load_reference_data, build_battle_compass_view_model, _status_applicable, _status_speed_analysis
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped

SV = BattleContext('Violet')
SW = BattleContext('Sword')

def sv(p): return battle_snapshot(p, 'Violet')
def status(name, typ='Normal', effect=None, **kw):
    return dict(Move=name, Type=typ, Category='Status', Power=0, Accuracy=100, Priority=0, StatusEffect=effect, **kw)

@pytest.mark.parametrize('ability', ['Armor Tail', 'Dazzling', 'Queenly Majesty'])
def test_priority_damage_and_bypass(ability):
    a=mon('User','Normal'); b=mon('Target','Water',ability=ability)
    m=move('Quick Attack','Normal',40,Priority=1)
    assert calculate_move_score(a,b,m,context=SV)==0
    assert calculate_damage_range(a,b,m,context=SV)==(0,0)
    assert calculate_offensive_multiplier(a,b,m,context=SV)==0
    assert calculate_move_score(a,b,m,context=SW)>0
    assert calculate_move_score(dict(a,Ability='Mold Breaker'),b,m,context=SV)>0
    assert calculate_move_score(a,b,dict(m,Priority=0),context=SV)>0
    assert calculate_move_score(a,b,move('Grassy Glide','Grass',55,Priority=1),context=SV)>0
    assert status_block_reason(dict(a,Ability='Prankster'),b,status('Toxic','Poison','Poison'),'poison',context=SV)
    assert not status_block_reason(dict(a,Ability='Prankster'),b,status('Toxic Spikes','Poison'),targeted=False,context=SV)

@pytest.mark.parametrize('ability,effect,name', [('Purifying Salt','poison','Toxic'),('Thermal Exchange','burn','Will-O-Wisp'),('Comatose','sleep','Spore'),('Good as Gold','poison','Toxic')])
def test_status_guards(ability,effect,name):
    a=mon('User','Normal'); b=mon('Target','Water',ability=ability)
    m=status(name,effect=effect)
    assert status_block_reason(a,b,m,effect,context=SV)
    bypass=dict(a,Ability='Mycelium Might')
    assert bool(status_block_reason(bypass,b,m,effect,context=SV)) == (ability=='Comatose')
    assert mycelium_last(bypass,b,m,SV)
    assert not mycelium_last(bypass,b,move('Tackle','Normal',40),SV)


def test_good_as_gold_is_not_blanket_status_immunity():
    a=sv(mon('User','Normal')); b=sv(mon('Target','Water',ability='Good as Gold'))
    assert status_block_reason(a,b,status('Screech'))
    assert status_block_reason(a,b,status('Strength Sap'))
    assert not status_block_reason(a,b,status('Haze'))
    assert not status_block_reason(a,b,status('Toxic Spikes'),targeted=False)
    assert not status_block_reason(a,b,move('Nuzzle','Electric',20),'paralysis')
    assert not status_block_reason(a,b,status('Baneful Bunker'),'poison',targeted=False)
    assert _toxic_spikes_can_poison(b)


def test_comatose_hex_and_nonbypassable_status():
    a=mon('User','Ghost',ability='Mold Breaker'); b=mon('Target','Water',ability='Comatose')
    hexmove=move('Hex','Ghost',65,'Special')
    assert calculate_move_score(a,b,hexmove,context=SV)==pytest.approx(2*calculate_move_score(a,dict(b,Ability=''),hexmove,context=SV))
    assert calculate_move_score(a,b,hexmove,context=SW)==calculate_move_score(a,dict(b,Ability=''),hexmove,context=SW)
    assert status_block_reason(a,b,status('Toxic'),'poison',context=SV)


def test_tera_types_and_corrosion_still_apply():
    a=sv(mon('User','Poison',ability='Corrosion'))
    b=battle_snapshot(mon('Target','Water',tera='Steel'),'Violet',active=True)
    assert not status_block_reason(a,b,status('Toxic','Poison'),'poison')
    assert status_block_reason(dict(a,Ability='Mold Breaker'),b,status('Toxic','Poison'),'poison')
    assert status_block_reason(a,b,status('Baneful Bunker'),'poison',targeted=False)
    assert not _toxic_spikes_can_poison(b)


def test_real_starmobiles_have_no_poison_payoff():
    refs=load_reference_data('Violet'); lookup={m['Move']:m for m in refs['moves_data']}
    user=sv(equipped(mon('Setter','Poison',ability='Mold Breaker'),lookup['Toxic'],lookup['Venoshock'],lookup['Baneful Bunker'],lookup['Leech Seed']))
    user['MemberID']='setter'
    for raw in refs['opponents']:
        if not raw.get('StatusImmune'): continue
        b=sv(raw)
        assert status_block_reason(user,b,lookup['Toxic'],'poison')
        assert status_block_reason(user,b,lookup['Leech Seed'],'seed')
        assert status_block_reason(user,b,status('Confuse Ray'),'confusion')
        assert not status_block_reason(user,b,status('Screech'))
        assert not status_block_reason(user,b,lookup['Acid Spray'])
        assert not _direct_poison_sources([user],b,lookup)
        assert not _toxic_spikes_can_poison(b)
        assert _conditional_poison_move_score(user,b,lookup['Venoshock'],refs['items'],refs['ability_rules'])==calculate_move_score(user,b,lookup['Venoshock'],refs['items'],refs['ability_rules'])
        assert _attrition_profile(user,b,{},lookup)[0]!='Leech Seed'


def test_mycelium_status_plan_and_speed():
    a=sv(mon('Toedscruel','Grass',ability='Mycelium Might')); b=sv(mon('Target','Water',ability='Good as Gold'))
    a['SPE']=200; b['SPE']=250
    assert _status_applicable(b,'Stun Spore','paralysis',a,status('Stun Spore','Grass'))
    assert not _status_applicable(b,'Stun Spore','paralysis',dict(a,Ability=''),status('Stun Spore','Grass'))
    flip,note=_status_speed_analysis(a,b,'paralysis',[],status('Stun Spore','Grass'))
    assert flip==0 and 'Mycelium Might' in note


def test_actual_status_strategy_and_notes():
    refs=load_reference_data('Violet'); lookup={m['Move']:m for m in refs['moves_data']}
    a=equipped(mon('Setter','Poison',spa=100),lookup['Toxic'],lookup['Hex'],lookup['Sludge Bomb']); a['MemberID']='setter'
    b=equipped(mon('Target','Water',ability='Purifying Salt'),lookup['Tackle']); b['HP']=500
    for strategy in ('poison_attrition','poison_offensive_pressure','status_control_punish'):
        result=build_battle_compass_view_model(team_data=[a],opponent=b,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet',team_strategy=strategy)
        assert result.recommendation is not None
        assert not any('Status-boosted Hex possible' in n.text for n in result.recommendation.battle_notes)
        assert any('Purifying Salt' in n.text for n in result.recommendation.battle_notes)


def test_actual_farigiraf_priority_recommendation():
    refs=load_reference_data('Violet'); lookup={m['Move']:m for m in refs['moves_data']}
    foe=next(p for p in refs['opponents'] if p['Pokemon']=='Farigiraf' and p.get('Ability')=='Armor Tail')
    user=equipped(mon('User','Dark',atk=250),lookup['Sucker Punch'],lookup['Bite']); user['MemberID']='user'
    model=build_battle_compass_view_model(team_data=[user],opponent=foe,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet')
    assert model.recommendation.best_move['Move']=='Bite'
    assert any('Armor Tail blocks Sucker Punch' in n.text for n in model.recommendation.battle_notes)


def test_status_nuzzle_allowed_vs_good_as_gold():
    refs=load_reference_data('Violet'); lookup={m['Move']:m for m in refs['moves_data']}
    a=equipped(mon('User','Electric',ability='Prankster',atk=100),lookup['Nuzzle'],lookup['Spark']); a['MemberID']='user'
    a.update(HP=500,DEF=200,SPD=200,SPE=100)
    b=equipped(mon('Target','Dark',ability='Good as Gold'),lookup['Tackle']); b.update(HP=1000,SPE=130)
    model=build_battle_compass_view_model(team_data=[a],opponent=b,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet',team_strategy='status_control_punish')
    assert model.recommendation is not None
    assert not status_block_reason(sv(a),sv(b),lookup['Nuzzle'],'paralysis')
