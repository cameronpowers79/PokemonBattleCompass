"""Refresh-local reference reuse must never change tactical results."""
from copy import deepcopy
from unittest.mock import patch
import pytest
from engine.battle_reference_cache import battle_reference_scope, move_reference_lookup
from engine import mechanics
from ui.viewmodels.battle_compass_vm import build_battle_compass_view_model, load_reference_data
from tests import test_phase3b1_tera_integration as tera_fixtures
from tests.test_phase3c3a_weather_parity import manual_pair
from engine import battle_reference_cache as cache_module
from contextlib import nullcontext


def test_chart_loaded_once_per_scope_and_refreshed_afterwards():
    with patch.object(mechanics, 'load_type_chart', side_effect=[{'Fire': {'Grass': 2}}, {'Fire': {'Grass': 1}}, {'Fire': {'Grass': 0.5}}]) as loader:
        with battle_reference_scope():
            for _ in range(20):
                assert mechanics.get_type_multiplier('Fire', ['Grass']) == 2
            assert loader.call_count == 1
        with battle_reference_scope():
            assert mechanics.get_type_multiplier('Fire', ['Grass']) == 1
        assert mechanics.get_type_multiplier('Fire', ['Grass']) == 0.5
        assert loader.call_count == 3


def test_move_lookup_is_catalog_specific_and_refresh_local():
    a = [{'Move': 'Surf', 'Power': 90}]
    b = [{'Move': 'Surf', 'Power': 100}]
    with battle_reference_scope():
        first = move_reference_lookup(a)
        assert move_reference_lookup(a) is first
        assert move_reference_lookup(b)['Surf']['Power'] == 100
        assert first['Surf']['Power'] == 90
    a.append({'Move': 'Rain Dance'})
    with battle_reference_scope():
        assert 'Rain Dance' in move_reference_lookup(a)
        assert move_reference_lookup(a) is not first


def test_scope_restored_on_exception():
    with pytest.raises(RuntimeError):
        with battle_reference_scope():
            raise RuntimeError('test')
    assert cache_module._cache.get() is None


@pytest.fixture(scope='module')
def refs():
    return {game: load_reference_data(game) for game in ('Sword', 'Violet')}


@pytest.mark.parametrize('game', ['Sword', 'Violet'])
@pytest.mark.parametrize('strategy', ['strongest_matchup','poison_offensive_pressure','poison_attrition','screen_control','setup_offense','status_control_punish','weather_control','defensive_attrition'])
def test_cached_and_uncached_models_identical(refs, game, strategy):
    r = refs[game]
    setter, attacker, foe = manual_pair(game, r)
    setter['TeraType'] = 'Steel'
    attacker['TeraType'] = 'Water'
    team = [setter, attacker]
    inputs = dict(team_data=team, opponent=foe, items=r['items'], ability_rules=r['ability_rules'], moves_data=r['moves_data'], game=game, team_strategy=strategy, battle_roster=[foe])
    before = deepcopy(inputs)
    expected = build_battle_compass_view_model.__wrapped__(**inputs)
    actual = build_battle_compass_view_model(**inputs)
    assert actual == expected
    assert inputs == before


def test_positive_tera_advice_unchanged():
    case = tera_fixtures.TestTeraIntegration(); case.setUp()
    actual = case.build()
    with patch.object(cache_module, 'battle_reference_scope', nullcontext):
        expected = case.build()
    assert actual == expected
    assert actual.tera_opportunity_member_id == 'b'
    assert actual.tera_opportunity_note is not None
    assert case.build(terastallized_member_id='b').tera_opportunity_note is None
