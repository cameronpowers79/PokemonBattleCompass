"""Headless selection tests against the installed, game-specific catalogs."""
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
from contextlib import nullcontext
import importlib.util
import sys
import pytest
from ui.viewmodels.battle_compass_vm import load_reference_data

fake_flet = ModuleType('flet')
fake_flet.Container = type('Container', (), {})
with (patch.dict(sys.modules, {'flet': fake_flet, 'flet_datatable2': ModuleType('flet_datatable2')})
      if importlib.util.find_spec('flet') is None else nullcontext()):
    from ui.views.battle_compass_view import BattleCompassView

@pytest.mark.parametrize('game', ['Scarlet','Violet'])
@pytest.mark.parametrize('starter', ['Sprigatito','Fuecoco','Quaxly'])
def test_all_battle_rosters_are_reachable_and_distinct(game, starter):
    view = BattleCompassView.__new__(BattleCompassView)
    view.app_state = SimpleNamespace(game=game)
    view.opponents = load_reference_data(game)['opponents']
    view.selected_starter = starter
    view._refresh_starter_filter()
    visited = []
    for trainer in view._trainer_names():
        view.selected_trainer = trainer
        for label in view._battle_names():
            view.selected_battle = label
            view._refresh_battle_opponents()
            rows = view.battle_opponents
            assert rows
            assert len({(r['Battle'], r['BattleOrder']) for r in rows}) == 1
            assert len({r['Pokemon'] for r in rows}) == len(rows)
            for row in rows:
                view.selected_opponent_name = row['Pokemon']
                assert view._selected_opponent() is row
                visited.append(id(row))
    assert sorted(visited) == sorted(map(id,view.filtered_opponents))
    view._select_first_trainer()
    assert view.selected_trainer == 'Nemona'

@pytest.mark.parametrize('game', ['Sword','Shield'])
def test_galar_labels_unchanged(game):
    view = BattleCompassView.__new__(BattleCompassView)
    view.app_state = SimpleNamespace(game=game)
    for row in load_reference_data(game)['opponents']:
        assert view._battle_label(row) == row['Battle']

@pytest.mark.parametrize('game', ['Scarlet','Violet'])
def test_brassius_rematch_uses_distinct_roster(game):
    view = BattleCompassView.__new__(BattleCompassView)
    view.app_state = SimpleNamespace(game=game)
    view.opponents = load_reference_data(game)['opponents']
    view.selected_starter = 'Fuecoco'
    view._refresh_starter_filter()
    view.selected_trainer = 'Brassius'
    assert view._battle_names() == ['Artazon Gym', 'Artazon Gym (PG)']
    for number, count in [(1,3),(2,5)]:
        view.selected_battle = 'Artazon Gym' if number == 1 else 'Artazon Gym (PG)'
        view._refresh_battle_opponents()
        assert len(view.battle_opponents) == count
        assert all(r['Battle'] == 'Artazon Gym' for r in view.battle_opponents)
        view.selected_opponent_name = 'Sudowoodo'
        assert view._selected_opponent()['BattleOrder'] == number
