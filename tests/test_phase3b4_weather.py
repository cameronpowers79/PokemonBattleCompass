"""Generation IX explicit weather calculations, planner and reference isolation."""
from copy import deepcopy
import pytest
from engine.battle_context import BattleContext
from engine.calculations import (calculate_move_score, calculate_damage_range, get_weather_speed_multiplier,
                                 weather_stat_multiplier, evaluate_team_matchups)
from engine.mechanics import get_guaranteed_weather, entry_weather
from engine.tera_selection import battle_snapshot
from engine.strategy_capabilities import recognize_team_capabilities, evaluate_strategy_viability, _weather_intent_fit
from ui.viewmodels.battle_compass_vm import (load_reference_data, build_battle_compass_view_model,
    _unmodeled_weather_notes, _weather_for_recommended_member, _weather_conditional_ohko_notes)
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped

SV = BattleContext('Violet')
SW = BattleContext('Sword')

def score(a,b,m,w=None,c=SV):
    return calculate_move_score(a,b,m,weather_override=w,context=c)

@pytest.fixture(scope='module')
def refs():
    return load_reference_data('Violet')

def test_snow_and_orichalcum_entry_are_game_specific():
    a=mon('Abomasnow','Ice','Grass',ability='Snow Warning'); b=mon('Target','Water')
    assert get_guaranteed_weather(a,b,context=SW)=='Hail'
    assert get_guaranteed_weather(a,b,context=SV)=='Snow'
    assert entry_weather(dict(a,Ability='Orichalcum Pulse'),context=SV)=='Sun'
    assert entry_weather(dict(a,Ability='Orichalcum Pulse'),context=SW) is None
    assert get_guaranteed_weather(a,dict(b,Ability='Drought'),context=SV) is None

@pytest.mark.parametrize('attack,ratio', [
    (move('Tackle','Normal',40), 2/3),
    (move('Psyshock','Psychic',80,'Special',DamageMethod='TargetDEFasSPD'), 2/3),
    (move('Thunderbolt','Electric',90,'Special'),1),
])
def test_snow_defense_uses_targeted_stat_and_damage_range(attack,ratio):
    a=mon('User','Normal'); b=mon('Target','Ice')
    assert score(a,b,attack,'Snow')==pytest.approx(score(a,b,attack,'')*ratio)
    expected=calculate_damage_range(a,dict(b,DEF=150 if ratio<1 else 100),attack,context=SV,weather_override='')
    assert calculate_damage_range(a,b,attack,context=SV,weather_override='Snow')==expected
    assert score(a,b,attack,'Hail',SW)==score(a,b,attack,'',SW)

def test_snow_defense_respects_active_tera_and_body_press():
    a=mon('User','Normal'); b=mon('Target','Ice',tera='Water')
    hit=move('Tackle','Normal',40)
    tera=BattleContext('Violet',defender_terastallized=True)
    assert score(a,b,hit,'Snow',tera)==score(a,b,hit,'',tera)
    c=dict(b,Type1='Water',TeraType='Ice')
    assert score(a,c,hit,'Snow',tera)==pytest.approx(score(a,c,hit,'',tera)*2/3)
    press=move('Body Press','Fighting',80,DamageMethod='UseDEF')
    assert score(b,a,press,'Snow')==score(b,a,press,'')
    assert score(a,b,hit,'Snow',SW)==score(a,b,hit,'',SW)

def test_hydro_steam_and_ordinary_weather_damage(refs):
    a=mon('Walking Wake','Water','Dragon'); b=mon('Target','Normal')
    lookup={m['Move']:m for m in refs['moves_data']}
    hydro=lookup['Hydro Steam']; ordinary=lookup['Surf']; solar=lookup['Solar Beam']
    for w in ('Sun','Rain'):
        assert score(a,b,hydro,w)==pytest.approx(score(a,b,hydro,'')*1.5)
        assert calculate_damage_range(a,b,hydro,context=SV,weather_override=w)==calculate_damage_range(a,b,hydro,context=SV,weather_override='Rain')
    assert score(a,b,ordinary,'Sun')==pytest.approx(score(a,b,ordinary,'')*.5)
    for w in ('Rain','Snow','Sandstorm'):
        assert score(a,b,solar,w)==pytest.approx(score(a,b,solar,'')*.5)
    assert score(dict(a,Ability='Drought'),b,hydro)==score(a,b,hydro,'')
    assert score(a,b,hydro,'Sun',SW)==pytest.approx(score(a,b,hydro,'',SW)*.5)

def test_weather_ball_and_accuracy_metadata(refs):
    lookup={m['Move']:m for m in refs['moves_data']}
    a=battle_snapshot(equipped(mon('User','Ice'),lookup['Weather Ball']),'Violet'); a['MemberID']='a'
    b=battle_snapshot(equipped(mon('Target','Dragon'),lookup['Tackle']),'Violet')
    before=deepcopy(a)
    row=evaluate_team_matchups([a],b,[],[],refs['moves_data'],weather_override='Snow')[0]
    assert row['Best Move Type']=='Ice' and row['Best Move Power']==100
    assert row['Best MoveScore']==pytest.approx(round(score(a,b,move('Equivalent','Ice',100,'Special'),'Snow'),2))
    bliz=dict(a,Move1='Blizzard',Move1Type='Ice',Move1Power=110,Move1Category='Special',Move1Accuracy=70)
    assert evaluate_team_matchups([bliz],b,[],[],refs['moves_data'],weather_override='Snow')[0]['Best Move Accuracy']==100
    assert evaluate_team_matchups([bliz],b,[],[],refs['moves_data'],weather_override='')[0]['Best Move Accuracy']==70
    assert a==before

