"""Verify the interactive map contract without a native desktop session."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

ft = pytest.importorskip("flet")
from engine.paldea_objectives import ObjectiveCatalog
from ui.components.paldea_map import MAP_ASSET, MAP_SIZE, PaldeaMap, build_paldea_map, MARKER_SIZE


def test_square_scene_and_marker_geometry():
    async def exercise():
        catalog = ObjectiveCatalog("Violet")
        view = PaldeaMap(Mock(), previews=(catalog.preview("glimmora"),))
        assert view.image.src == MAP_ASSET == "paldea_map_base.png"
        assert view.scene.controls[0] is view.image
        assert view.viewer.content is view.scene
        assert view.viewer.pan_enabled and not view.viewer.scale_enabled
        assert view.viewer.min_scale == 1 and view.viewer.max_scale == 6
        assert view.panel().content.controls[2].aspect_ratio == 1
        assert not any(marker.visible for marker in view.markers.values())
        for side in (320, 600, 750):
            view.side = side
            view._refresh()
            for point, marker in view.markers.items():
                assert marker.visible
                assert marker.left + MARKER_SIZE / 2 == pytest.approx(point.x * side)
                assert marker.top + MARKER_SIZE / 2 == pytest.approx(point.y * side)
    asyncio.run(exercise())


def test_material_zoom_reset_and_resize(monkeypatch):
    async def exercise():
        invoke = AsyncMock()
        monkeypatch.setattr(ft.InteractiveViewer, "_invoke_method", invoke)
        page = Mock()
        view = PaldeaMap(page, catalog=ObjectiveCatalog("Violet"))
        await view._size_changed(SimpleNamespace(width=600, height=600))
        invoke.assert_not_awaited()
        view.material_dropdown.value = "glimmora"
        await view._select_material(SimpleNamespace(control=view.material_dropdown))
        invoke.assert_not_awaited()
        point = view.material_objective.markers[0].point
        assert point in view.markers
        await view._marker_click_handler(point)(None)
        assert view.selected_ids == frozenset({"material:glimmet"})
        await view._close_map_details(None)
        await view._zoom(SimpleNamespace(control=SimpleNamespace(data=4)))

        def check_focus(scale, side):
            calls = invoke.await_args_list[-3:]
            assert [c.args[0] for c in calls] == ["reset", "zoom", "pan"]
            assert calls[1].kwargs["arguments"]["factor"] == scale
            args = calls[2].kwargs["arguments"]
            assert args["dx"] == pytest.approx(side * (0.5 / scale - point.x))
            assert args["dy"] == pytest.approx(side * (0.5 / scale - point.y))

        check_focus(4, 600)
        assert view.zoom_slider.value == 4
        await view._zoom(SimpleNamespace(control=SimpleNamespace(data=6)))
        check_focus(6, 600)
        await view._size_changed(SimpleNamespace(width=450, height=450))
        check_focus(6, 450)
        await view._reset(None)
        assert view.selected_point is None and not view.selected_ids
        assert view.zoom_slider.value == 1
        assert invoke.await_args.args[0] == "reset"
        assert len(view.markers) == 2  # Reset changes the camera, not objectives.
        await view._clear_material(None)
        assert not view.markers

    asyncio.run(exercise())


def test_expanded_view_is_independent():
    async def exercise():
        page = Mock(width=1100, height=900)
        objective = ObjectiveCatalog("Violet").preview("glimmora")
        point = objective.markers[0].point
        view = PaldeaMap(page, previews=(objective,), selected_point=point,
                         selected_ids=frozenset({objective.id}))
        await view._expand(None)
        dialog = page.show_dialog.call_args.args[0]
        panel = dialog.content
        toolbar, map_container, *_ = panel.content.controls
        assert panel.width > 600
        assert map_container.content is not view.viewer
        large = toolbar.controls[-1].on_click.__self__
        assert large.expanded and large.selected_point == view.selected_point
        assert point in large.markers
        large.selected_point = None
        assert view.selected_point == point
        await large._close(None)
        page.pop_dialog.assert_called_once_with()
        assert isinstance(build_paldea_map(page), ft.Container)
    asyncio.run(exercise())


def test_embedded_slider_layout_and_expanded_controls():
    view = PaldeaMap(Mock())
    toolbar, filters, map_container, *_ = view.panel().content.controls
    assert filters.controls[0] is view.marker_filter
    assert [c.content for c in toolbar.controls if isinstance(c, ft.TextButton)] == ["Reset"]
    assert map_container.content is view.viewport
    assert isinstance(view.viewport, ft.Stack)
    assert view.viewport.controls[0] is view.viewer
    assert view.viewport.controls[1].left == 8 and view.viewport.controls[1].top == 8
    assert view.zoom_slider in view.viewport.controls[1].content.controls
    assert view.viewer.pan_enabled and not view.viewer.scale_enabled
    assert view.viewer.on_interaction_update is None
    large = PaldeaMap(Mock(), expanded=True)
    toolbar, map_container, filters, *_ = large.panel().content.controls
    assert [c.content for c in toolbar.controls if isinstance(c, ft.TextButton)] == ["2×", "4×", "6×", "Reset"]
    assert large.zoom_slider is None and large.viewer.scale_enabled
    assert large.viewport is large.viewer and map_container.content is large.viewer
    assert filters.controls[0] is large.marker_filter


def test_slider_zoom_focus_and_split_groups(monkeypatch):
    async def exercise():
        invoke = AsyncMock()
        monkeypatch.setattr(ft.InteractiveViewer, "_invoke_method", invoke)
        rows = [{"id":id_, "pokemon":name, "Game":["Violet"],
                 "primary_acquisition":{"map_locations":["south_province_area_one"], "method":"wild_encounter"}}
                for id_, name in (("pawmot","Pawmot"),("clodsire","Clodsire"))]
        catalog = ObjectiveCatalog("Violet",pokemon_rows=rows)
        view = PaldeaMap(Mock(), previews=(catalog.preview("pawmot"), catalog.preview("clodsire")))
        await view._size_changed(SimpleNamespace(width=600, height=600))
        assert view.status.value.startswith("1 marker")
        view.zoom_slider.value = 2.5
        await view.zoom_slider.on_change_end(SimpleNamespace(control=view.zoom_slider))
        assert [call.args[0] for call in invoke.await_args_list[-3:]] == ["reset", "zoom", "pan"]
        assert invoke.await_args_list[-2].kwargs["arguments"]["factor"] == 2.5
        assert view.zoom_factor == 2.5 and view.zoom_label.value == "2.5×"
        assert view.status.value.startswith("2 markers")
        view.zoom_slider.value = 1.5
        await view._slider_zoom(SimpleNamespace(control=view.zoom_slider))
        assert invoke.await_args_list[-2].kwargs["arguments"]["factor"] == 1.5
        assert view.status.value.startswith("1 marker")
        view.zoom_slider.value = 1
        await view._slider_zoom(SimpleNamespace(control=view.zoom_slider))
        assert invoke.await_args.args == ("reset",)
        assert view.zoom_factor == view.zoom_slider.value == 1
    asyncio.run(exercise())


def test_shell_scroll_restore_is_gen9_journey_only():
    from ui.components.app_shell import AppShell

    async def exercise():
        shell = AppShell.__new__(AppShell)
        shell.scroll_host = Mock()
        shell.scroll_host.scroll_to = AsyncMock()
        shell._scroll_pixels = 300.0
        shell.game = "Violet"
        shell.active_view = "my_journey"
        assert shell.scroll_position == 300.0
        await shell.restore_paldea_map_scroll(300.0)
        shell.scroll_host.scroll_to.assert_awaited_once_with(offset=300.0, duration=0)
        shell.active_view = "my_team"
        await shell.restore_paldea_map_scroll(0)
        shell.active_view, shell.game = "my_journey", "Sword"
        await shell.restore_paldea_map_scroll(0)
        assert shell.scroll_host.scroll_to.await_count == 1

    asyncio.run(exercise())
