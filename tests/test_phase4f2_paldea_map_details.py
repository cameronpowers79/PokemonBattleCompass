"""Map detail sizing, camera preservation and current-priority filter."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock, patch

import flet as ft

from engine.paldea_objectives import filter_objectives
from tests.test_phase4f1_paldea_performance import make_map
from tests import test_phase4e_paldea_planner as planner_tests


class MapDetailsTests(unittest.IsolatedAsyncioTestCase):
    async def test_details_do_not_touch_native_camera_or_open_route(self):
        for expanded in (False, True):
            with self.subTest(expanded=expanded):
                page = Mock()
                view = make_map(page, expanded=expanded)
                view._set_zoom_factor(4)
                view._focus = AsyncMock()
                key = view.viewer.key
                viewport = view.viewport
                layer = view.detail_layer
                with patch.object(ft.InteractiveViewer, "_invoke_method", new_callable=AsyncMock) as invoke:
                    for open_marker in (
                        view.story_hotspots["cortondo"].on_click,
                        view._marker_click_handler(next(iter(view.groups))),
                        view.story_hotspots["pokemon_league"].on_click,
                        view._show_unmapped,
                    ):
                        page.update.reset_mock()
                        await open_marker(None)
                        self.assertEqual(len(layer.controls), 2)
                        self.assertEqual(page.update.call_args.args, (layer,))
                        self.assertIs(view.viewport, viewport)
                        self.assertIs(view.viewport.controls[0], view.viewer)
                        self.assertIs(view.viewport.controls[-1], layer)
                        self.assertIs(view.viewer.key, key)
                        self.assertEqual(view.zoom_factor, 4)
                        if not expanded:
                            self.assertEqual(view.zoom_slider.value, 4)
                        # Both close button and the scrim use the same isolated patch.
                        card = layer.controls[1].content
                        await card.content.controls[-1].controls[0].on_click(None)
                        self.assertFalse(layer.controls)
                        self.assertEqual(page.update.call_args.args, (layer,))
                        await open_marker(None)
                        await layer.controls[0].on_click(None)
                        self.assertFalse(layer.controls)
                    view._focus.assert_not_awaited()
                    invoke.assert_not_awaited()
                    page.show_dialog.assert_not_called()
                    page.pop_dialog.assert_not_called()

    async def test_compact_dialogs_and_league(self):
        page = Mock()
        view = make_map(page)
        for badge in ("cortondo", "segin", "stony_cliff", "false_dragon"):
            await view.story_hotspots[badge].on_click(None)
            d = view.detail_layer.controls[1].content
            self.assertIsNone(d.height)
            self.assertTrue(d.content.tight)
            self.assertEqual(d.content.scroll, ft.ScrollMode.AUTO)
            self.assertIsNone(d.content.controls[1].scroll)
        await view.story_hotspots["pokemon_league"].on_click(None)
        d = view.detail_layer.controls[1].content
        self.assertEqual(d.height, 510)
        self.assertEqual(d.content.scroll, ft.ScrollMode.AUTO)
        for point in view.groups:
            await view._marker_click_handler(point)(None)
            d = view.detail_layer.controls[1].content
            self.assertIsNone(d.height)
            self.assertTrue(d.content.tight)
            self.assertEqual(d.content.scroll, ft.ScrollMode.AUTO)

    async def test_open_detail_does_not_recenter_on_viewport_size_event(self):
        page = Mock()
        view = make_map(page)
        view._set_zoom_factor(4)
        with patch.object(ft.InteractiveViewer, "_invoke_method", new_callable=AsyncMock) as invoke:
            await view.story_hotspots["cortondo"].on_click(None)
            await view._size_changed(SimpleNamespace(width=590, height=590))
            invoke.assert_not_awaited()
            self.assertEqual(view.zoom_factor, 4)
            await view._close_map_details(None)
            self.assertFalse(view.detail_layer.controls)

    async def test_current_filter_excludes_previews_and_other_objectives(self):
        view = make_map(Mock())
        from dataclasses import replace
        objectives = tuple(replace(p, id=p.id.replace("preview:", "pokemon:"), preview=False)
                           for p in view.previews.values())
        ids = frozenset({objectives[0].id, next(iter(view.previews))})
        self.assertEqual(filter_objectives((*objectives, *view.previews.values()), "current",
                                           current_ids=ids), (objectives[0],))


class CurrentObjectivesTests(unittest.IsolatedAsyncioTestCase):
    async def test_filter_tracks_actual_card_and_expanded_map(self):
        setup = planner_tests.PlannerTests()
        await setup.asyncSetUp()
        state, view, page = setup.state, setup.view, setup.page
        page.width, page.height = 1100, 900
        # Planned Pokémon and manually tracked items, more than six priorities.
        await setup.select(["garchomp", "dratini_sv", "ceruledge", "salamence", "haxorus", "goodra"])
        for item in ("tm078_dragon_claw", "tm133_earth_power", "tm065_air_slash",
                     "tm086_rock_slide", "tm088_swords_dance", "tm089_body_press"):
            self.assertTrue(await state.add_manual_item_objective(item_id=item, quantity=1))
        view.refresh_from_app_state()
        view.build()
        m = view.map_view
        m.side = 500
        m._set_zoom_factor(3.25)
        m.marker_filter.value = "current"
        await m._filter(SimpleNamespace(control=m.marker_filter))
        self.assertIn("Current Objectives Only", [o.text for o in m.marker_filter.options])

        def check(surface):
            expected = set(view._current_objective_ids())
            self.assertEqual(surface.current_objective_ids, expected)
            self.assertEqual(len(expected), 6)
            pending = {o.id for o in surface.objectives}
            self.assertGreater(len(pending), len(expected))
            visible = {row.objective_id for rows in surface.groups.values() for row in rows}
            visible |= {o.id for o in surface.missing}
            self.assertEqual(visible, expected & pending)
            self.assertEqual(surface.filter_id, "current")
            return expected

        before = check(m)
        await m._expand(None)
        expanded_dialog = page.show_dialog.call_args.args[0]
        large = m._expanded_map
        large.side = 650
        large._set_zoom_factor(4)
        large._refresh()
        self.assertEqual(check(large), before)

        # Complete a displayed objective. The next priority should enter the
        # actual card and both camera-independent map filters.
        item = next((i[5:] for i in before if i.startswith("item:")), None)
        if item:
            await view._set_item_quantity(item, view._required_item_quantity(item))
            completed = "item:" + item
        else:
            pokemon = next(i[8:] for i in before if i.startswith("pokemon:"))
            await setup.select([i for i in view.planned_pokemon_ids if i != pokemon])
            completed = "pokemon:" + pokemon
        after = check(m)
        self.assertNotIn(completed, after)
        self.assertNotEqual(before, after)
        self.assertEqual(check(large), after)
        self.assertEqual((m.zoom_factor, large.zoom_factor), (3.25, 4))
        await expanded_dialog.on_dismiss(None)
        self.assertIsNone(m._expanded_map)

    async def test_mounted_planner_marker_and_dialog_patch(self):
        import asyncio
        import msgpack
        from flet.controls.base_control import BaseControl
        from flet.controls.context import _context_page
        from flet.messaging.connection import Connection
        from flet.messaging.protocol import ClientAction, configure_encode_object_for_msgpack
        from flet.messaging.session import Session
        from flet.pubsub.pubsub_hub import PubSubHub
        from ui.views.paldea_planner_view import PaldeaJourneyView

        class Capture(Connection):
            def __init__(self):
                super().__init__()
                self.messages = []
            def send_message(self, message):
                self.messages.append(message)
                msgpack.packb([message.action, message.body],
                              default=configure_encode_object_for_msgpack(BaseControl))

        setup = planner_tests.PlannerTests()
        await setup.asyncSetUp()
        await setup.state.save_planned_pokemon_ids(["garchomp"])
        connection = Capture()
        connection.pubsubhub = PubSubHub()
        connection.loop = asyncio.get_running_loop()
        session = Session(connection)
        page = session.page
        token = _context_page.set(page)
        try:
            view = PaldeaJourneyView(page, app_state=setup.state)
            root = view.build()
            m = view.map_view
            m.side = 500
            m._refresh()
            page.controls.append(root)
            msgpack.packb(session.get_page_patch(),
                          default=configure_encode_object_for_msgpack(BaseControl))
            viewer_id = m.viewer._i
            self.assertIs(m.viewer.page, page)
            point = next(iter(m.groups))
            with patch.object(ft.InteractiveViewer, "_invoke_method", new_callable=AsyncMock) as invoke:
                layer_id = m.detail_layer._i
                for click in (m.story_hotspots["cortondo"].on_click, m._marker_click_handler(point),
                              m.story_hotspots["pokemon_league"].on_click):
                    connection.messages.clear()
                    await click(None)
                    self.assertEqual(m.viewer._i, viewer_id)
                    self.assertIs(m.viewer.page, page)
                    self.assertFalse(hasattr(m.viewer, "_frozen"))
                    self.assertEqual(m.detail_layer._i, layer_id)
                    patches = [msg.body.id for msg in connection.messages
                               if msg.action == ClientAction.PATCH_CONTROL]
                    self.assertIn(layer_id, patches)
                    self.assertNotIn(viewer_id, patches)
                    self.assertNotIn(m.viewport._i, patches)
                    self.assertNotIn(page._dialogs._i, patches)
                    connection.messages.clear()
                    await m._close_map_details(None)
                    self.assertEqual([msg.body.id for msg in connection.messages
                                      if msg.action == ClientAction.PATCH_CONTROL], [layer_id])
                    self.assertFalse(m.detail_layer.controls)
                    self.assertFalse(hasattr(m.detail_layer, "_frozen"))
                    invoke.assert_not_awaited()
                m.marker_filter.value = "current"
                await m._filter(SimpleNamespace(control=m.marker_filter))
                self.assertEqual(m.viewer._i, viewer_id)
                self.assertIs(m.viewer.page, page)
        finally:
            _context_page.reset(token)


if __name__ == "__main__":
    unittest.main()
