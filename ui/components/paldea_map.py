"""Interactive Paldea map. Objective and preview selection are presentation-only."""
from __future__ import annotations

import asyncio
import math
import logging
from functools import partial
from itertools import count

import flet as ft

from engine.paldea_locations import MapPoint, paldea_locations
from engine.paldea_objectives import (
    FILTERS, MapObjective, ObjectiveCatalog, ObjectiveMarker, filter_objectives, group_markers,
)
from engine.paldea_readiness import Progress, assess
from engine.paldea_materials import MaterialLocator
from engine.paldea_story_markers import StoryMarker, story_markers
from ui.constants import ASSETS_DIR, SPRITE_DIR
from ui.gen9_battle_art import resolve_artwork, trainer_art_candidates
from ui.rendering import asset_exists, get_item_sprite_src, slugify_item_name
from ui.theme import (BORDER_DEFAULT, CARD_RADIUS, PRIMARY_BLUE_LIGHT, SURFACE_RAISED,
                      TEXT_PRIMARY, TEXT_SECONDARY, FONT_FAMILY_HEADER, SUCCESS, WARNING, DANGER)

_REGISTRY = paldea_locations()
MAP_ASSET = _REGISTRY.map_asset
MAP_SIZE = _REGISTRY.reference_size[0]
MAX_ZOOM = 6
FOCUS_ZOOM = 4
EMBEDDED_SIZE = 600
MARKER_SIZE = 28
SPLIT_ZOOM = 2.0
SPLIT_MARKER_SIZE = 22
# Camera motion itself is native; Python only needs periodic clustering samples.
GESTURE_UPDATE_MS = 50
_MARKER_INSTANCE_IDS = count()
_VIEWER_INSTANCE_IDS = count()
_LOG = logging.getLogger(__name__)
RISK_COLORS = {"low": SUCCESS, "caution": WARNING, "high": DANGER, "unknown": "#9AA6B5"}
RISK_ORDER = {"low": 0, "unknown": 1, "caution": 2, "high": 3}
ACCESS_ORDER = {"available": 0, "unverified": 1, "unavailable": 2}
ACCESS_LABELS = {"available": "No known access restriction", "unverified": "Access unverified", "unavailable": "Not yet accessible"}
ACCESS_FILTERS = {"available": "All Available Objectives", "unavailable": "All Unavailable Objectives",
                  "unverified": "Unverified Access"}



def _marker_asset(marker: ObjectiveMarker) -> str:
    if marker.asset and asset_exists(ASSETS_DIR / marker.asset):
        return marker.asset
    if marker.kind == "item":
        # All SV catalog rows supply an explicit sprite. Try the shared item
        # resolver and alternate local folder conventions if a sprite is missing.
        shared = get_item_sprite_src(marker.target)
        if shared:
            return shared
        if marker.asset.startswith("raw/pokesprite/items/tm/"):
            return ""
        slug = slugify_item_name(marker.target)
        folders = ("evo-item", "hold-item", "other-item", "ev-item", "berry", "berries", "material")
        stems = (slug, slug.removesuffix("-berry")) if slug.endswith("-berry") else (slug,)
        for folder in folders:
            for stem in stems:
                candidate = f"raw/pokesprite/items/{folder}/{stem}.png"
                if asset_exists(ASSETS_DIR / candidate):
                    return candidate
        return ""
    if marker.kind in {"pokemon", "material"}:
        path = resolve_artwork(marker.target, gen9_root=ASSETS_DIR / "raw" / "pokesprite" / "pokemon-gen9",
                               gen8_root=SPRITE_DIR, exists=asset_exists)
        if path is not None:
            return path.relative_to(ASSETS_DIR).as_posix()
    return marker.asset


def marker_layer(point: MapPoint, records: tuple[ObjectiveMarker, ...], selected: bool, on_click, side: float,
                 *, size=MARKER_SIZE, offset=(0.0, 0.0), split=False, progress=None, pulse_scale=1.0) -> ft.Container:
    """One exact anchor per group. Only the small marker receives click events."""
    first = records[0]
    count = len({m.objective_id for m in records})
    if first.kind in {"pokemon", "material"}:
        icon = ft.Icons.CATCHING_POKEMON
    elif first.asset.startswith("raw/pokesprite/items/tm/"):
        icon = ft.Icons.ALBUM
    elif first.target.endswith(" Berry"):
        icon = ft.Icons.ECO
    else:
        icon = ft.Icons.INVENTORY_2_OUTLINED
    fallback = ft.Icon(icon, size=16, color=TEXT_PRIMARY)
    asset = _marker_asset(first)
    visual = (ft.Image(src=asset, width=size-6, height=size-6, fit=ft.BoxFit.CONTAIN,
                       error_content=fallback) if asset else fallback)
    contents = [ft.Container(content=visual, width=size - 2, height=size - 2,
                             alignment=ft.Alignment.CENTER)]
    risk_color = PRIMARY_BLUE_LIGHT
    readiness_hint = ""
    if progress is not None:
        ratings = [assess(m, progress) for m in records]
        risk = max((r.risk for r in ratings), key=lambda value: RISK_ORDER[value])
        access = max((r.access for r in ratings), key=lambda value: ACCESS_ORDER[value])
        risk_color = RISK_COLORS[risk]
        # Preserve the risk color when selected (the gold border indicates selection).
        contents.append(ft.Container(left=0, bottom=0, width=7, height=7, border_radius=4,
                                     bgcolor=risk_color, border=ft.Border.all(1, "#152030")))
        if access != "available":
            contents.append(ft.Container(
                content=ft.Text("?" if access == "unverified" else "×", size=9, weight=ft.FontWeight.BOLD,
                                color="#FFFFFF", text_align=ft.TextAlign.CENTER),
                right=0, top=0, width=12, height=12, bgcolor="#775923" if access == "unverified" else "#9C3434",
                border_radius=6, alignment=ft.Alignment.CENTER,
            ))
        readiness_hint = f" · {risk.title()} level risk · {ACCESS_LABELS[access]}"
    if count > 1:
        contents.append(ft.Container(
            content=ft.Text(f"+{count - 1}", size=9, weight=ft.FontWeight.BOLD, color="#FFFFFF"),
            bgcolor="#183A61", border_radius=8, padding=2, right=0, bottom=0,
        ))
    names = ", ".join(dict.fromkeys(m.title for m in records))
    # Stable for this instance (including every pulse frame), but not for a
    # newly constructed marker at the same location. Flet 0.86 reconciles
    # different instances with the same explicit key as frozen controls.
    marker_key = (f"paldea-marker:{point.x}:{point.y}:"
                  f"{first.objective_id if split else 'group'}:{next(_MARKER_INSTANCE_IDS)}")
    ring = ft.Container(
        key=ft.ValueKey(marker_key),
        animate_scale=ft.Animation(300, ft.AnimationCurve.EASE_OUT_BACK),
        content=ft.Stack(contents), width=size, height=size,
        left=point.x * side - size / 2 + offset[0], top=point.y * side - size / 2 + offset[1],
        visible=side > 0, scale=pulse_scale,
        bgcolor="#D9151E2D", border_radius=size / 2,
        border=ft.Border.all(2 if selected or progress is not None else 1, "#FFE66D" if selected else risk_color),
        on_click=on_click, tooltip=f"{first.location_name} · {names}" + readiness_hint + (" · Spread from shared anchor" if split else ""),
    )
    return ring


