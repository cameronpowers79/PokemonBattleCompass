"""Boss stats use the same public damage and recommendation paths as ordinary foes."""
from copy import deepcopy
import pytest
from engine.calculations import (get_stat, approximate_hp, approximate_stat,
    calculate_damage_range, calculate_move_score, evaluate_team_matchups,
    find_best_team_member, AVERAGE_OPPONENT_IV, CONSERVATIVE_OPPONENT_IV)
from ui.viewmodels.battle_compass_vm import load_reference_data, build_battle_compass_view_model
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped

STATS = ('HP', 'ATK', 'DEF', 'SPA', 'SPD', 'SPE')

@pytest.fixture(scope='module')
def refs():
    return load_reference_data('Violet')

@pytest.mark.parametrize('game', ['Scarlet', 'Violet'])
def test_every_titan_stage(game):
    rows = [r for r in load_reference_data(game)['opponents'] if 'HPMultiplier' in r]
    assert len(rows) == 11
    for r in rows:
        before = deepcopy(r)
        for iv in (None, AVERAGE_OPPONENT_IV, 0):
            expected_iv = CONSERVATIVE_OPPONENT_IV if iv is None else iv
            assert get_stat(r, 'HP', iv) == approximate_hp(r['HP'], r['Level'], expected_iv) * r['HPMultiplier']
            for stat in STATS[1:]:
                assert get_stat(r, stat, iv) == approximate_stat(r[stat], r['Level'], expected_iv)
        assert r == before


def test_all_fixed_stats_ignore_iv_and_level(refs):
    rows = [r for r in refs['opponents'] if r.get('FixedStats')]
    assert len(rows) == 5
    for r in rows:
        before = deepcopy(r)
        for stat in STATS:
            for iv in (None, 0, 16, 31):
                assert get_stat(r, stat, iv) == r[stat]
                assert get_stat(dict(r, Level=100), stat, iv) == r[stat]
        assert r == before


def test_fixed_stats_used_in_both_damage_directions(refs):
    for r in (r for r in refs['opponents'] if r.get('FixedStats')):
        explicit = {k:v for k,v in r.items() if k not in ('Trainer','Battle','FixedStats')}
        player = mon('Tester', 'Normal')
        for attack in (move('Tackle','Normal',40), move('Swift','Normal',60,'Special')):
            for a,b,x,y in ((r,player,explicit,player),(player,r,player,explicit)):
                assert calculate_move_score(a,b,attack) == calculate_move_score(x,y,attack)
                assert calculate_damage_range(a,b,attack) == calculate_damage_range(x,y,attack)


def test_titan_hp_changes_ohko_not_damage(refs):
    a,b = sorted((r for r in refs['opponents'] if r['Trainer']=='Klawf'), key=lambda r:r['BattleOrder'])
    attack = move('Water Gun','Water',40,'Special')
    player = equipped(mon('Tester','Water',spa=65),attack)
    player.update(Level=20, MemberID='tester')
    # Find a controlled damage value between the two HP thresholds.
    for spa in range(30,301):
        player['SPA']=spa
        low,high=calculate_damage_range(player,a,attack)
        if low >= get_stat(a,'HP')*1.10 and high < get_stat(b,'HP',AVERAGE_OPPONENT_IV):
            break
    else:
        pytest.fail('No discriminating damage fixture')
    assert calculate_damage_range(player,a,attack)==calculate_damage_range(player,b,attack)
    assert calculate_move_score(player,a,attack)==calculate_move_score(player,b,attack)
    def build(foe):
        return build_battle_compass_view_model(team_data=[player],opponent=foe,items=[],ability_rules=[],moves_data=refs['moves_data'],game='Violet')
    first,second=build(a),build(b)
    assert 'Likely OHKO' in [n.text for n in first.recommendation.battle_notes]
    assert not any('OHKO' in n.text for n in second.recommendation.battle_notes)


def test_ordinary_opponent_and_player_unchanged(refs):
    r=next(r for r in refs['opponents'] if r['Trainer']=='Katy')
    for stat in STATS:
        expected=(approximate_hp if stat=='HP' else approximate_stat)(r[stat],r['Level'])
        assert get_stat(r,stat)==expected
        assert get_stat(dict(r,FixedStats=False,HPMultiplier=1),stat)==expected
    player=mon('Tester','Normal')
    for stat in STATS:
        assert get_stat(dict(player,HPMultiplier=2),stat)==player[stat]
