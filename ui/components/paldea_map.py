"""Interactive Paldea map. Objective and preview selection are presentation-only."""
from __future__ import annotations

import asyncio
import math
from collections import Counter

import flet as ft

from engine.paldea_locations import MapPoint, paldea_locations
from engine.paldea_objectives import (
    FILTERS, MapObjective, ObjectiveCatalog, ObjectiveMarker, filter_objectives, group_markers,
)
from engine.paldea_readiness import Progress, assess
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
    if marker.kind == "pokemon":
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
    if first.kind == "pokemon":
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
    # A stable key survives marker-layer rebuilds during the pulse. The same
    # implicit scale animation as Galar interpolates the bounce frames.
    marker_key = f"paldea-marker:{point.x}:{point.y}:{first.objective_id if split else 'group'}"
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
                 story_game: str | None = None, on_objective_selected=None):
        self.page = page
        self.on_objective_selected = on_objective_selected
        self.progress = progress
        self.catalog = catalog
        self.story_game = story_game or (catalog.game if catalog is not None else None)
        self.story_opponents = story_markers(self.story_game) if self.story_game else ()
        self.story_hotspots: dict[str, ft.Container] = {}
        self.objectives = objectives
        self.previews = {p.id: p for p in previews}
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
        self.image = ft.Image(src=MAP_ASSET, fit=ft.BoxFit.CONTAIN,
                              semantics_label="Map of Paldea",
                              error_content=ft.Text("Map unavailable. Check assets/paldea_map_base.png.",
                                                    color=TEXT_PRIMARY))
        self.scene = ft.Stack([self.image], fit=ft.StackFit.EXPAND)
        self.viewer = ft.InteractiveViewer(
            content=self.scene, min_scale=1, max_scale=MAX_ZOOM,
            constrained=True, pan_enabled=True, scale_enabled=expanded,
            scale_factor=320, clip_behavior=ft.ClipBehavior.HARD_EDGE,
            on_size_change=self._size_changed, size_change_interval=100,
            interaction_update_interval=0,
            on_interaction_start=self._interaction_start if expanded else None,
            on_interaction_update=self._interaction_update if expanded else None,
        )
        self.zoom_slider = None
        self.zoom_label = None
        self.viewport: ft.Control = self.viewer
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
            self.viewport = ft.Stack([self.viewer, zoom_overlay], fit=ft.StackFit.EXPAND)
        self.marker_filter = ft.Dropdown(
            label="Show markers", value=filter_id, width=230,
            options=[ft.DropdownOption(key=k, text=v) for k,v in {**FILTERS, **(ACCESS_FILTERS if progress is not None else {})}.items()],
            on_select=self._filter,
        )
        self.status = ft.Text(size=12, color=TEXT_SECONDARY, expand=True)
        self.unmapped_button = ft.TextButton(content="Unmapped", on_click=self._show_unmapped, visible=False)
        self.progress_summary = ft.Text(size=12, color=TEXT_SECONDARY)
        self.clear_button = ft.TextButton(content="Clear previews", on_click=self._clear_previews, disabled=True)
        self.preview_dropdown = None
        if catalog is not None and not expanded:
            counts = Counter(row["pokemon"] for row in catalog.pokemon.values())
            def option_label(id_, row):
                name = row["pokemon"]
                if counts[name] == 1:
                    return name
                if id_.startswith("squawkabilly-"):
                    return f"{name} ({id_.split('-', 1)[1].title()})"
                return f"{name} — {row.get('primary_acquisition', {}).get('location', id_)}"
            self.preview_dropdown = ft.Dropdown(
                label="Preview Pokémon or item (temporary)", expand=True, editable=True, enable_filter=True, menu_height=280,
                options=[ft.DropdownOption(key=id_, text=option_label(id_, row)) for id_, row in
                         sorted(catalog.pokemon.items(), key=lambda pair: pair[1]["pokemon"].casefold())] +
                        [ft.DropdownOption(key=f"item:{id_}", text=f"Item · {row['name']}") for id_, row in
                         sorted(catalog.items.items(), key=lambda pair: pair[1]["name"].casefold())],
                on_select=self._preview,
            )
        self.markers: dict[MapPoint, ft.Container] = {}
        self.groups: dict[MapPoint, tuple[ObjectiveMarker, ...]] = {}
        self.missing: list[MapObjective] = []
        self._refresh()

    def _refresh(self):
        all_objectives = (*self.objectives, *self.previews.values())
        if self.filter_id in ACCESS_FILTERS and self.progress is not None:
            # Filter individual sources, not an entire Pokémon with mixed availability.
            from dataclasses import replace
            visible = tuple(replace(o, markers=tuple(m for m in o.markers
                                if assess(m, self.progress).access == self.filter_id),
                                    missing=o.missing if self.filter_id == "unverified" else ())
                            for o in all_objectives)
            visible = tuple(o for o in visible if o.markers or o.missing)
        else:
            visible = filter_objectives(all_objectives, self.filter_id, self.selected_ids)
        if self.progress is not None:
            avg = self.progress.average_level
            self.progress_summary.value = (f"Party average Lv. {avg:.1f}" if avg is not None else "Party level unknown") + (
                " · All levels obey" if self.progress.catch_cap == 100 else f" · Catch & obedience Lv. {self.progress.catch_cap}")
        self.groups = group_markers(visible)
        self.markers = {}
        self.visible_marker_controls = []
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
                if any(m.kind == "item" for m in records):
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
                    control = marker_layer(point, tuple(entries), objective_id in self.selected_ids,
                                           self._marker_click_handler(point, objective_id), self.side,
                                           size=SPLIT_MARKER_SIZE, offset=(dx,dy), split=True, progress=self.progress,
                                           pulse_scale=self._scale_for({objective_id}))
                    self.markers.setdefault(point, control)
                    self.visible_marker_controls.append(control)
            else:
                offset_x = 0.0
                if any(m.kind == "item" for m in records):
                    x, y = point.as_pixels(self.side, self.side)
                    offset_x = self._item_story_offset(x, y, MARKER_SIZE / 2, MARKER_SIZE / 2)
                control = marker_layer(point, records,
                                       bool(self.selected_ids & set(by_objective)),
                                       self._marker_click_handler(point), self.side, offset=(offset_x, 0), progress=self.progress,
                                       pulse_scale=self._scale_for(set(by_objective)))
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
        self.clear_button.disabled = not self.previews

    def _scale_for(self, objective_ids):
        if self.pulse_objective_id in objective_ids and self.pulse_objective_id in self.selected_ids:
            return self.pulse_scale
        return 1.0

    def has_visible_objective(self, objective_id):
        return any(m.objective_id == objective_id for records in self.groups.values() for m in records)

    def set_marker_pulse(self, objective_id, scale=1.0):
        """Rebuild only presentation state; never manipulate the map camera or filter."""
        self.pulse_objective_id = objective_id
        self.pulse_scale = scale
        self._refresh()
        self.page.update()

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
            self._story_details(marker)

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

    def _story_details(self, marker: StoryMarker):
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
            self.page.show_dialog(ft.AlertDialog(
                title=ft.Text(marker.title),
                content=ft.Container(width=350, height=420, content=ft.Column(rows, tight=True, spacing=6,
                                                                             scroll=ft.ScrollMode.AUTO)),
                actions=[ft.TextButton(content="Close", on_click=lambda e: self.page.pop_dialog())],
            ))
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
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(marker.title),
            content=ft.Container(width=320, content=ft.Column(rows, tight=True, spacing=6,
                                                                  scroll=ft.ScrollMode.AUTO)),
            actions=[ft.TextButton(content="Close", on_click=lambda e: self.page.pop_dialog())],
        ))

    def _marker_click_handler(self, point, objective_id=None):
        async def handle(event):
            records = self.groups.get(point)
            if objective_id is not None and records:
                records = tuple(m for m in records if m.objective_id == objective_id)
            if not records:
                return
            async with self.lock:
                self.selected_point = point
                self.selected_ids = frozenset(m.objective_id for m in records)
                self._refresh()
                self.page.update()
            if self.on_objective_selected and len(self.selected_ids) == 1 and not records[0].preview:
                self.on_objective_selected(records[0].objective_id)
            self._details(records)
        return handle

    def _details(self, records):
        rows = []
        for marker in records:
            title = marker.title if marker.target == marker.title else f"{marker.title} · Find {marker.target}"
            if marker.preview:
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
                *([ft.TextButton(content="Serebii locations" if marker.kind == "pokemon" else "Location reference", url=marker.locations_url)] if marker.locations_url else []),
            ], spacing=3))
        self._show_dialog("Map objectives", rows)

    def _show_dialog(self, title, rows):
        height = min(440, max(240, 215 * len(rows))) if self.progress is not None else min(370, max(120, 90 * len(rows)))
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(title),
            content=ft.Container(width=460, height=height,
                                 content=ft.Column(rows, spacing=12, scroll=ft.ScrollMode.AUTO)),
            actions=[ft.TextButton(content="Close", on_click=lambda e: self.page.pop_dialog())],
        ))

    def _show_unmapped(self, event):
        self._show_dialog("Locations needing detail", [
            ft.Column([ft.Text(o.title + (" (preview)" if o.preview else ""), weight=ft.FontWeight.BOLD),
                       ft.Text("; ".join(o.missing), color=TEXT_SECONDARY, size=13),
                       *([ft.TextButton(content="Serebii locations" if o.kind == "pokemon" else "Location reference", url=o.locations_url)] if o.locations_url else [])], spacing=2)
            for o in self.missing
        ])

    async def _filter(self, event):
        if event.control.value in FILTERS or (self.progress is not None and event.control.value in ACCESS_FILTERS):
            async with self.lock:
                self.filter_id = event.control.value
                self._refresh()
                self.page.update()

    async def _preview(self, event):
        if self.catalog is None:
            return
        value = event.control.value
        if not isinstance(value, str):
            return
        objective = self.catalog.preview_item(value[5:]) if value.startswith("item:") else self.catalog.preview(value)
        if objective is None:
            return
        async with self.lock:
            self.previews[objective.id] = objective
            self.filter_id = "all"
            self.marker_filter.value = "all"
            event.control.value = None
            self.selected_ids = frozenset({objective.id})
            self.selected_point = objective.markers[0].point if objective.markers else None
            self._refresh()
            self.page.update()
            if self.selected_point:
                await self._focus()
            else:
                await self._focus(1)

    async def _clear_previews(self, event):
        async with self.lock:
            self.previews.clear()
            self.selected_ids = frozenset()
            self.selected_point = None
            if self.filter_id == "highlighted":
                self.filter_id = self.marker_filter.value = "all"
            self._refresh()
            self.page.update()
            await self._focus(1)

    def _set_zoom_factor(self, scale):
        scale = min(MAX_ZOOM, max(1.0, float(scale)))
        crossing = (self.zoom_factor >= SPLIT_ZOOM) != (scale >= SPLIT_ZOOM)
        self.zoom_factor = scale
        refresh = crossing and any(len({m.objective_id for m in records}) > 1 for records in self.groups.values())
        if refresh:
            self._refresh()
        if self.zoom_slider is not None and self.zoom_label is not None:
            self.zoom_slider.value = scale
            self.zoom_label.value = f"{scale:g}×"
            refresh = True
        if refresh:
            self.page.update()

    async def _interaction_start(self, event):
        async with self.lock:
            self._gesture_start_zoom = self.zoom_factor

    async def _interaction_update(self, event):
        async with self.lock:
            self._set_zoom_factor(self._gesture_start_zoom * event.scale)

    async def _focus(self, scale=FOCUS_ZOOM):
        await self.viewer.reset()
        if self.side and scale != 1:
            x, y = (self.selected_point.x, self.selected_point.y) if self.selected_point else (0.5, 0.5)
            await self.viewer.zoom(scale)
            # The viewer applies translation in unscaled scene units.
            await self.viewer.pan(self.side * (0.5 / scale - x),
                                  self.side * (0.5 / scale - y))
        self._set_zoom_factor(scale if self.side else 1)

    async def _size_changed(self, event):
        async with self.lock:
            side = min(event.width, event.height)
            if side > 0 and abs(self.side - side) > 0.5:
                previous = self.side
                self.side = side
                self._refresh()
                self.page.update()
                if self.expanded and (previous or self.selected_point):
                    await self._focus(FOCUS_ZOOM if self.selected_point else 1)
                elif previous and not self.expanded:
                    await self._focus(self.zoom_factor)

    async def _reset(self, event):
        async with self.lock:
            self.selected_point = None
            self.selected_ids = frozenset()
            if self.filter_id == "highlighted":
                self.filter_id = self.marker_filter.value = "all"
            self._refresh()
            self.page.update()
            await self._focus(1)

    async def _slider_zoom(self, event):
        # Commit once at the end of a slider gesture. Native zoom uses the
        # top-left scene origin, so use the same focus behavior as the buttons.
        async with self.lock:
            scale = min(MAX_ZOOM, max(1.0, float(event.control.value or 1)))
            if scale != self.zoom_factor:
                await self._focus(scale)

    async def _zoom(self, event):
        async with self.lock:
            await self._focus(event.control.data)

    async def _expand(self, event):
        large = PaldeaMap(self.page, objectives=self.objectives, previews=tuple(self.previews.values()),
                          expanded=True, selected_point=self.selected_point, selected_ids=self.selected_ids,
                          filter_id=self.filter_id, progress=self.progress, story_game=self.story_game)
        side = max(240, min((self.page.width or 1100) - 64, (self.page.height or 900) - 205))
        dialog = ft.AlertDialog(content=large.panel(side), modal=False, bgcolor=SURFACE_RAISED,
                                inset_padding=12, content_padding=10)
        self.page.show_dialog(dialog)

    async def _close(self, event):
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
        if self.preview_dropdown is not None:
            rows.append(ft.Row([self.preview_dropdown, self.clear_button], spacing=6))
        rows.append(ft.Text(("Scroll to zoom" if self.expanded else "Use slider to zoom") +
                            " · Drag to pan · Select an opponent or objective marker for details",
                            color=TEXT_SECONDARY, size=12, text_align=ft.TextAlign.CENTER))
        return ft.Container(width=side, content=ft.Column(
            rows, spacing=6, tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER))


    def update_progress(self, progress: Progress):
        """Refresh in place after a saved badge change, without clearing the camera or previews."""
        self.progress = progress
        self._refresh()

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
