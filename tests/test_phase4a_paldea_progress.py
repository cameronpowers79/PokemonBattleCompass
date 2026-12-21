"""Progress, portability and isolation tests for the first Paldea Journey view."""
import asyncio
from copy import deepcopy
from types import SimpleNamespace
import json

import pytest

from engine.gen9_acquisition import TRAVERSAL_ABILITIES, traversal_notice
from engine.paldea_progress import BADGES, GYMS, SQUADS, TITANS, gym_progress, traversal_unlocks, titan_labels
from tests.test_gen9_application_references import MemoryStorage, STARTERS
from ui.storage.journey_storage import create_journey, serialize_journey_export, parse_journey_export
from ui.viewmodels.app_state import AppState


def app(game="Violet"):
    state = AppState(storage=MemoryStorage())
    state.journey = create_journey(game=game, starter=STARTERS[game], team=[{"Pokemon": STARTERS[game]}])
    return state


def test_progress_rules():
    assert len(set(BADGES)) == 18
    assert gym_progress([*SQUADS, *TITANS]) == (0, 20)
    assert gym_progress(BADGES) == (8, 100)
    assert traversal_unlocks(BADGES) == TRAVERSAL_ABILITIES
    assert traversal_unlocks(GYMS) == frozenset()
    assert traversal_unlocks(["false_dragon"]) == {"climb"}
    assert traversal_notice({"traversal_verified": True, "required_traversal": ["swim"]},
                            traversal_unlocks(["open_sky"])) is None
    assert "Great Tusk" in titan_labels("Scarlet")["quaking_earth"]
    assert "Iron Treads" in titan_labels("Violet")["quaking_earth"]


@pytest.mark.parametrize("game", ["Violet", "Scarlet"])
def test_nonsequential_save_undo_export_and_reload(game):
    async def run():
        state = app(game)
        assert not state.paldea_badges
        assert await state.set_paldea_badge("glaseado", True)
        assert await state.set_paldea_badge("false_dragon", True)
        assert await state.set_paldea_badge("caph", True)
        assert await state.set_paldea_badge("glaseado", False)
        assert state.earned_badges == 0
        assert await state.save_nickname_column_preference(True)
        assert await state.save_active_view("my_journey")
        assert await state.save_gen9_tracker(state.journey["team"], [])
        reloaded = AppState(storage=state.storage)
        await reloaded.initialize()
        assert reloaded.active_view == "my_journey"
        assert reloaded.paldea_badges == {"caph", "false_dragon"}
        payload = serialize_journey_export(reloaded.get_journey_export_copy(), app_version="test")
        imported = parse_journey_export(payload)
        assert imported.status == "valid"
        other = app("Shield")
        assert await other.import_journey(imported.journey)
        assert other.game == game and other.paldea_badges == state.paldea_badges
        assert await other.replace_journey(game="Sword", starter="Grookey", team_data=[])
        assert not other.paldea_badges and await other.save_earned_badges(5)
        assert other.earned_badges == 5
    asyncio.run(run())


def test_concurrent_writes_and_failure_keep_correct_snapshot():
    async def run():
        state = app()
        assert all(await asyncio.gather(*(state.set_paldea_badge(k, True) for k in reversed(BADGES)),
                                        state.save_active_view("my_journey")))
        assert state.earned_badges == 8 and state.paldea_badges == set(BADGES)
        before = deepcopy(state.journey)
        state.storage.fail = True
        assert not await state.set_paldea_badge("caph", False)
        assert state.journey == before
    asyncio.run(run())


def test_older_count_only_preview_preserved_without_inventing_gyms():
    async def run():
        state = app()
        state.journey["my_journey"]["earned_badges"] = 2
        for key in ("open_sky", "glaseado", "levincia"):
            assert await state.set_paldea_badge(key, True)
            assert state.earned_badges == 2
        assert await state.set_paldea_badge("glaseado", False)
        assert state.earned_badges == 1
    asyncio.run(run())


@pytest.mark.parametrize("bad", [["not_a_badge"], ["caph", "caph"], ["glaseado"], [None], "caph", [[]]])
def test_invalid_import(bad):
    payload = json.loads(serialize_journey_export(app().journey, app_version="test"))
    payload["journey"]["my_journey"]["paldea_badges"] = bad
    assert parse_journey_export(json.dumps(payload)).status == "invalid"


def test_galar_unaffected():
    state = app("Sword")
    assert not asyncio.run(state.set_paldea_badge("caph", True))
    assert "paldea_badges" not in state.my_journey_data


