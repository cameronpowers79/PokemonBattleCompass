"""Headless Flet server-side microbenchmark (python -m tools.profile_paldea_map).

Uses an in-memory Journey and a dummy transport that serializes Flet messages
exactly as native IPC does. No disk saves, native client, Flutter frame timing,
or network/IPC latency are measured.
"""
import asyncio
import statistics
import time

import flet as ft
import msgpack
from flet.controls.base_control import BaseControl
from flet.controls.context import _context_page
from flet.messaging.connection import Connection
from flet.messaging.protocol import configure_encode_object_for_msgpack
from flet.messaging.session import Session
from flet.pubsub.pubsub_hub import PubSubHub

from tests.test_phase4d_paldea_items import MemoryStorage
from ui.components.paldea_map import PaldeaMap
from ui.storage.journey_storage import create_journey
from ui.viewmodels.app_state import AppState
from ui.views.paldea_planner_view import PaldeaJourneyView


class DummyTransport(Connection):
    def send_message(self, message):
        msgpack.packb([message.action, message.body],
                      default=configure_encode_object_for_msgpack(BaseControl))


def measure(label, fn, count=12):
    samples = []
    for i in range(count):
        start = time.perf_counter()
        fn(i)
        samples.append((time.perf_counter() - start) * 1000)
    report(label, samples)


def report(label, samples):
    print(f"{label}: {statistics.median(samples):.3f} ms median, "
          f"{max(samples):.3f} ms max ({len(samples)} samples)")


async def main():
    conn = DummyTransport()
    conn.pubsubhub = PubSubHub()
    conn.loop = asyncio.get_running_loop()
    session = Session(conn)
    page = session.page
    _context_page.set(page)
    state = AppState(storage=MemoryStorage())
    state.journey = create_journey(game="Violet", starter="Fuecoco",
                                   team=[{"Pokemon": "Gible", "Level": 7}])
    await state.save_planned_pokemon_ids([
        "garchomp", "dragapult", "salamence", "haxorus", "baxcalibur", "goodra",
    ])
    view = PaldeaJourneyView(page, app_state=state)
    for item in [r["id"] for r in view.items if r["category"] == "tm"][:35]:
        await state.add_manual_item_objective(item_id=item, quantity=1)
    view.refresh_from_app_state()
    page.controls.append(view.build())
    m = view.map_view
    m.side = 600
    selected = m.objectives[0].id
    m.selected_ids = frozenset({selected})
    m._refresh()
    msgpack.packb(session.get_page_patch(),
                  default=configure_encode_object_for_msgpack(BaseControl))
    print(f"{len(m.objectives)} objectives, {len(m.groups)} marker groups")
    measure("Unchanged page update", lambda _: page.update())
    measure("Pulse frame", lambda i: m.set_marker_pulse(selected, 1.2 if i % 2 else 1.5))
    measure("Unchanged map refresh", lambda _: m._refresh())

    large = PaldeaMap(page, objectives=m.objectives, progress=m.progress,
                      expanded=True, story_game="Violet")
    large.side = 600
    large._refresh()
    page.show_dialog(ft.AlertDialog(content=large.panel(600)))
    measure("Scale in same cluster band", lambda i: large._set_zoom_factor(1.2 + i * .01))
    measure("Scale crossing cluster band", lambda i: large._set_zoom_factor(1.9 if i % 2 else 2.1))
    await large._interaction_start(None)
    samples = []
    for _ in range(20):
        start = time.perf_counter()
        await session.dispatch_event(large.viewer._i, "interaction_update", {
            "s": 1.0, "rot": 0.0, "pc": 1, "gfp": {"x": 0, "y": 0},
            "lfp": {"x": 0, "y": 0}, "fpd": {"x": 0, "y": 0}, "hs": 1.0, "vs": 1.0,
        })
        samples.append((time.perf_counter() - start) * 1000)
    report("Dispatched map gesture event", samples)
    page.pop_dialog()
    # Simulate client dismissal in the dummy transport.
    page._dialogs.controls.clear()
    page._dialogs.update()

    checkbox = next(cell.content for row in view._team_planner_table.rows
                    for cell in row.cells if isinstance(cell.content, ft.Checkbox))
    samples = []
    for _ in range(8):
        start = time.perf_counter()
        checkbox.on_change()
        samples.append((time.perf_counter() - start) * 1000)
        page.pop_dialog()
        page._dialogs.controls.clear()
        page._dialogs.update()
    report("Acquired callback", samples)


if __name__ == "__main__":
    asyncio.run(main())