class PaldeaMap:
    """Independent camera on each surface; same objective coordinate layer."""

    def __init__(self, page, *, catalog: ObjectiveCatalog | None = None,
                 objectives: tuple[MapObjective, ...] = (), previews: tuple[MapObjective, ...] = (),
                 expanded=False, selected_point: MapPoint | None = None,
                 selected_ids: frozenset[str] = frozenset(), filter_id="all", progress: Progress | None = None,
                 story_game: str | None = None, on_objective_selected=None,
                 current_objective_ids: frozenset[str] = frozenset(),
                 material_locator: MaterialLocator | None = None, material_query: str | None = None,
                 material_previous_filter: str = "all"):
        self.page = page
        self.on_objective_selected = on_objective_selected
        self.progress = progress
        self.catalog = catalog
        self.story_game = story_game or (catalog.game if catalog is not None else None)
        self.story_opponents = story_markers(self.story_game) if self.story_game else ()
        self.story_hotspots: dict[str, ft.Container] = {}
        self.objectives = objectives
        self.current_objective_ids = frozenset(current_objective_ids)
        self._expanded_map = None
        self._camera_epoch = 0
        self._active_dialog = None
        self.previews = {p.id: p for p in previews}
        self.material_locator = material_locator or (MaterialLocator(catalog) if catalog is not None else None)
        self.material_query = material_query
        self.material_objective = (self.material_locator.locate(material_query, progress)
                                   if self.material_locator is not None and material_query else None)
        self._material_previous_filter = material_previous_filter
        self._material_previous_selection = (selected_ids, selected_point)
        self.expanded = expanded
        self.selected_point = selected_point
        self.selected_ids = selected_ids
        self.pulse_objective_id: str | None = None
        self.pulse_scale = 1.0
        self.filter_id = filter_id
        self.side = 0.0
        self.zoom_factor = 1.0
        self._gesture_start_zoom = 1.0
        self.lock = asyncio.Lock()
        self._pending_zoom = None
        self._zoom_running = False
        self._layout_key = None
        self._marker_styles = []
        self.image = ft.Image(src=MAP_ASSET, fit=ft.BoxFit.CONTAIN,
                              semantics_label="Map of Paldea",
                              error_content=ft.Text("Map unavailable. Check assets/paldea_map_base.png.",
                                                    color=TEXT_PRIMARY))
        self.scene = ft.Stack([self.image], fit=ft.StackFit.EXPAND)
        self.viewer = ft.InteractiveViewer(
            key=ft.ValueKey(f"paldea-viewer:{next(_VIEWER_INSTANCE_IDS)}"),
            content=self.scene, min_scale=1, max_scale=MAX_ZOOM,
            constrained=True, pan_enabled=True, scale_enabled=expanded,
            scale_factor=320, clip_behavior=ft.ClipBehavior.HARD_EDGE,
            on_size_change=self._size_changed, size_change_interval=100,
            interaction_update_interval=GESTURE_UPDATE_MS,
            on_interaction_start=self._interaction_start if expanded else None,
            on_interaction_update=self._interaction_update if expanded else None,
        )
        self.zoom_slider = None
        self.zoom_label = None
        # Keep a permanently mounted, independent layer above the native
        # camera. An empty Stack does not intercept map gestures. Detail
        # popups mutate only this layer, not the viewer or its parent.
        self.detail_layer = ft.Stack([], left=0, top=0, right=0, bottom=0,
                                     fit=ft.StackFit.EXPAND,
                                     key=ft.ValueKey(f"paldea-details:{next(_VIEWER_INSTANCE_IDS)}"))
        self.viewport = ft.Stack([self.viewer, self.detail_layer], fit=ft.StackFit.EXPAND)
        if not expanded:
            # Gesture scaling (including the wheel) is disabled on the embedded
            # viewer. The slider calls programmatic zoom; dragging still pans.
            self.zoom_slider = ft.Slider(min=1, max=MAX_ZOOM, divisions=20,
                                         value=1, label="{value}×", round=2,
                                         width=156, on_change_end=self._slider_zoom)
            self.zoom_label = ft.Text("1×", size=12, color=TEXT_PRIMARY, width=42,
                                      text_align=ft.TextAlign.RIGHT)
            zoom_overlay = ft.Container(
                left=8, top=8,
                content=ft.Row([ft.Text("Zoom", size=12, color=TEXT_PRIMARY), self.zoom_slider, self.zoom_label], spacing=0),
                padding=ft.Padding(left=10, right=8, top=0, bottom=0),
                bgcolor="#E6151E2D", border_radius=8,
                border=ft.Border.all(1, BORDER_DEFAULT),
                tooltip="Zoom to the selected location or map center",
            )
            self.viewport.controls.insert(1, zoom_overlay)
        self.marker_filter = ft.Dropdown(
            label="Show markers", value=filter_id, width=230,
            options=[ft.DropdownOption(key=k, text=v)
                     for k,v in {**FILTERS, **(ACCESS_FILTERS if progress is not None else {})}.items()
                     if k != "materials" or self.material_locator is not None],
            on_select=self._filter,
        )
        self.status = ft.Text(size=12, color=TEXT_SECONDARY, expand=True)
        self.unmapped_button = ft.TextButton(content="Unmapped", on_click=self._show_unmapped, visible=False)
        self.progress_summary = ft.Text(size=12, color=TEXT_SECONDARY)
        self.material_dropdown = None
        self.material_clear = None
        self.material_status = None
        if self.material_locator is not None:
            self.material_dropdown = ft.Dropdown(
                label="Material Locator", hint_text="Search Pokémon or evolution",
                expand=True, editable=True, enable_filter=True, menu_height=280,
                value=material_query,
                options=[ft.DropdownOption(key=key, text=name)
                         for key, name in self.material_locator.options],
                on_select=self._select_material,
            )
            self.material_clear = ft.TextButton(content="Clear", on_click=self._clear_material,
                                                disabled=self.material_objective is None)
            self.material_status = ft.Text(size=12, color=TEXT_SECONDARY, visible=False)
            self._update_material_status()
        self.markers: dict[MapPoint, ft.Container] = {}
        self.groups: dict[MapPoint, tuple[ObjectiveMarker, ...]] = {}
        self.missing: list[MapObjective] = []
        self._refresh()

    def _refresh(self):
        all_objectives = (*self.objectives, *self.previews.values(),
                          *((self.material_objective,) if self.material_objective else ()))
        # Selection and pulse state do not change geometry (except when the
        # Highlighted filter controls visibility). Keep mounted marker controls
        # and their animations alive instead of resolving art and readiness again.
        layout_key = (all_objectives, self.progress, self.side,
                      self.zoom_factor >= SPLIT_ZOOM, self.filter_id,
                      self.selected_ids if self.filter_id == "highlighted" else None,
                      self.current_objective_ids if self.filter_id == "current" else None)
        previous_key = self._layout_key
        if layout_key == previous_key:
            return self._sync_marker_styles()
        # A split/merge changes only multi-objective anchors. Singletons and
        # printed story hit targets keep their existing geometry and artwork.
        band_only = (previous_key is not None
                     and previous_key[:3] == layout_key[:3]
                     and previous_key[4:] == layout_key[4:])
        previous_markers = self.markers if band_only else {}
        previous_styles = {id(control): (border, factory)
                           for control, _, border, factory in self._marker_styles} if band_only else {}
        self._marker_styles = []
        if self.filter_id in ACCESS_FILTERS and self.progress is not None:
            # Filter individual sources, not an entire Pokémon with mixed availability.
            from dataclasses import replace
            visible = tuple(replace(o, markers=tuple(m for m in o.markers
                                if assess(m, self.progress).access == self.filter_id),
                                    missing=o.missing if self.filter_id == "unverified" else ())
                            for o in all_objectives if o.kind != "material")
            visible = tuple(o for o in visible if o.markers or o.missing)
        else:
            visible = filter_objectives(all_objectives, self.filter_id, self.selected_ids,
                                        current_ids=self.current_objective_ids)
        if self.progress is not None:
            avg = self.progress.average_level
            self.progress_summary.value = (f"Party average Lv. {avg:.1f}" if avg is not None else "Party level unknown") + (
                " · All levels obey" if self.progress.catch_cap == 100 else f" · Catch & obedience Lv. {self.progress.catch_cap}")
        self.groups = group_markers(visible)
        self.markers = {}
        self.visible_marker_controls = []
        if previous_key is None or previous_key[2] != self.side:
            self.story_hotspots = {m.badge_id: self._story_hotspot(m) for m in self.story_opponents}
        for point, records in self.groups.items():
            by_objective: dict[str, list[ObjectiveMarker]] = {}
            for marker in records:
                by_objective.setdefault(marker.objective_id, []).append(marker)
            if self.zoom_factor >= SPLIT_ZOOM and len(by_objective) > 1:
                # Fan out around the original anchor. This changes only the
                # visual positions, never the objective's reference coordinates.
                n = len(by_objective)
                cols = math.ceil(math.sqrt(n))
                rows = math.ceil(n / cols)
                spacing = SPLIT_MARKER_SIZE + 5
                half_w = (cols-1)*spacing/2 + SPLIT_MARKER_SIZE/2
                half_h = (rows-1)*spacing/2 + SPLIT_MARKER_SIZE/2
                anchor_x, anchor_y = point.as_pixels(self.side, self.side)
                center_x = min(max(anchor_x, half_w), self.side-half_w) if self.side >= 2*half_w else anchor_x
                center_y = min(max(anchor_y, half_h), self.side-half_h) if self.side >= 2*half_h else anchor_y
                if any(m.kind in {"item", "material"} for m in records):
                    center_x += self._item_story_offset(center_x, center_y, half_w, half_h)
                # Small central dot indicates the shared geographic point.
                dot = ft.Container(left=anchor_x-2, top=anchor_y-2, width=4, height=4,
                                   bgcolor="#FFE66D", border_radius=2,
                                   ignore_interactions=True, visible=self.side > 0)
                self.visible_marker_controls.append(dot)
                for i, (objective_id, entries) in enumerate(by_objective.items()):
                    row, col = divmod(i, cols)
                    width = min(cols, n-row*cols)
                    dx = center_x-anchor_x + (col-(width-1)/2)*spacing
                    dy = center_y-anchor_y + (row-(rows-1)/2)*spacing
                    factory = partial(marker_layer, point, tuple(entries), False,
                                      self._marker_click_handler(point, objective_id), self.side,
                                      size=SPLIT_MARKER_SIZE, offset=(dx,dy), split=True, progress=self.progress)
                    control = factory(pulse_scale=self._scale_for({objective_id}))
                    self._register_marker_style(control, frozenset({objective_id}), factory)
                    self.markers.setdefault(point, control)
                    self.visible_marker_controls.append(control)
            else:
                if len(by_objective) == 1 and point in previous_markers:
                    control = previous_markers[point]
                    normal_border, factory = previous_styles[id(control)]
                    self._marker_styles.append((control, frozenset(by_objective), normal_border, factory))
                    self.markers[point] = control
                    self.visible_marker_controls.append(control)
                    continue
                offset_x = 0.0
                if any(m.kind in {"item", "material"} for m in records):
                    x, y = point.as_pixels(self.side, self.side)
                    offset_x = self._item_story_offset(x, y, MARKER_SIZE / 2, MARKER_SIZE / 2)
                factory = partial(marker_layer, point, records, False,
                                  self._marker_click_handler(point), self.side,
                                  offset=(offset_x, 0), progress=self.progress)
                control = factory(pulse_scale=self._scale_for(set(by_objective)))
                self._register_marker_style(control, frozenset(by_objective), factory)
                self.markers[point] = control
                self.visible_marker_controls.append(control)
        # Preserve the native viewer instance and transform when filters change.
        self.scene.controls = [self.image, *self.visible_marker_controls, *self.story_hotspots.values()]
        self.missing = [o for o in visible if o.missing]
        number = sum(len({m.objective_id for m in records}) if self.zoom_factor >= SPLIT_ZOOM else 1
                     for records in self.groups.values())
        self.status.value = (f"{number} marker{'s' if number != 1 else ''} shown"
                             if number else "No mapped objectives")
        if self.previews:
            self.status.value += f" · {len(self.previews)} preview{'s' if len(self.previews) != 1 else ''}"
        self.unmapped_button.visible = bool(self.missing)
        self.unmapped_button.content = f"Unmapped ({len(self.missing)})"
        self._layout_key = layout_key
        self._sync_marker_styles()
        return (self.scene, self.status, self.unmapped_button,
                *((self.progress_summary,) if self.progress is not None else ()))

    def _register_marker_style(self, control, objective_ids, factory):
        # The factory is used only if Flet freezes a marker on reconciliation.
        self._marker_styles.append((control, objective_ids, control.border, factory))

    def _sync_marker_styles(self):
        changed = []
        replacements = {}
        for index, (control, ids, normal_border, factory) in enumerate(self._marker_styles):
            border = ft.Border.all(2, "#FFE66D") if ids & self.selected_ids else normal_border
            scale = self._scale_for(ids)
            if control.border != border or control.scale != scale:
                if hasattr(control, "_frozen"):
                    # Never unfreeze framework-owned controls. Remount just
                    # this marker with the desired style and a fresh key.
                    old = control
                    control = factory(pulse_scale=scale)
                    control.border = border
                    replacements[id(old)] = control
                    self._marker_styles[index] = (control, ids, normal_border, factory)
                else:
                    control.border = border
                    control.scale = scale
                    changed.append(control)
        if replacements:
            self.visible_marker_controls = [
                replacements.get(id(control), control) for control in self.visible_marker_controls
            ]
            self.markers = {point: replacements.get(id(control), control)
                            for point, control in self.markers.items()}
            self.scene.controls = [self.image, *self.visible_marker_controls, *self.story_hotspots.values()]
            # A fresh control must be mounted via its parent scene. This also
            # submits any in-place marker changes from the same frame.
            return (self.scene,)
        return tuple(changed)

    def _patch(self, controls):
        if controls:
            self.page.update(*controls)

    def _scale_for(self, objective_ids):
        if self.pulse_objective_id in objective_ids and self.pulse_objective_id in self.selected_ids:
            return self.pulse_scale
        return 1.0

    def has_visible_objective(self, objective_id):
        return any(m.objective_id == objective_id for records in self.groups.values() for m in records)

    def set_marker_pulse(self, objective_id, scale=1.0):
        """Patch only affected marker styles, without rebuilding the scene."""
        self.pulse_objective_id = objective_id
        self.pulse_scale = scale
        self._patch(self._refresh())

    def _item_story_offset(self, x, y, half_w, half_h):
        """Keep item controls beside printed opponents rather than under their hit targets."""
        if self.side <= 0:
            return 0.0
        for spot in self.story_hotspots.values():
            if (x + half_w > spot.left and x - half_w < spot.left + spot.width
                    and y + half_h > spot.top and y - half_h < spot.top + spot.height):
                right = spot.left + spot.width + half_w + 3
                left = spot.left - half_w - 3
                return (right if right + half_w <= self.side else left) - x
        return 0.0

    def _story_hotspot(self, marker: StoryMarker):
        # Transparent map-relative rectangle covering the printed pin. On top
        # of objective controls so the printed opponent remains selectable.
        width = max(1, marker.hitbox[0] / MAP_SIZE * self.side)
        height = max(1, marker.hitbox[1] / MAP_SIZE * self.side)
        x, y = marker.point.as_pixels(self.side, self.side)

        async def click(event):
            async with self.lock:
                ft.context.disable_auto_update()
                await self._story_details(marker)

        return ft.Container(
            left=x - width / 2, top=y - height / 2, width=width, height=height,
            visible=self.side > 0, bgcolor="#00000000", on_click=click,
            tooltip=f"{marker.title} · {', '.join(marker.names)}",
        )

    def _story_art(self, marker: StoryMarker, name: str, *, width=124, height=142):
        root = ASSETS_DIR / "raw/pokesprite/pokemon-gen9"
        if marker.category == "titan":
            path = resolve_artwork(name, gen9_root=root, gen8_root=SPRITE_DIR, exists=asset_exists)
        else:
            path = next((directory / filename
                         for filename in trainer_art_candidates(name, self.story_game)
                         for directory in (root, root / "regular")
                         if asset_exists(directory / filename)), None)
        icon = ft.Icons.CATCHING_POKEMON if marker.category == "titan" else ft.Icons.PERSON
        fallback = ft.Icon(icon, size=54, color=TEXT_SECONDARY)
        return (ft.Image(src=path.relative_to(ASSETS_DIR).as_posix(), width=width, height=height,
                         fit=ft.BoxFit.CONTAIN, error_content=fallback, semantics_label=name)
                if path is not None else ft.Container(content=fallback, width=width, height=height,
                                                     alignment=ft.Alignment.CENTER))

    async def _save_dialog_camera(self):
        """Capture the native transform, including panning, before UI patches."""
        # These paths explicitly patch their controls. An automatic full-page
        # patch after restoring the matrix could undo the restoration.
        ft.context.disable_auto_update()
        self._camera_epoch += 1
        epoch = self._camera_epoch
        try:
            await self.viewer._invoke_method("save_state", timeout=0.75)
        except (RuntimeError, TimeoutError):
            # If the viewer was removed or is not mounted, opening details
            # should remain possible. No guessed pan/zoom fallback.
            _LOG.debug("Paldea camera snapshot unavailable", exc_info=True)
            return None
        return epoch

    async def _restore_dialog_camera(self, snapshot):
        if snapshot is None or snapshot != self._camera_epoch:
            return
        try:
            await self.viewer._invoke_method("restore_state", timeout=0.75)
        except (RuntimeError, TimeoutError):
            _LOG.debug("Paldea camera restore unavailable", exc_info=True)

    async def _present_details(self, dialog, snapshot, *, on_dismiss=None):
        # The native viewer holds its own transformation matrix. Save prior
        # to any selection/list/dialog updates, and restore after the dialog
        # patch and again when Flutter completes dismissal.
        token = (object(), snapshot)
        self._active_dialog = token
        async def dismissed(event):
            ft.context.disable_auto_update()
            async with self.lock:
                if on_dismiss:
                    on_dismiss(event)
                if self._active_dialog is token:
                    await self._restore_dialog_camera(snapshot)
                    self._active_dialog = None
        dialog.on_dismiss = dismissed
        try:
            self.page.show_dialog(dialog)
        except Exception:
            self._active_dialog = None
            raise
        await self._restore_dialog_camera(snapshot)

    def _open_map_details(self, title, rows, *, width=460, spacing=12, height=None):
        """Show a local modal layer without opening a Flutter Navigator route.

        The centered card and scrim are children of a dedicated Stack which
        is already a sibling of InteractiveViewer. Patching that Stack cannot
        replace the viewer's server control or invoke a camera command.
        """
        # A single scrollable Column avoids nested unbounded scroll regions;
        # the centered Stack constrains the card on smaller screens.
        body = ft.Column(rows, tight=True, spacing=spacing)
        card = ft.Container(
            width=width, height=height, padding=20, border_radius=20, bgcolor=SURFACE_RAISED,
            border=ft.Border.all(1, BORDER_DEFAULT),
            content=ft.Column([
                ft.Text(title, size=23, color=TEXT_PRIMARY),
                body,
                ft.Row([ft.TextButton(content="Close", on_click=self._close_map_details)],
                       alignment=ft.MainAxisAlignment.END),
            ], tight=True, spacing=14, scroll=ft.ScrollMode.AUTO),
        )
        # Centering and padding constrain the card to the viewport on mobile;
        # the scrim beneath it intercepts input and dismisses on outside tap.
        self.detail_layer.controls = [
            ft.Container(key=ft.ValueKey(f"paldea-detail-scrim:{next(_VIEWER_INSTANCE_IDS)}"),
                         left=0, top=0, right=0, bottom=0, bgcolor="#99000000",
                         on_click=self._close_map_details),
            ft.Container(key=ft.ValueKey(f"paldea-detail-card:{next(_VIEWER_INSTANCE_IDS)}"),
                         content=card, alignment=ft.Alignment.CENTER, padding=12),
        ]
        self._patch((self.detail_layer,))

    def _dismiss_map_details(self):
        if self.detail_layer.controls:
            self.detail_layer.controls = []
            self._patch((self.detail_layer,))

    async def _close_map_details(self, event):
        ft.context.disable_auto_update()
        async with self.lock:
            self._dismiss_map_details()

    async def _story_details(self, marker: StoryMarker):
        if marker.category == "league":
            rows = [
                ft.Row([
                    self._story_art(marker, member.name, width=68, height=78),
                    ft.Column([
                        ft.Text(member.name, color=TEXT_PRIMARY, weight=ft.FontWeight.BOLD),
                        ft.Text(member.role, color=TEXT_SECONDARY, size=12),
                        ft.Text(f"Specialization: {member.specialization}", color=TEXT_PRIMARY, size=13),
                        ft.Text(f"Ace Level: {member.ace_level}", color=TEXT_PRIMARY, size=13),
                    ], spacing=2, expand=True),
                ], spacing=10)
                for member in marker.league_members
            ]
            rows.append(ft.Text("League completion is not tracked by the Badge Tracker.",
                                color=TEXT_SECONDARY, size=12))
            self._open_map_details(marker.title, rows, width=390, spacing=6, height=510)
            return
        role = {"gym": "Leader", "star": "Boss", "titan": "Titan"}[marker.category]
        status = marker.badge_status(self.progress.badges if self.progress is not None else None)
        rows = [
            ft.Row([self._story_art(marker, name) for name in marker.names],
                   alignment=ft.MainAxisAlignment.CENTER, spacing=8),
            ft.Text(f"{role}: {' & '.join(marker.names)}", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            ft.Text(f"Specialization: {marker.specialization}", color=TEXT_PRIMARY),
            ft.Text(f"{marker.level_label}: {marker.level_value}", color=TEXT_PRIMARY),
        ]
        if marker.category in ("gym", "star"):
            rows.append(ft.Text("Initial challenge / post-game " +
                                ("inspection" if marker.category == "gym" else "rematch"),
                                color=TEXT_SECONDARY, size=12))
        if marker.starmobile_level is not None:
            rows.append(ft.Text(f"Starmobile Level: {marker.starmobile_level}", color=TEXT_PRIMARY))
        rows.append(ft.Text(f"Badge: {status}", weight=ft.FontWeight.BOLD,
                            color=SUCCESS if status == "Earned" else TEXT_SECONDARY))
        self._open_map_details(marker.title, rows, width=360, spacing=6)

    def _marker_click_handler(self, point, objective_id=None):
        async def handle(event):
            records = self.groups.get(point)
            if objective_id is not None and records:
                records = tuple(m for m in records if m.objective_id == objective_id)
            if not records:
                return
            async with self.lock:
                ft.context.disable_auto_update()
                self.selected_point = point
                self.selected_ids = frozenset(m.objective_id for m in records)
                self._patch(self._refresh())
                if self.on_objective_selected and len(self.selected_ids) == 1 and not records[0].preview:
                    self.on_objective_selected(records[0].objective_id)
                await self._details(records)
        return handle

    async def _details(self, records):
        rows = []
        for marker in records:
            title = marker.title if marker.target == marker.title else f"{marker.title} · Find {marker.target}"
            if marker.preview and marker.kind != "material":
                title += " (preview)"
            precision = {"region": "Area reference", "landmark": "Location reference", "exact": "Specific map point"}[marker.precision]
            location = _REGISTRY.resolve(marker.location_id)
            if location and location.kind == "group" and marker.precision == "region":
                precision = "Approximate province reference"
            text = f"{marker.location_name} · {precision}"
            milestone = marker.method == "badge_milestone_reward"
            if milestone:
                text = "Badge milestone · Cabo Poco map reference only (not a pickup location)"
            elif marker.method:
                text += f" · {marker.method.replace('_', ' ').title()}"
            if marker.kind == "material":
                text += " · Material habitat"
            guidance = []
            if self.progress is not None:
                rating = assess(marker, self.progress)
                guidance = [
                    ft.Text(ACCESS_LABELS[rating.access], color={"available":SUCCESS,"unverified":WARNING,"unavailable":DANGER}[rating.access], size=13, weight=ft.FontWeight.BOLD),
                    *([ft.Text(f"{marker.requirements.gym_badges} Gym badges required · Current Badges: {self.progress.gym_badges}",
                               size=13, color=TEXT_PRIMARY, weight=ft.FontWeight.BOLD)]
                      if marker.kind == "item" and marker.requirements.gym_badges else []),
                    *[ft.Text(note, size=12, color=TEXT_SECONDARY) for note in rating.access_notes],
                    *([] if milestone else [ft.Text(rating.risk_note, size=12, color=RISK_COLORS[rating.risk])]),
                    *([ft.Text(rating.catch_note, size=12, color=WARNING)] if rating.catch_note else []),
                ]
            rows.append(ft.Column([
                ft.Text(title, color=TEXT_PRIMARY, weight=ft.FontWeight.BOLD),
                ft.Text(text, color=TEXT_SECONDARY, size=13),
                *([ft.Text(marker.detail, color=TEXT_SECONDARY, size=12)] if marker.detail else []),
                *guidance,
                *([ft.TextButton(content="Serebii locations" if marker.kind in {"pokemon", "material"} else "Location reference", url=marker.locations_url)] if marker.locations_url else []),
            ], spacing=3))
        self._open_map_details("Map objectives", rows)

    async def _show_unmapped(self, event):
        ft.context.disable_auto_update()
        async with self.lock:
            self._open_map_details("Locations needing detail", [
                ft.Column([ft.Text(o.title + (" (preview)" if o.preview and o.kind != "material" else ""), weight=ft.FontWeight.BOLD),
                           ft.Text("; ".join(o.missing), color=TEXT_SECONDARY, size=13),
                           *([ft.TextButton(content="Serebii locations" if o.kind in {"pokemon", "material"} else "Location reference", url=o.locations_url)] if o.locations_url else [])], spacing=2)
                for o in self.missing
            ])

    async def _filter(self, event):
        if event.control.value in FILTERS or (self.progress is not None and event.control.value in ACCESS_FILTERS):
            async with self.lock:
                self._dismiss_map_details()
                snapshot = await self._save_dialog_camera()
                self.filter_id = event.control.value
                self._patch(self._refresh())
                await self._restore_dialog_camera(snapshot)

    def _update_material_status(self):
        if self.material_status is None or self.material_clear is None:
            return
        obj = self.material_objective
        self.material_clear.disabled = obj is None
        self.material_status.visible = obj is not None
        if obj is None:
            self.material_status.value = ""
        elif not obj.markers:
            self.material_status.value = f"{obj.title}: no mapped habitat in this game."
        else:
            species = ", ".join(dict.fromkeys(m.target for m in obj.markers))
            self.material_status.value = (f"{obj.title} · Find {species}. "
                                          "Known habitats; relative spawn frequency unverified.")

    async def _select_material(self, event):
        ft.context.disable_auto_update()
        query = event.control.value
        if (self.material_locator is None or self.material_clear is None or self.material_status is None
                or not isinstance(query, str)):
            return
        async with self.lock:
            objective = self.material_locator.locate(query, self.progress)
            if objective is None:
                return
            self._dismiss_map_details()
            if self.material_objective is None:
                self._material_previous_filter = self.filter_id if self.filter_id != "materials" else "all"
                self._material_previous_selection = (self.selected_ids, self.selected_point)
            elif self.material_objective.id in self.selected_ids:
                self.selected_ids, self.selected_point = self._material_previous_selection
            self.material_query, self.material_objective = query, objective
            self.filter_id = self.marker_filter.value = "materials"
            self._update_material_status()
            self._patch((*self._refresh(), self.marker_filter, self.material_clear, self.material_status))

    async def _clear_material(self, event):
        ft.context.disable_auto_update()
        async with self.lock:
            if (self.material_objective is None or self.material_dropdown is None
                    or self.material_clear is None or self.material_status is None):
                return
            self._dismiss_map_details()
            if self.material_objective.id in self.selected_ids:
                self.selected_ids, self.selected_point = self._material_previous_selection
                if self.material_objective.id in self.selected_ids:
                    self.selected_ids, self.selected_point = frozenset(), None
            self.material_objective = self.material_query = None
            self.material_dropdown.value = None
            if self.filter_id == "materials":
                self.filter_id = self.marker_filter.value = self._material_previous_filter
            self._update_material_status()
            self._patch((*self._refresh(), self.marker_filter, self.material_dropdown,
                         self.material_clear, self.material_status))

    def _set_zoom_factor(self, scale):
        scale = min(MAX_ZOOM, max(1.0, float(scale)))
        crossing = (self.zoom_factor >= SPLIT_ZOOM) != (scale >= SPLIT_ZOOM)
        self.zoom_factor = scale
        changed = []
        if crossing and any(len({m.objective_id for m in records}) > 1 for records in self.groups.values()):
            changed.extend(self._refresh())
        if self.zoom_slider is not None and self.zoom_label is not None:
            self.zoom_slider.value = scale
            self.zoom_label.value = f"{scale:g}×"
            changed.extend((self.zoom_slider, self.zoom_label))
        self._patch(changed)

    async def _interaction_start(self, event):
        # Do not let Flet implicitly patch the page on native-only gestures.
        ft.context.disable_auto_update()
        async with self.lock:
            self._camera_epoch += 1
            self._gesture_start_zoom = self.zoom_factor

    async def _interaction_update(self, event):
        ft.context.disable_auto_update()
        async with self.lock:
            self._set_zoom_factor(self._gesture_start_zoom * event.scale)

    async def _focus(self, scale=FOCUS_ZOOM):
        self._camera_epoch += 1
        await self.viewer.reset()
        if self.side and scale != 1:
            x, y = (self.selected_point.x, self.selected_point.y) if self.selected_point else (0.5, 0.5)
            await self.viewer.zoom(scale)
            # The viewer applies translation in unscaled scene units.
            await self.viewer.pan(self.side * (0.5 / scale - x),
                                  self.side * (0.5 / scale - y))
        self._set_zoom_factor(scale if self.side else 1)

    async def _size_changed(self, event):
        ft.context.disable_auto_update()
        async with self.lock:
            side = min(event.width, event.height)
            if side > 0 and abs(self.side - side) > 0.5:
                previous = self.side
                self.side = side
                self._patch(self._refresh())
                if self.detail_layer.controls:
                    # Do not issue camera commands during a detail overlay.
                    # Geometry responds to a real viewport resize normally.
                    return
                if self._active_dialog is not None:
                    await self._restore_dialog_camera(self._active_dialog[1])
                elif self.expanded and (previous or self.selected_point):
                    await self._focus(FOCUS_ZOOM if self.selected_point else 1)
                elif previous and not self.expanded:
                    await self._focus(self.zoom_factor)

    async def _reset(self, event):
        ft.context.disable_auto_update()
        self._dismiss_map_details()
        self.selected_point = None
        self.selected_ids = frozenset()
        if self.filter_id == "highlighted":
            self.filter_id = self.marker_filter.value = "all"
        self._patch((*self._refresh(), self.marker_filter))
        await self._request_zoom(1)

    async def _request_zoom(self, scale):
        # A rapid series of slider/button commits should not queue a full
        # reset/zoom/pan round-trip per intermediate value. Keep only the
        # latest pending request while the current one completes.
        self._pending_zoom = scale
        if self._zoom_running:
            return
        self._zoom_running = True
        try:
            while self._pending_zoom is not None:
                async with self.lock:
                    requested = self._pending_zoom
                    self._pending_zoom = None
                    await self._focus(requested)
        finally:
            self._zoom_running = False

    async def _slider_zoom(self, event):
        # Commit once at the end of a slider gesture. Native zoom uses the
        # top-left scene origin, so use the same focus behavior as the buttons.
        ft.context.disable_auto_update()
        scale = min(MAX_ZOOM, max(1.0, float(event.control.value or 1)))
        if scale != self.zoom_factor or self._zoom_running:
            await self._request_zoom(scale)

    async def _zoom(self, event):
        ft.context.disable_auto_update()
        await self._request_zoom(event.control.data)

    async def _expand(self, event):
        async with self.lock:
            self._dismiss_map_details()
            snapshot = await self._save_dialog_camera()
            large = PaldeaMap(self.page, objectives=self.objectives, previews=tuple(self.previews.values()),
                              expanded=True, selected_point=self.selected_point, selected_ids=self.selected_ids,
                              filter_id=self.filter_id, progress=self.progress, story_game=self.story_game,
                              current_objective_ids=self.current_objective_ids,
                              material_locator=self.material_locator, material_query=self.material_query,
                              material_previous_filter=self._material_previous_filter)
            # The expanded locator needs room for its field and two-line
            # result summary; preserve the existing camera controls.
            reserved = 285 if self.material_locator is not None else 205
            side = max(240, min((self.page.width or 1100) - 64, (self.page.height or 900) - reserved))
            self._expanded_map = large
            def dismissed(event):
                if self._expanded_map is large:
                    self._expanded_map = None
            dialog = ft.AlertDialog(content=large.panel(side), modal=False, bgcolor=SURFACE_RAISED,
                                    inset_padding=12, content_padding=10)
            await self._present_details(dialog, snapshot, on_dismiss=dismissed)

    async def _close(self, event):
        ft.context.disable_auto_update()
        self.page.pop_dialog()

    def panel(self, side=EMBEDDED_SIZE):
        toolbar = ft.Row([
            ft.Text("Paldea", size=20, color=TEXT_PRIMARY, font_family=FONT_FAMILY_HEADER, expand=True),
            *[ft.TextButton(content=f"{scale}×", data=scale, on_click=self._zoom,
                            tooltip="Zoom to the selected location or map center",
                            width=36, style=ft.ButtonStyle(padding=4))
              for scale in (2, 4, MAX_ZOOM) if self.expanded],
            ft.TextButton(content="Reset", on_click=self._reset),
            ft.IconButton(icon=ft.Icons.CLOSE_ROUNDED if self.expanded else ft.Icons.OPEN_IN_FULL_ROUNDED,
                          tooltip="Close map" if self.expanded else "Expand map",
                          on_click=self._close if self.expanded else self._expand),
        ], spacing=2)
        filter_row = ft.Row([self.marker_filter, self.status, self.unmapped_button], spacing=6)
        map_container = ft.Container(content=self.viewport, aspect_ratio=1, bgcolor="#0B1019",
                                     border_radius=8, clip_behavior=ft.ClipBehavior.HARD_EDGE)
        rows = [toolbar, map_container, filter_row] if self.expanded else [toolbar, filter_row, map_container]
        if self.progress is not None:
            rows.extend([self.progress_summary, ft.Row([
                ft.Text("Level risk:", size=11, color=TEXT_SECONDARY),
                *[ft.Row([ft.Container(width=8, height=8, border_radius=4, bgcolor=RISK_COLORS[key]),
                          ft.Text(label, size=11, color=TEXT_SECONDARY)], spacing=3, tight=True)
                  for key, label in (("low", "Low"), ("caution", "Caution"), ("high", "High"), ("unknown", "Unknown"))],
                ft.Text("? Unverified · × Not yet accessible", size=11, color=TEXT_SECONDARY),
            ], wrap=True, spacing=9)])
        if self.material_dropdown is not None:
            rows.extend([ft.Row([self.material_dropdown, self.material_clear], spacing=6),
                         self.material_status])
        rows.append(ft.Text(("Scroll to zoom" if self.expanded else "Use slider to zoom") +
                            " · Drag to pan · Select an opponent or objective marker for details",
                            color=TEXT_SECONDARY, size=12, text_align=ft.TextAlign.CENTER))
        return ft.Container(width=side, content=ft.Column(
            rows, spacing=6, tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER))


    def update_progress(self, progress: Progress, *, current_objective_ids=None):
        """Refresh saved objectives on both map surfaces, preserving both cameras."""
        changed_progress = progress != self.progress
        self.progress = progress
        if changed_progress and self.material_query and self.material_locator is not None:
            self.material_objective = self.material_locator.locate(self.material_query, progress)
            self._update_material_status()
        if current_objective_ids is not None:
            self.current_objective_ids = frozenset(current_objective_ids)
        self._refresh()
        if self._expanded_map is not None:
            self._expanded_map.objectives = self.objectives
            self._expanded_map.update_progress(progress, current_objective_ids=self.current_objective_ids)

    def card(self):
        return ft.Container(content=self.panel(), padding=10, bgcolor=SURFACE_RAISED,
                            border_radius=CARD_RADIUS, border=ft.Border.all(1, BORDER_DEFAULT))


def paldea_map_view(page, *, app_state=None):
    catalog = ObjectiveCatalog(app_state.game) if app_state is not None else None
    objectives = catalog.pending(app_state.my_journey_data, starter=app_state.starter) if catalog else ()
    return PaldeaMap(page, catalog=catalog, objectives=objectives,
                     progress=Progress.from_state(app_state) if app_state is not None else None)


def build_paldea_map(page, *, app_state=None):
    return paldea_map_view(page, app_state=app_state).card()
