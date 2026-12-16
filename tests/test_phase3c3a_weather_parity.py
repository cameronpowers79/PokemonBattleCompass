"""Weather Control qualification, dedicated manual setters and card parity."""
from copy import deepcopy
from types import SimpleNamespace as NS
from unittest.mock import Mock
import pytest

from engine.calculations import calculate_move_score
from engine.tera_selection import battle_snapshot
from ui.viewmodels.battle_compass_vm import (
    build_battle_compass_view_model, load_reference_data,
)
from tests.test_gen9_terastallization import mon
from tests.test_phase3b1_tera_integration import equipped
from tests import test_phase3b1_tera_integration as tera_fixtures
from tests.test_phase3c2_opponent_presentation import view, refs
from tests.test_phase3c3_battle_interface import Control
from tests.test_phase3c1_battle_selection import BattleCompassView


@pytest.fixture(scope='module', params=['Sword', 'Violet'])
def game_refs(request):
    return request.param, load_reference_data(request.param)


def member(refs, name, type_, moves, **stats):
    lookup = {m['Move']:m for m in refs['moves_data']}
    data = mon(name, type_)
    data.update(MemberID=name, **stats)
    return equipped(data, *(lookup[m] for m in moves))


def build(game, refs, team, opponent, roster=None, **kwargs):
    return build_battle_compass_view_model(
        team_data=team, opponent=opponent, items=refs['items'],
        ability_rules=refs['ability_rules'], moves_data=refs['moves_data'],
        game=game, team_strategy='weather_control', battle_roster=roster, **kwargs)


def manual_pair(game, refs):
    setter = member(refs, 'Orthworm' if game == 'Violet' else 'Bronzong', 'Steel',
                    ['Rain Dance'], HP=300, DEF=180, SPD=180,
                    Ability='Earth Eater' if game == 'Violet' else 'Levitate')
    attacker = member(refs, 'Vaporeon', 'Water', ['Surf'], HP=270, SPA=140, SPE=120)
    foe = member(refs, 'Target', 'Normal', ['Tackle'], HP=230, ATK=100, SPE=80, Slot=1)
    return setter, attacker, foe


def test_dedicated_manual_setter_is_a_valid_lead(game_refs):
    game, refs = game_refs
    setter, attacker, foe = manual_pair(game, refs)
    original = deepcopy((setter, attacker, foe))
    model = build(game, refs, [setter, attacker], foe)
    plan = model.selected_strategy_plan
    assert plan is not None
    assert plan.lead_move == 'Rain Dance'
    assert plan.setter_member_id == setter['MemberID']
    assert plan.payoff_member_id == attacker['MemberID']
    assert plan.sequence_heading.endswith('Vaporeon (Surf)')
    assert model.recommendation.pokemon['MemberID'] == setter['MemberID']
    assert model.recommendation.best_move['Category'] == 'Status'
    assert model.recommendation.best_move_score == 0
    assert model.recommendation.worst_move['Move'] == 'Tackle'
    assert model.recommendation.incoming_worst_score > 0
    assert [m.pokemon['MemberID'] for m in model.all_matchups] == ['Vaporeon']
    assert 'Rain improves the projected score of Surf' in model.why_text
    assert 'establishes Rain' in model.why_text
    assert (setter, attacker, foe) == original


def test_manual_setter_cannot_handoff_when_setup_is_unsafe(game_refs):
    game, refs = game_refs
    setter, attacker, foe = manual_pair(game, refs)
    setter.update(HP=1, DEF=20)
    model = build(game, refs, [setter, attacker], foe)
    assert model.selected_strategy_plan is None
    assert model.recommendation.pokemon['MemberID'] == attacker['MemberID']


def test_manual_setter_does_not_force_weather_without_payoff(game_refs):
    game, refs = game_refs
    setter, attacker, foe = manual_pair(game, refs)
    attacker = member(refs, 'Vaporeon', 'Water', ['Tackle'], HP=270, ATK=140, SPE=120)
    model = build(game, refs, [setter, attacker], foe)
    assert model.selected_strategy_plan is None
    assert model.recommendation.pokemon['MemberID'] == attacker['MemberID']


def test_automatic_weather_lead_retains_real_benefit(game_refs):
    game, refs = game_refs
    torkoal = member(refs, 'Torkoal', 'Fire', ['Lava Plume'], Ability='Drought', HP=300, SPA=160, DEF=180)
    foe = member(refs, 'Target', 'Grass', ['Tackle'], HP=230, ATK=100, SPE=80, Slot=1)
    model = build(game, refs, [torkoal], foe)
    assert model.selected_strategy_plan is not None
    assert model.selected_strategy_plan.sequence_heading == 'Torkoal → Sun → Lava Plume'
    assert model.selected_strategy_plan.lead_move == 'Lava Plume'
    assert model.recommendation.pokemon['Pokemon'] == 'Torkoal'


def test_roster_pressure_does_not_excuse_a_harmful_manual_weather_plan(game_refs):
    game, refs = game_refs
    setter, _, foe = manual_pair(game, refs)
    lava = next(m for m in refs['moves_data'] if m['Move'] == 'Lava Plume')
    rain = next(m for m in refs['moves_data'] if m['Move'] == 'Rain Dance')
    equipped(setter, rain, lava)
    fire_1 = member(refs, 'Later Fire 1', 'Fire', ['Flamethrower'])
    fire_2 = member(refs, 'Later Fire 2', 'Fire', ['Fire Fang'])
    model = build(game, refs, [setter], foe, [foe, fire_1, fire_2])
    assert model.selected_strategy_plan is None
    assert model.recommendation.best_move['Move'] == 'Lava Plume'
    assert 'does not offer a sufficiently safe or effective advantage' in model.why_text