@pytest.mark.parametrize('stat', ['ATK','DEF','SPA','SPD','SPE'])
def test_protosynthesis_highest_stat_and_no_implicit_boost(stat):
    a=mon('Paradox','Normal',ability='Protosynthesis'); a.update({key:100 for key in ('ATK','DEF','SPA','SPD','SPE')}); a[stat]=160
    for key in ('ATK','DEF','SPA','SPD','SPE'):
        expected=(1.5 if key=='SPE' else 1.3) if key==stat else 1
        assert weather_stat_multiplier(a,key,'Sun',context=SV)==pytest.approx(expected)
        assert weather_stat_multiplier(a,key,'Rain',context=SV)==1
        assert weather_stat_multiplier(a,key,'Sun',context=SW)==1
    assert weather_stat_multiplier(dict(a,ATK=160,DEF=160,SPA=160,SPD=160,SPE=160),'ATK','Sun',context=SV)==1.3
    assert weather_stat_multiplier(dict(a,ATK=160,DEF=160,SPA=160,SPD=160,SPE=160),'SPE','Sun',context=SV)==1

def test_weather_ability_damage_and_turn_order():
    a=mon('Koraidon','Fighting','Dragon',ability='Orichalcum Pulse',atk=180); b=mon('Target','Water')
    hit=move('Dragon Claw','Dragon',80)
    assert score(a,b,hit,'Sun')==pytest.approx(score(a,b,hit,'')*5461/4096)
    assert score(a,b,hit)==score(a,b,hit,'')
    proto=dict(a,Ability='Protosynthesis')
    assert score(proto,b,hit,'Sun')==pytest.approx(score(proto,b,hit,'')*1.3)
    assert calculate_damage_range(proto,b,hit,context=SV,weather_override='Sun')==calculate_damage_range(dict(proto,Ability='',ATK=234),b,hit,context=SV,weather_override='')
    assert get_weather_speed_multiplier(dict(proto,SPE=250),'Sun',context=SV)==1.5
    slush=dict(a,Ability='Slush Rush')
    assert get_weather_speed_multiplier(slush,'Snow',context=SV)==2
    assert get_weather_speed_multiplier(slush,'Hail',context=SW)==2
    assert get_weather_speed_multiplier(slush,'Hail',context=SV)==1
    assert get_weather_speed_multiplier(slush,None,context=SV)==1
    assert get_weather_speed_multiplier(slush,'Snow',opponent=dict(b,Ability='Cloud Nine'),context=SV)==1
    assert score(proto,dict(b,Ability='Cloud Nine'),hit,'Sun')==score(proto,b,hit,'')

def test_weather_capabilities_and_readiness(refs):
    a=equipped(mon('Setter','Water'),next(m for m in refs['moves_data'] if m['Move']=='Snowscape'))
    b=mon('Ice teammate','Ice')
    sv=recognize_team_capabilities([a,b],refs['moves_data'],game='Violet')
    assert 'WEATHER_SET_SNOW' in sv[0].capability_keys and 'WEATHER_SET_HAIL' not in sv[0].capability_keys
    assert 'WEATHER_BENEFIT_SNOW' in sv[1].capability_keys
    assert evaluate_strategy_viability('weather_control',sv).viability=='Strong'
    sw=recognize_team_capabilities([dict(a,Ability='Snow Warning'),b],refs['moves_data'],game='Sword')
    assert 'WEATHER_SET_HAIL' in sw[0].capability_keys and 'WEATHER_BENEFIT_SNOW' not in sw[1].capability_keys
    assert 'Weather' in next(m for m in refs['moves_data'] if m['Move']=='Snowscape')['MechanicsTags']

def test_full_view_weather_scoped_and_snow_notes(refs):
    lookup={m['Move']:m for m in refs['moves_data']}
    a=equipped(mon('Abomasnow','Ice','Grass',ability='Snow Warning'),lookup['Blizzard']); a.update(MemberID='a',HP=300,SPA=150)
    b=equipped(mon('Target','Ground'),lookup['Tackle']); b.update(HP=220,Slot=2)
    before=deepcopy((a,b))
    args=dict(team_data=[a],opponent=b,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet')
    direct=build_battle_compass_view_model(**args,team_strategy='strongest_matchup',current_weather='Snow')
    weather=build_battle_compass_view_model(**args,team_strategy='weather_control',current_weather='Snow')
    assert weather.selected_strategy_plan is not None, weather
    assert 'Snow' in weather.selected_strategy_plan.sequence_heading
    assert weather.all_matchups[0].incoming_worst_score==direct.all_matchups[0].incoming_worst_score
    assert not any('Hail chip' in n.text for n in weather.recommendation.battle_notes)
    assert (a,b)==before
    snow=_unmodeled_weather_notes(dict(a,Type1='Normal',Type2='',Ability='Ice Body'),'Snow')
    assert any('Snow restores' in n.text for n in snow) and not any('chip' in n.text for n in snow)
