"""Guard Dog and guidance-only conditional abilities, with no live triggers."""
import pytest
from engine.battle_context import BattleContext
from engine.calculations import calculate_move_score, calculate_damage_range
from engine.notes import get_conditional_ability_notes, get_opportunist_setup_note
from engine.strategy_capabilities import recognize_team_capabilities
from engine.tera_selection import battle_snapshot
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped
from ui.viewmodels.battle_compass_vm import load_reference_data, build_battle_compass_view_model

SV=BattleContext('Violet'); SW=BattleContext('Sword')
RULES=[dict(Ability='Intimidate', Effect='AttackReduction', TargetType='Physical', Modifier=.667)]

def sv(p): return battle_snapshot(p, 'Violet')


def test_guard_dog_score_range_and_generation():
    a=mon('Mabosstiff','Dark',ability='Guard Dog'); b=mon('Target','Water',ability='Intimidate')
    m=move('Crunch','Dark',80)
    base=calculate_move_score(a,dict(b,Ability=''),m,ability_rules=RULES,context=SV)
    assert calculate_move_score(a,b,m,ability_rules=RULES,context=SV)==pytest.approx(1.5*base)
    assert calculate_move_score(a,b,m,ability_rules=RULES,context=SW)==pytest.approx(.667*base)
    assert calculate_move_score(sv(a),sv(b),m,ability_rules=RULES)==pytest.approx(1.5*base)
    assert calculate_damage_range(a,b,m,ability_rules=RULES,context=SV)==calculate_damage_range(dict(a,ATK=180),dict(b,Ability=''),m,ability_rules=RULES,context=SV)
    for m in (move('Dark Pulse','Dark',80,'Special'),move('Body Press','Fighting',80,DamageMethod='UseDEF'),move('Foul Play','Dark',95,DamageMethod='TargetATK')):
        assert calculate_move_score(a,b,m,ability_rules=RULES,context=SV)==calculate_move_score(a,dict(b,Ability=''),m,ability_rules=RULES,context=SV)


@pytest.mark.parametrize('ability,own,foe',[
    ('Toxic Debris',move('Venoshock','Poison',65,'Special'),move('Tackle','Normal',40)),
    ('Toxic Chain',move('Crunch','Dark',80),move('Tackle','Normal',40)),
    ('Anger Shell',move('Rock Throw','Rock',50),move('Tackle','Normal',40)),
    ('Electromorphosis',move('Thunderbolt','Electric',90,'Special'),move('Tackle','Normal',40)),
    ('Wind Power',move('Thunderbolt','Electric',90,'Special'),move('Gust','Flying',40,'Special')),
    ('Thermal Exchange',move('Crunch','Dark',80),move('Flamethrower','Fire',90,'Special')),
    ('Well-Baked Body',move('Crunch','Dark',80),move('Flamethrower','Fire',90,'Special')),
    ('Wind Rider',move('Crunch','Dark',80),move('Gust','Flying',40,'Special')),
    ('Supreme Overlord',move('Crunch','Dark',80),move('Tackle','Normal',40)),
])
def test_conditional_notes_do_not_assume_boosts(ability,own,foe):
    a=sv(mon('User','Normal',ability=ability)); b=sv(mon('Target','Water'))
    notes=get_conditional_ability_notes(a,b,[own],[foe],[])
    assert any(ability in n['text'] and n['category']=='opportunity' for n in notes)
    assert any(ability in n['text'] and n['category']=='caution' for n in get_conditional_ability_notes(b,a,[foe],[own],[]))
    assert calculate_move_score(a,b,own)==calculate_move_score(dict(a,Ability=''),b,own)
    assert calculate_damage_range(a,b,own)==calculate_damage_range(dict(a,Ability=''),b,own)
    assert not get_conditional_ability_notes(mon('User','Normal',ability=ability),mon('Target','Water'),[own],[foe],[])


def test_trigger_and_immunity_filters():
    a=sv(mon('User','Poison',ability='Toxic Chain')); b=sv(mon('Target','Steel'))
    assert not get_conditional_ability_notes(a,b,[move('Crunch','Dark')],[],[])
    assert not get_conditional_ability_notes(a,dict(b,Type1='Water',StatusImmune=True),[move('Crunch','Dark')],[],[])
    assert not get_conditional_ability_notes(dict(a,Ability='Toxic Debris'),b,[],[move('Surf','Water',90,'Special')],[])
    assert not get_conditional_ability_notes(dict(a,Ability='Well-Baked Body'),dict(b,Ability='Mold Breaker'),[],[move('Flamethrower','Fire',90,'Special')],[])


def test_opportunist_setup_note_only_for_stat_raise():
    a=sv(mon('User','Normal')); b=sv(mon('Espathra','Psychic',ability='Opportunist'))
    m=dict(Move='Swords Dance',Category='Status',StageChangeTarget='User',AtkStageChange=2)
    assert 'Swords Dance' in get_opportunist_setup_note(a,b,m)['text']
    assert not get_opportunist_setup_note(a,b,dict(m,StageChangeTarget='Target'))
    assert not get_opportunist_setup_note(a,b,dict(m,AtkStageChange=0))


def test_poison_guidance_only_end_to_end():
    refs=load_reference_data('Violet'); lookup={m['Move']:m for m in refs['moves_data']}
    a=equipped(mon('Glimmora','Poison',ability='Toxic Debris'),lookup['Venoshock']); a['MemberID']='a'
    b=equipped(mon('Target','Water'),lookup['Tackle'])
    def build(p):
        return build_battle_compass_view_model(team_data=[p],opponent=b,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet',team_strategy='poison_offensive_pressure')
    for ability in ('Toxic Debris','Toxic Chain'):
        holder=dict(a,Ability=ability); neutral=dict(a,Ability='')
        x,y=build(holder),build(neutral)
        assert x.recommendation.best_move_score==y.recommendation.best_move_score
        assert x.selected_strategy_plan==y.selected_strategy_plan
        assert x.strategy_capabilities==y.strategy_capabilities
        assert any(ability in n.text for n in x.recommendation.battle_notes)


def test_guard_dog_description_includes_both_effects():
    from engine.generation_references import ability_descriptions
    text=ability_descriptions('Violet')['Guard Dog']
    assert 'opposing moves and items' in text and 'one stage' in text


def test_opportunist_note_on_selected_setup_plan():
    refs=load_reference_data('Violet'); lookup={m['Move']:m for m in refs['moves_data']}
    a=equipped(mon('User','Dark',atk=100),lookup['Swords Dance'],lookup['Crunch'])
    a.update(MemberID='a',HP=500,SPE=200)
    b=equipped(mon('Espathra','Psychic',ability='Opportunist'),lookup['Tackle'])
    b.update(HP=350,DEF=120)
    model=build_battle_compass_view_model(team_data=[a],opponent=b,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet',team_strategy='setup_offense')
    assert model.selected_strategy_plan.lead_move=='Swords Dance'
    assert any('Opportunist' in n.text and 'Swords Dance' in n.text for n in model.recommendation.battle_notes)