def test_actual_arven_greedent_regression(refs):
    roster = [p for p in refs['opponents'] if p['Trainer'] == 'Arven' and p['BattleOrder'] == 2]
    foe = next(p for p in roster if p['Pokemon'] == 'Greedent')
    setter = member(refs, 'Orthworm', 'Steel', ['Rain Dance', 'Lava Plume'],
                    Ability='Earth Eater', Level=58, HP=240, DEF=180, SPD=140, SPA=120)
    # The user's intentionally overridden test moveset reproduces the
    # original harmful plan against the real roster, not a legality failure.
    a, b = battle_snapshot(setter, 'Violet'), battle_snapshot(foe, 'Violet')
    attack = next(m for m in refs['moves_data'] if m['Move'] == 'Lava Plume')
    neutral = calculate_move_score(a, b, attack, refs['items'], refs['ability_rules'], weather_override='')
    rain = calculate_move_score(a, b, attack, refs['items'], refs['ability_rules'], weather_override='Rain')
    assert rain == pytest.approx(neutral * 0.5)
    model = build('Violet', refs, [setter], foe, roster)
    assert model.selected_strategy_plan is None
    assert model.recommendation.best_move['Move'] == 'Lava Plume'


def stub_cards(view, monkeypatch):
    glob = BattleCompassView._build_results.__globals__
    rec = Mock(return_value='recommendation')
    monkeypatch.setitem(glob, 'RecommendationCard', rec)
    monkeypatch.setitem(glob, 'OtherStrongOptions', Mock(return_value='other'))
    monkeypatch.setitem(glob, 'ft', NS(Column=Control, Container=Control,
        ResponsiveRow=Control, CrossAxisAlignment=NS(START='start', CENTER='center')))
    view._build_opponent_card = Mock(return_value='opponent')
    view._build_full_analysis = Mock(return_value='analysis')
    view._build_strong_option = Mock(return_value='option')
    view._build_strategy_action_panel = Mock(return_value=None)
    return rec


def test_dedicated_setter_card_shows_action_not_invented_damage(view, refs, monkeypatch):
    setter, attacker, foe = manual_pair('Violet', refs)
    model = build('Violet', refs, [setter, attacker], foe)
    rec = stub_cards(view, monkeypatch)
    view.current_weather = None
    view._build_results(model)
    args = rec.call_args.kwargs
    assert args['pokemon_name'] == 'Orthworm'
    assert args['best_move'] == 'Rain Dance'
    assert args['show_move_score'] is False
    assert args['matchup_ratio'] is None
    assert view._build_opponent_card.call_args.kwargs['threat_move_name'] == 'Tackle'


def test_snow_reuses_hail_on_both_cards_and_can_be_cleared(view, refs, monkeypatch, tmp_path):
    folder = tmp_path / 'Weather Overlays'
    folder.mkdir()
    for name in ('hail.png', 'rain.png', 'harsh_sunlight.png', 'sandstorm.png'):
        (folder / name).touch()
    monkeypatch.setitem(BattleCompassView._build_results.__globals__, 'ASSETS_DIR', tmp_path)
    setter, attacker, foe = manual_pair('Violet', refs)
    model = build('Violet', refs, [setter, attacker], foe)
    rec = stub_cards(view, monkeypatch)
    for condition, expected in [(None, 'rain.png'), ('Snow', 'hail.png'), ('Rain', 'rain.png'),
                                ('Sun', 'harsh_sunlight.png'), ('Sandstorm', 'sandstorm.png'), ('None', None)]:
        view.current_weather = condition
        view._build_results(model)
        path = f'Weather Overlays/{expected}' if expected else None
        assert rec.call_args.kwargs['weather_overlay_src'] == path
        assert view._build_opponent_card.call_args.kwargs['weather_overlay_src'] == path
        assert rec.call_args.kwargs['weather_overlay_opacity'] == view._build_opponent_card.call_args.kwargs['weather_overlay_opacity']
    assert not (folder / 'snow.png').exists()
    view.app_state.game = 'Sword'
    view.current_weather = 'Hail'
    assert view._weather_card_overlay(model) == ('Weather Overlays/hail.png', 0.38)


def test_positive_tera_advice_reaches_recommendation_card(view, monkeypatch):
    # Reuse the existing verified opportunity: Fairy Tera blocks Dragon
    # damage and changes the recommended member. UI contract, not native render.
    case = tera_fixtures.TestTeraIntegration()
    case.setUp()
    model = case.build()
    assert model.tera_opportunity_member_id == 'b'
    assert model.tera_opportunity_note is not None
    rec = stub_cards(view, monkeypatch)
    view.current_weather = None
    view._build_results(model)
    assert model.tera_opportunity_note.text in [text for _, text, _ in rec.call_args.kwargs['battle_notes']]
    assert 'Full Analysis' in model.tera_opportunity_note.text
    active = case.build(terastallized_member_id='b')
    view._build_results(active)
    assert not any('Terastallizing' in text for _, text, _ in rec.call_args.kwargs['battle_notes'])