@pytest.mark.parametrize("game", ["Violet", "Scarlet"])
def test_flet_badge_card(game, monkeypatch, tmp_path):
    import sys
    import importlib.util
    if importlib.util.find_spec("flet") is None:
        monkeypatch.setitem(sys.modules, "flet", SimpleNamespace())
    from ui.views import gen9_journey_view as view
    monkeypatch.setattr(view, "ASSETS_DIR", tmp_path)
    expected = ("gym-bug gym-grass gym-electric gym-water gym-normal gym-ghost gym-psychic gym-ice "
                "titan-rock titan-flying titan-steel titan-ground titan-dragon "
                "star-dark star-fire star-poison star-fairy star-fighting").split()
    assert [view.badge_source(k) for k in BADGES] == [f"badges/Gen 9/{s}-badge.png" for s in expected]
    folder = tmp_path / "badges" / "Gen 9"
    folder.mkdir(parents=True)
    (folder / "gym-pyschic-badge.png").touch()
    assert view.badge_source("alfornada").endswith("gym-pyschic-badge.png")
    (folder / "gym-psychic-badge.png").touch()
    assert view.badge_source("alfornada").endswith("gym-psychic-badge.png")

    class Control:
        def __init__(self, controls=None, **kwargs):
            self.controls = controls
            self.value = controls
            vars(self).update(kwargs)

    stub = SimpleNamespace(**{key: Control for key in (
        "Text", "Row", "Column", "ResponsiveRow", "Container", "ProgressBar", "Image",
        "Button", "Divider", "Stack", "Icon", "AlertDialog", "IconButton", "ButtonStyle", "CircleBorder")})
    stub.Border = SimpleNamespace(all=lambda *args: None)
    stub.Animation = lambda *args: None
    for name in ("Alignment", "FontWeight", "MainAxisAlignment", "CrossAxisAlignment", "TextAlign",
                 "AnimationCurve", "Colors", "BlendMode", "BoxFit", "Icons", "ClipBehavior", "ScrollMode"):
        from unittest.mock import Mock
        setattr(stub, name, Mock())
    monkeypatch.setattr(view, "ft", stub)
    _exercise_badges(view, game)


def _exercise_badges(view, game):
    state = app(game)
    dialogs, tasks = [], []

    def show(dialog):
        dialog.open = True
        dialogs.append(dialog)

    def pop():
        dialogs[-1].open = False

    page = SimpleNamespace(update=lambda: None, show_dialog=show, pop_dialog=pop, run_task=tasks.append)
    root = view.build_paldea_journey(page, state, [])
    controls = root.content.controls
    layout = controls[3]
    assert layout.columns == 10 and [c.col["lg"] for c in layout.controls] == [4, 3, 3]
    assert [c.col["sm"] for c in layout.controls] == [10, 5, 5]
    assert all(c.col["xs"] == 10 for c in layout.controls)
    for width in (1040, 1100, 1198):
        for card in layout.controls:
            slots = card.col["lg"]
            available = (width + layout.spacing) * slots / layout.columns - layout.spacing
            row = card.content.controls[2]
            assert row.wrap
            assert slots * view.BADGE_SIZE + (slots - 1) * row.spacing <= available - 2 * (card.padding + 1)
    tiles = [tile.controls[0].controls for card in layout.controls for tile in card.content.controls[2].controls]
    assert len(tiles) == 18
    assert [button.data[0] for _, button, _ in tiles] == list(BADGES)

    async def exercise():
        for key, (image, button, undo) in reversed(list(zip(BADGES, tiles))):
            assert image.opacity < 1 and button.visible and not undo.visible
            assert button.content.value.replace("\n", " ") == "I've earned this badge!"
            assert button.width == button.height == image.width == image.height == view.BADGE_SIZE
            event = SimpleNamespace(control=button)
            await button.on_click(event)
            assert key in state.paldea_badges and image.opacity < 1
            dialog = dialogs[-1]
            assert dialog.content.controls[0].controls[0].content.src == image.src
            assert view.badge_name(key) in dialog.content.controls[1].value
            await button.on_click(event)
            assert key in state.paldea_badges
            await dialog.actions[0].on_click(None)
            await dialog.on_dismiss(None)
            assert image.opacity == 1 and not button.visible and undo.visible
        assert len(dialogs) == 18 and "Glide" in controls[1].controls[1].value
        assert "All levels" in controls[1].controls[0].value
        await tasks[-1]()  # dismissed before first animation frame
        reloaded = view.build_paldea_journey(page, state, [])
        assert reloaded.content.controls[3].controls[0].content.controls[2].controls[0].controls[0].controls[0].opacity == 1
        image, button, undo = tiles[0]
        await undo.on_click(SimpleNamespace(control=undo))
        assert image.opacity < 1 and len(dialogs) == 18
        state.storage.fail = True
        await button.on_click(SimpleNamespace(control=button))
        assert image.opacity < 1 and len(dialogs) == 18 and "Couldn’t" in controls[2].value
        assert controls[2].visible and button.visible and not undo.visible

    asyncio.run(exercise())
