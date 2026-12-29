"""Map performance contracts, independent of native Flutter rendering."""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import flet as ft

from engine.paldea_objectives import ObjectiveCatalog
from engine.paldea_readiness import Progress
from ui.components.paldea_map import PaldeaMap, GESTURE_UPDATE_MS


def make_map(page, *, expanded=False):
    rows = [
        {"id": key, "pokemon": name, "Game": ["Violet"],
         "primary_acquisition": {"map_locations": [location],
                                 "method": "wild_encounter"}}
        for key, name, location in [
            ("pawmot", "Pawmot", "south_province_area_one"),
            ("clodsire", "Clodsire", "south_province_area_one"),
            ("garchomp", "Garchomp", "west_province_area_one"),
        ]
    ]
    catalog = ObjectiveCatalog("Violet", pokemon_rows=rows)
    view = PaldeaMap(page, previews=tuple(catalog.preview(r["id"]) for r in rows),
                     expanded=expanded, progress=Progress(party_levels=(7,)),
                     story_game="Violet")
    view.side = 600
    view._refresh()
    return view


class PerformanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_pulse_and_selection_preserve_controls(self):
        page = Mock()
        view = make_map(page)
        scene = view.scene.controls
        point = next(p for p, entries in view.groups.items() if len(entries) > 1)
        selected = view.groups[point][0].objective_id
        view.selected_ids = frozenset({selected})
        with patch("ui.components.paldea_map.marker_layer") as build:
            changed = view._refresh()
            self.assertEqual(changed, (view.markers[point],))
            view.set_marker_pulse(selected, 1.58)
            page.update.assert_called_once_with(view.markers[point])
            self.assertEqual(view.markers[point].scale, 1.58)
            view.set_marker_pulse(None)
            self.assertEqual(view.markers[point].scale, 1.0)
            view.selected_ids = frozenset()
            view._refresh()
            self.assertIs(view.scene.controls, scene)
            build.assert_not_called()

    async def test_zoom_split_and_progress_invalidate_layout(self):
        page = Mock()
        view = make_map(page, expanded=True)
        self.assertEqual(view.viewer.interaction_update_interval, GESTURE_UPDATE_MS)
        self.assertGreater(GESTURE_UPDATE_MS, 0)
        scene = view.scene.controls
        singleton = next(p for p, entries in view.groups.items() if len(entries) == 1)
        singleton_control = view.markers[singleton]
        hotspots = view.story_hotspots
        await view._interaction_start(None)
        await view._interaction_update(SimpleNamespace(scale=1.5))
        self.assertIs(view.scene.controls, scene)
        page.update.assert_not_called()
        await view._interaction_update(SimpleNamespace(scale=2.2))
        self.assertIsNot(view.scene.controls, scene)
        self.assertIn(view.scene, page.update.call_args.args)
        self.assertEqual(len(view._marker_styles), 3)
        self.assertIs(view.markers[singleton], singleton_control)
        self.assertIs(view.story_hotspots, hotspots)
        split_scene = view.scene.controls
        view.update_progress(Progress(party_levels=(60,)))
        self.assertIsNot(view.scene.controls, split_scene)
        self.assertEqual(view.zoom_factor, 2.2)
        view.selected_ids = frozenset({"preview:pawmot"})
        view.filter_id = "highlighted"
        view._refresh()
        self.assertEqual(len(view._marker_styles), 1)

    async def test_camera_requests_keep_latest(self):
        view = make_map(Mock(), expanded=True)
        started, release = asyncio.Event(), asyncio.Event()
        calls = []
        async def focus(scale):
            calls.append(scale)
            if len(calls) == 1:
                started.set()
                await release.wait()
        view._focus = focus
        first = asyncio.create_task(view._request_zoom(2))
        await started.wait()
        await view._request_zoom(4)
        await view._request_zoom(6)
        await view._reset(None)
        await view._request_zoom(4)
        release.set()
        await first
        self.assertEqual(calls, [2, 4])
        self.assertFalse(view._zoom_running)
        self.assertIsNone(view._pending_zoom)
        self.assertFalse(view.selected_ids)

    async def test_mounted_flet_pulse_sends_marker_patch_only(self):
        # Exercise Flet's actual server-side object diff, without a GUI client.
        import msgpack
        from flet.controls.base_control import BaseControl
        from flet.controls.context import _context_page
        from flet.messaging.connection import Connection
        from flet.messaging.protocol import ClientAction, configure_encode_object_for_msgpack
        from flet.messaging.session import Session
        from flet.pubsub.pubsub_hub import PubSubHub

        class Capture(Connection):
            def __init__(self):
                super().__init__()
                self.messages = []
            def send_message(self, message):
                self.messages.append(message)
                # Native IPC encodes each patch; encoding captures structural
                # snapshots used by Flet's next reconciliation.
                msgpack.packb([message.action, message.body],
                              default=configure_encode_object_for_msgpack(BaseControl))

        connection = Capture()
        connection.pubsubhub = PubSubHub()
        connection.loop = asyncio.get_running_loop()
        session = Session(connection)
        page = session.page
        token = _context_page.set(page)
        try:
            view = make_map(page)
            point = next(p for p, entries in view.groups.items() if len(entries) > 1)
            objective_id = view.groups[point][0].objective_id
            view.selected_ids = frozenset({objective_id})
            view._refresh()
            page.controls.append(view.panel())
            msgpack.packb(session.get_page_patch(),
                          default=configure_encode_object_for_msgpack(BaseControl))
            # Real desktop first layout or responsive change replaces keyed
            # markers at the same geographic anchors.
            view.side = 520
            view._patch(view._refresh())
            marker = view.markers[point]
            self.assertFalse(hasattr(marker, "_frozen"))
            connection.messages.clear()
            view.set_marker_pulse(objective_id, 1.58)
            patches = [m.body for m in connection.messages if m.action == ClientAction.PATCH_CONTROL]
            self.assertEqual([p.id for p in patches], [marker._i])
            self.assertIs(marker.page, page)
            self.assertEqual(marker.scale, 1.58)
            # Also exercise the actual planner selection route: update_progress
            # refreshes selection styles, and the parent page commits them.
            view.selected_ids = frozenset()
            view.update_progress(view.progress)
            page.update()
            self.assertEqual(marker.scale, 1.0)
            view.selected_ids = frozenset({objective_id})
            view.update_progress(view.progress)
            page.update()
            view.set_marker_pulse(objective_id, 1.58)
            # Defensive path: even if Flet freezes a live marker in another
            # reconciliation scenario, replace just that marker safely.
            object.__setattr__(marker, "_frozen", True)
            connection.messages.clear()
            view.set_marker_pulse(objective_id, 1.3)
            replacement = view.markers[point]
            self.assertIsNot(replacement, marker)
            self.assertFalse(hasattr(replacement, "_frozen"))
            self.assertIs(replacement.page, page)
            self.assertEqual(replacement.scale, 1.3)
            self.assertIn(view.scene._i, [m.body.id for m in connection.messages
                                          if m.action == ClientAction.PATCH_CONTROL])
            connection.messages.clear()
            view.set_marker_pulse(objective_id, 1.4)
            self.assertIs(view.markers[point], replacement)
            self.assertEqual([m.body.id for m in connection.messages
                              if m.action == ClientAction.PATCH_CONTROL], [replacement._i])
            singleton = next(p for p, entries in view.groups.items() if len(entries) == 1)
            control = view.markers[singleton]
            view._set_zoom_factor(2.2)
            self.assertIs(view.markers[singleton], control)
            self.assertIs(control.page, page)
            view._set_zoom_factor(1.5)
            self.assertIs(view.markers[singleton], control)
            view.set_marker_pulse(objective_id, 1.2)
            self.assertEqual(view.markers[point].scale, 1.2)
        finally:
            _context_page.reset(token)
