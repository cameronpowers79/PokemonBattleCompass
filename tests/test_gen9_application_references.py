"""Lifecycle tests use real installed reference data and in-memory persistence."""
import asyncio
import pytest
from engine.game_support import matches_game
from engine.base_stats_registry import base_stat_profiles
from engine.strategy_capabilities import _potential_ability_options
from engine.learnsets import with_reference_game, supported_strategy_move_names
from ui.storage.journey_storage import create_journey, save_journey
from ui.viewmodels.app_state import AppState
from ui.viewmodels.battle_compass_vm import load_reference_data


class MemoryStorage:
    def __init__(self):
        self.data = {}
        self.fail = False
    async def get(self, key):
        return self.data.get(key)
    async def set(self, key, value):
        if self.fail:
            return False
        self.data[key] = value
        return True
    async def remove(self, key):
        self.data.pop(key, None)
        return True
    async def contains(self, key):
        return key in self.data


STARTERS = {'Sword': 'Grookey', 'Shield': 'Sobble', 'Scarlet': 'Fuecoco', 'Violet': 'Sprigatito'}


def check_refs(game, refs):
    sv = game in ('Scarlet', 'Violet')
    assert len(refs['opponents']) == (296 if sv else 192)
    assert all(matches_game(r, game) for r in refs['opponents'])
    assert len(refs['learnsets']['pokemon']) == (794 if sv else 750)
    assert refs['learnsets'] is refs['learnsets_swsh']
    assert len(refs['moves_data']) == (830 if sv else 822)
    assert len(refs['items']) == (34 if sv else 39)
    assert ('Hydro Steam' in {m['Move'] for m in refs['moves_data']}) == sv
    assert ('Rose Incense' in {m['Item'] for m in refs['items']}) != sv
    if sv:
        assert refs['team_data'] == []
        assert ('AI Sada' in {r['Trainer'] for r in refs['opponents']}) == (game == 'Scarlet')
        assert ('AI Turo' in {r['Trainer'] for r in refs['opponents']}) == (game == 'Violet')


@pytest.mark.parametrize('game', tuple(STARTERS))
def test_saved_journey_startup_uses_exact_game(game):
    async def run():
        storage = MemoryStorage()
        starter = STARTERS[game]
        assert await save_journey(storage, create_journey(game=game, starter=starter, team=[{'Pokemon': starter}]))
        app = AppState(storage=storage)
        assert not app._references
        assert await app.initialize() == 'ready'
        assert app.game == game
        assert set(app._references) == {game}
        check_refs(game, app.reference_data)
    asyncio.run(run())


def test_pending_selection_and_successful_cross_generation_switches():
    async def run():
        app = AppState(storage=MemoryStorage())
        assert await app.initialize() == 'needs_onboarding'
        for game in ('Violet', 'Shield', 'Scarlet', 'Sword'):
            old_game = app.game
            old = app.reference_data
            pending = app.references_for_game(game)
            check_refs(game, pending)
            assert app.game == old_game and app.reference_data is old
            assert await app.replace_journey(game=game, starter=STARTERS[game], team_data=[{'Pokemon': STARTERS[game]}])
            assert app.game == game and app.reference_data is pending
            assert app.moves_data is pending['moves_data']
        assert await app.clear_current_journey()
        assert app.game == 'Sword' and app.reference_data is app.references_for_game('Sword')
    asyncio.run(run())


def test_failed_import_and_failed_replacement_keep_active_reference():
    async def run():
        storage = MemoryStorage()
        app = AppState(storage=storage)
        assert await app.replace_journey(game='Violet', starter='Sprigatito', team_data=[{'Pokemon':'Sprigatito'}])
        old = app.reference_data
        imported = create_journey(game='Sword', starter='Grookey', team=[{'Pokemon':'Grookey'}])
        storage.fail = True
        assert not await app.import_journey(imported)
        assert not await app.replace_journey(game='Scarlet', starter='Fuecoco', team_data=[{'Pokemon':'Fuecoco'}])
        assert app.game == 'Violet' and app.reference_data is old
        storage.fail = False
        assert await app.import_journey(imported)
        check_refs('Sword', app.reference_data)
        assert app.game == 'Sword'
    asyncio.run(run())


def test_supplemental_planning_resolves_game_specific_stats_abilities_and_moves():
    sv = load_reference_data('Violet')
    pokemon = {'Pokemon': 'Galarian Weezing'}
    transient = with_reference_game(pokemon, sv['learnsets'])
    assert '_reference_game' not in pokemon
    assert base_stat_profiles(transient)[0][0] == 'weezing-galar'
    assert base_stat_profiles(transient)[0][1]['DEF'] == 120
    assert ('Misty Surge', 'hidden') in _potential_ability_options(transient)
    assert 'Strange Steam' in supported_strategy_move_names(transient, sv['learnsets'], sv['moves_data'])
    assert not base_stat_profiles(with_reference_game({'Pokemon': 'Great Tusk'}, load_reference_data('Sword')['learnsets']))
    for name, species in [('Hydro Steam', 'Walking Wake'), ('Psyblade', 'Iron Leaves'), ('Lunar Blessing', 'Cresselia'), ('Heart Swap', 'Manaphy')]:
        assert name in supported_strategy_move_names({'Pokemon': species}, sv['learnsets'], sv['moves_data'])
