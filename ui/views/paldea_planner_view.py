"""Shared My Journey planner UI with Paldea-specific acquisition and map behavior."""

import asyncio

import flet as ft

from engine.paldea_objectives import ObjectiveCatalog, _requirements, serebii_locations_url
from engine.paldea_readiness import Progress, access_status
from engine.paldea_planning import (item_requirements, owned_objectives, planned_record, family_path,
                                   TRANSFER_LOCATION, TRANSFER_NOTE)
from engine.pokemon_identity import normalized_display_name
from engine.gen9_identity import resolve_sv_candidates
from ui.components.paldea_map import PaldeaMap
from ui.views.gen9_journey_view import build_paldea_journey
from ui.views.my_journey_view import MyJourneyView
from ui.gen9_battle_art import resolve_artwork
from ui.constants import ASSETS_DIR, SPRITE_DIR
from ui.rendering import asset_exists, get_item_sprite_src
from ui.theme import TEXT_SECONDARY, TEXT_PRIMARY, WARNING, TEXT_MUTED, PRIMARY_BLUE


class PaldeaJourneyView(MyJourneyView):
    def __init__(self, *args, journey_status=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.catalog = ObjectiveCatalog(self.app_state.game,
                                        [r for r in self.pokemon_catalog if not r.get("transfer_only")], self.items)
        self.map_view = None
        self.map_card = None
        self._current_map_ids = frozenset()
        self.journey_status = journey_status
        self._reload_planner_dependencies()

    def _planner_state(self):
        return {"planned_pokemon_ids": self.planned_pokemon_ids,
                "planned_pokemon_forms": self.planned_pokemon_forms,
                "planned_moves": self.planned_moves}

    def _planned_pokemon_records(self):
        by_id = {r["id"]: r for r in self.pokemon_catalog}
        return [planned_record(by_id[self._catalog_id(pid)], pid, self.planned_pokemon_forms.get(pid, {}))
                for pid in self.planned_pokemon_ids if self._catalog_id(pid) in by_id]

    def _build_derived_item_requirements(self):
        return item_requirements(self.pokemon_catalog, self.items, self._planner_state())

    def _reload_planner_dependencies(self):
        super()._reload_planner_dependencies()
        owned = owned_objectives(self.pokemon_catalog, self._planner_state(),
                                 [*self.app_state.team_data, *self.app_state.box_data])
        obtained = {r["id"] for r in owned}
        self.pokemon_obtained = {pid: pid in obtained for pid in self.planned_pokemon_ids}

    def refresh_from_app_state(self):
        self.earned_badges = self.app_state.earned_badges
        self.planned_pokemon_ids = self._load_planned_pokemon_ids()
        self.planned_pokemon_forms = self._load_planned_pokemon_forms()
        self.planned_moves = self._load_planned_moves()
        self._reload_planner_dependencies()
        self._refresh()

    def _pending_objectives(self):
        state = self._planner_state()
        transfer_ids = {r["id"] for r in self.pokemon_catalog if r.get("transfer_only")}
        state["planned_pokemon_ids"] = [pid for pid in state["planned_pokemon_ids"]
                                        if self._catalog_id(pid) not in transfer_ids]
        state["pokemon_objectives"] = [{"id": pid, "obtained": True} for pid, got in self.pokemon_obtained.items() if got]
        state["item_objectives"] = [
            {**r, "quantity_required": self._required_item_quantity(r["id"])}
            for r in self._serialized_item_objectives()
        ]
        return self.catalog.pending(state, starter=self.app_state.starter)

    def _build_page_controls(self):
        self._objective_row_containers = {}
        self._objective_data_rows = {}
        actions = [self._build_journey_actions()]
        if self.journey_status is not None:
            actions.append(self.journey_status)
        badges = build_paldea_journey(self.page, self.app_state, actions,
                                      on_progress_changed=self._badge_changed)
        current = self._build_current_objectives_card()
        self._top_journey_row = ft.ResponsiveRow([current], columns=12)
        return [badges, self._top_journey_row,
                ft.ResponsiveRow([self._build_journey_checklist_card(), self._build_map_card()], columns=12, spacing=20, run_spacing=20),
                ft.ResponsiveRow([self._build_team_planner_card()], columns=12),
                ft.ResponsiveRow([self._build_move_planner_card()], columns=12),
                self._build_team_coverage_card()]

    def _build_map_card(self):
        if self.map_view is None:
            self.map_view = PaldeaMap(self.page, catalog=self.catalog,
                                      objectives=self._pending_objectives(), progress=Progress.from_state(self.app_state),
                                      on_objective_selected=self._map_objective_selected,
                                      current_objective_ids=self._current_map_ids)
        else:
            self._refresh_visible_map_markers()
        if self.map_card is None:
            self.map_card = self.map_view.card()
            self.map_card.col = {"xs": 12, "lg": 6}
            self.map_card.key = ft.ScrollKey("paldea-journey-map")
        return self.map_card

    def _map_objective_selected(self, objective_id):
        if objective_id == self._selected_map_objective_id:
            return
        previous = self._selected_map_objective_id or ""
        self._selected_map_objective_id = objective_id
        changed = []
        for key, selected in ((previous, False), (objective_id, True)):
            for row in self._objective_row_containers.get(key, []):
                row.bgcolor = self._selected_row_color(selected)
                row.border = self._selected_row_border(selected)
                changed.append(row)
            for row in self._objective_data_rows.get(key, []):
                row.color = ft.Colors.with_opacity(0.16, PRIMARY_BLUE) if selected else None
                changed.append(row)
        if changed:
            self.page.update(*changed)

    def _current_objective_ids(self):
        ids = super()._current_objective_ids()
        # This is called when the actual Current Objectives card is built.
        # Reuse the exact six displayed priorities for the map filter.
        self._current_map_ids = frozenset(ids)
        return ids

    def _build_current_objectives_card(self):
        card = super()._build_current_objectives_card()
        card.col = {"xs": 12}
        card.height = None
        card.content.controls[1].value = ("Highest-priority goals with no known access restriction. "
                                          "Unverified routes are flagged. Tap twice to locate a marker.")
        return card

    def _build_item_progress_control(self, item, *, compact=False):
        if item["id"] != "gimmighoul_coin" or self._required_item_quantity(item["id"]) < 50:
            return super()._build_item_progress_control(item, compact=compact)
        required = self._required_item_quantity(item["id"])
        field = ft.TextField(value=str(min(self.item_quantities.get(item["id"], 0), required)),
                             width=72, dense=True, keyboard_type=ft.KeyboardType.NUMBER,
                             disabled=self._item_status(item) == "unavailable", tooltip="Coins obtained")
        def submit(e):
            try:
                quantity = int(field.value or "")
                if not 0 <= quantity <= required:
                    raise ValueError()
            except ValueError:
                self._show_save_error(f"Enter a quantity from 0 to {required}.")
                return
            self._request_item_completion(item, quantity)
        field.on_submit = submit
        return ft.Row([field, ft.Text(f"/ {required}", size=12),
                      ft.IconButton(ft.Icons.CHECK_ROUNDED, tooltip="Set quantity",
                                    disabled=field.disabled, on_click=submit)], spacing=2, tight=True)

    def _badge_changed(self):
        self.earned_badges = self.app_state.earned_badges
        # Update the existing badge tracker and map in place, not the camera.
        self._refresh_after_item_progress_change()
        if self._team_planner_table is not None:
            for key in list(self._objective_data_rows):
                if key.startswith("pokemon:"):
                    self._objective_data_rows.pop(key)
            mounted = self._team_planner_table
            self._build_team_planner_card()
            mounted.rows = self._team_planner_table.rows
            self._team_planner_table = mounted
        self.page.update()

    def _refresh_visible_map_markers(self):
        if self.map_view is None:
            return
        self.map_view.objectives = self._pending_objectives()
        all_ids = {o.id for o in self.map_view.objectives}
        if self._selected_map_objective_id in all_ids:
            self.map_view.selected_ids = frozenset({self._selected_map_objective_id})
            selected = next(o for o in self.map_view.objectives if o.id == self._selected_map_objective_id)
            self.map_view.selected_point = selected.markers[0].point if selected.markers else None
        elif self._selected_map_objective_id:
            self._selected_map_objective_id = None
            self.map_view.selected_ids = frozenset()
            self.map_view.selected_point = None
        self.map_view.update_progress(Progress.from_state(self.app_state),
                                      current_objective_ids=self._current_map_ids)

    async def _pulse_selected_markers(self):
        """Pulse the visible selected objective without touching the camera."""
        map_view = self.map_view
        objective_id = self._selected_map_objective_id
        if map_view is None or not objective_id or not map_view.has_visible_objective(objective_id):
            return
        self._map_marker_pulse_token += 1
        token = self._map_marker_pulse_token
        # Match the duration and bounce of the established Galar animation.
        frames = ((0.76, 0.24), (1.58, 0.52), (0.96, 0.24),
                  (1.42, 0.42), (1.08, 0.22), (1.26, 0.30))
        try:
            for scale, delay in frames:
                if (token != self._map_marker_pulse_token
                        or self._selected_map_objective_id != objective_id
                        or objective_id not in map_view.selected_ids
                        or not map_view.has_visible_objective(objective_id)):
                    return
                map_view.set_marker_pulse(objective_id, scale)
                await asyncio.sleep(delay)
        finally:
            if token == self._map_marker_pulse_token:
                map_view.set_marker_pulse(None)

    async def _focus_selected_map_objective(self):
        """A second tap scrolls to the map; its zoom, pan and filter are user-owned."""
        map_view = self.map_view
        objective_id = self._selected_map_objective_id
        if map_view is None or not objective_id:
            return
        # Cancel the initial click's pulse, then start a fresh one after scrolling.
        self._map_marker_pulse_token += 1
        token = self._map_marker_pulse_token
        map_view.set_marker_pulse(None)
        if self.on_scroll_to is not None:
            await self.on_scroll_to(scroll_key="paldea-journey-map", duration=420,
                                    curve=ft.AnimationCurve.EASE_OUT_CUBIC)
            await asyncio.sleep(0.47)
        if token == self._map_marker_pulse_token and self._selected_map_objective_id == objective_id:
            await self._pulse_selected_markers()

    def _source_state(self, row, source, kind):
        return access_status(_requirements(row, source, kind), Progress.from_state(self.app_state))[0]

    @staticmethod
    def _best_status(statuses):
        return "available" if "available" in statuses else "unverified" if "unverified" in statuses else "unavailable"

    def _item_status(self, item):
        if self.item_quantities.get(item["id"], 0) >= self._required_item_quantity(item["id"]):
            return "obtained"
        return self._best_status([self._source_state(item, s, "item") for s in item.get("sources", [])])

    def _pokemon_status(self, pokemon):
        if self.pokemon_obtained.get(pokemon["id"]):
            return "obtained"
        if pokemon.get("transfer_only"):
            return "transfer"
        sources = self._pokemon_acquisitions(pokemon)
        if sources and sources[0].get("method") == "starter_choice":
            return "available" if str(pokemon["acquire_as"]).casefold() == str(self.app_state.starter).casefold() else "unavailable"
        return self._best_status([self._source_state(pokemon, s, "pokemon") for s in sources])

    @staticmethod
    def _status_icon(status, tooltip=None):
        if status == "transfer":
            return ft.Icon(ft.Icons.SWAP_HORIZ_ROUNDED, color=PRIMARY_BLUE, size=22, tooltip=TRANSFER_LOCATION)
        if status == "unverified":
            return ft.Icon(ft.Icons.HELP_OUTLINE_ROUNDED, color=WARNING, size=22, tooltip=tooltip or "Access unverified")
        return MyJourneyView._status_icon(status, tooltip)

    def _available_sources(self, item):
        return sorted([s for s in item.get("sources", []) if self._source_state(item, s, "item") != "unavailable"],
                      key=lambda s: self._source_state(item, s, "item") != "available")

    def _item_status_tooltip(self, item, status):
        if status == "obtained":
            return super()._item_status_tooltip(item, status)
        sources = item.get("sources", [])
        selected = self._available_sources(item) or sources
        if selected:
            _, notes = access_status(_requirements(item, selected[0], "item"), Progress.from_state(self.app_state))
            return " · ".join(notes)
        return super()._item_status_tooltip(item, status)

    def _marker_asset_for_record(self, record):
        if record.get("category") not in ("tm", "tr") and record.get("item_id"):
            item = self.catalog.items.get(record["item_id"]) if self.catalog else None
            if item:
                sprite = get_item_sprite_src(item["name"])
                if sprite:
                    return sprite
        return super()._marker_asset_for_record(record)

    async def _add_planned_pokemon(self, pokemon_id, selected_form=None, selected_gender=None):
        previous_count = len(self.planned_pokemon_ids)
        await super()._add_planned_pokemon(pokemon_id, selected_form, selected_gender)
        row = next((r for r in self.pokemon_catalog if r["id"] == pokemon_id), None)
        if row and row.get("transfer_only") and len(self.planned_pokemon_ids) > previous_count:
            self.page.show_dialog(ft.AlertDialog(
                title=ft.Text(f"{row['pokemon']} — Trade / HOME"),
                content=ft.Text(f"{row['pokemon']} is not available through a modeled base-game Paldea encounter. "
                                "You can obtain it via trade or Pokémon HOME; DLC encounters are not tracked. "
                                "It has been added to your Team Planner, but will not have a capture marker."),
                actions=[ft.TextButton("Got it", on_click=lambda e: self.page.pop_dialog())],
            ))

    def _build_pokemon_obtained_action(self, pokemon, status):
        control = super()._build_pokemon_obtained_action(pokemon, status)
        if pokemon.get("transfer_only") and isinstance(control, ft.Checkbox):
            control.tooltip = "I've obtained this Pokémon!"
        return control

    def _show_pokemon_acquired_prompt(self, pokemon):
        if not pokemon.get("transfer_only"):
            return super()._show_pokemon_acquired_prompt(pokemon)
        def add(e):
            self.page.pop_dialog()
            if self.on_go_to_my_team:
                self.on_go_to_my_team(self._my_team_pokemon_name(pokemon["pokemon"]))
        actions = [ft.TextButton("Not yet", on_click=lambda e: self.page.pop_dialog())]
        if self.on_go_to_my_team:
            actions.append(ft.Button("Add in My Team", on_click=add))
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(f"Obtained {pokemon['pokemon']}?"),
            content=ft.Text("Saving the Pokémon in your party or My Box will complete this objective."),
            actions=actions))

    def _pokemon_acquisition_text(self, pokemon):
        if pokemon.get("transfer_only"):
            return TRANSFER_LOCATION
        name = self._my_team_pokemon_name(pokemon.get("acquire_as") or pokemon["pokemon"])
        if pokemon.get("primary_acquisition", {}).get("method") == "starter_choice":
            return f"Choose {name} as starter"
        return f"Catch {name}"

    def _pokemon_more_locations_control(self, pokemon):
        if pokemon.get("transfer_only"):
            return ft.Text("No base-game location", size=12, color=TEXT_MUTED)
        return ft.TextButton("View locations", url=serebii_locations_url(pokemon.get("acquire_as") or pokemon["pokemon"]),
                             icon=ft.Icons.OPEN_IN_NEW_ROUNDED)

    def _pokemon_encounter_options_control(self, pokemon):
        if pokemon.get("transfer_only"):
            return ft.Text(TRANSFER_NOTE, size=12, color=TEXT_SECONDARY)
        controls = []
        for source in self._pokemon_acquisitions(pokemon)[:2]:
            desc = source.get("location", "Location unverified")
            method = source.get("method", "").replace("_", " ").title()
            levels = [(e.get("level_min"), e.get("level_max")) for e in source.get("encounters", [])
                      if type(e.get("level_min")) is int and type(e.get("level_max")) is int]
            if levels:
                lo, hi = min(x[0] for x in levels), max(x[1] for x in levels)
                method += f" · Lv. {lo}" + (f"–{hi}" if hi != lo else "")
            _, notes = access_status(_requirements(pokemon, source, "pokemon"), Progress.from_state(self.app_state))
            controls.extend([ft.Text(f"{desc} — {method}", size=13, color=TEXT_SECONDARY),
                             ft.Text(" · ".join(notes), size=11, color=TEXT_MUTED)])
        return ft.Container(content=ft.Column(controls, spacing=4, scroll=ft.ScrollMode.AUTO), height=220, width=400)

    @staticmethod
    def _pokemon_family_stages(pokemon):
        return family_path(pokemon)[0]

    def _planned_stage_name(self, pokemon, stage_name):
        return normalized_display_name(stage_name, game=self.app_state.game)

    def _my_team_pokemon_name(self, pokemon_name):
        return normalized_display_name(pokemon_name, game=self.app_state.game)

    @staticmethod
    def _planned_form_options(pokemon_name):
        if pokemon_name in ("Indeedee", "Oinkologne", "Meowstic"):
            return [("Male", "gender"), ("Female", "gender")]
        if pokemon_name == "Toxtricity":
            return [("Amped", "form"), ("Low Key", "form")]
        return []

    @staticmethod
    def _normalized_pokemon_sprite_asset(pokemon_name, fallback_asset=None):
        path = resolve_artwork(str(pokemon_name or ""), gen9_root=ASSETS_DIR/"raw/pokesprite/pokemon-gen9",
                               gen8_root=SPRITE_DIR, exists=asset_exists)
        return path.relative_to(ASSETS_DIR).as_posix() if path else (fallback_asset if fallback_asset and asset_exists(ASSETS_DIR/fallback_asset) else None)

    def _planned_move_type_badge(self, pokemon_id, slot_index):
        slots = self.planned_moves.get(pokemon_id, [])
        move = (slots[slot_index] or {}).get("move_name") if slot_index < len(slots) else None
        type_ = self._move_type_by_name.get(str(move or "").casefold())
        if type_ and asset_exists(ASSETS_DIR/f"gen9_type_badges/{type_}.png"):
            return ft.Image(src=f"gen9_type_badges/{type_}.png", width=72, height=18, fit=ft.BoxFit.CONTAIN)
        return ft.Container(width=72, height=18)

    def _load_move_type_lookup(self):
        return {m["Move"].casefold(): m["Type"].lower() for m in self.app_state.moves_data if m.get("Move") and m.get("Type")}

    def _planned_ability_options(self, pokemon):
        from engine.ability_registry import eligible_abilities
        prefs = self.planned_pokemon_forms.get(pokemon["id"], {})
        identities = resolve_sv_candidates(pokemon["pokemon"], gender=prefs.get("gender"), form=prefs.get("form"))
        options = [tuple(eligible_abilities(identity, game=self.app_state.game)) for identity in identities]
        if not options:
            return ()
        return tuple(ability for ability in options[0] if all(ability in others for others in options[1:]))

    def _legal_methods(self, pokemon_id):
        record = next((r for r in self.pokemon if r["id"] == pokemon_id), None)
        if record is None:
            return {}
        prefs = self.planned_pokemon_forms.get(pokemon_id, {})
        ids = resolve_sv_candidates(record["pokemon"], gender=prefs.get("gender"), form=prefs.get("form"))
        learnsets = self.app_state.reference_data["learnsets"]["pokemon"]
        candidates = []
        for identity in ids:
            moves = learnsets.get(identity, {}).get("moves", {})
            candidates.append({name: {e.get("item") if e.get("method") == "tm" else e.get("method")
                                     for e in entries if e.get("supported_for_strategy") is True}
                               for name, entries in moves.items()})
        if not candidates:
            return {}
        result = {name: methods.copy() for name, methods in candidates[0].items()}
        for other in candidates[1:]:
            result = {name: methods & other.get(name, set()) for name, methods in result.items()}
        return {name: methods for name, methods in result.items() if methods}

    def _legal_moves_for_planned_pokemon(self, pokemon_id):
        return set(self._legal_methods(pokemon_id))

    def _legal_option(self, pokemon_id, option):
        methods = self._legal_methods(pokemon_id).get(option.get("move_name"), set())
        if not methods:
            return False
        source = option.get("source_item_id")
        if not source:
            return True
        item = next((i for i in self.items if i["id"] == source), None)
        return bool(item and item["name"].split(" ", 1)[0] in methods)

    def _move_planner_suggestions(self, query, *, pokemon_id="", limit=30):
        needle = query.strip().casefold()
        if not needle:
            return []
        methods = self._legal_methods(pokemon_id)
        result = []
        items = {i["id"]: i["name"].split(" ", 1)[0] for i in self.items}
        for opt in self._move_planner_options:
            if needle not in str(opt["display"]).casefold() and needle not in str(opt["move_name"]).casefold():
                continue
            legal = methods.get(opt["move_name"], set())
            if pokemon_id and (not legal or (opt["source_item_id"] and items.get(opt["source_item_id"]) not in legal)):
                continue
            result.append(ft.AutoCompleteSuggestion(key=f"{opt['move_name']} {opt['display']}", value=opt["display"]))
            if len(result) == limit:
                break
        return result

    def _handle_move_planner_select(self, event, pokemon_id, slot_index, control):
        option = self._move_plan_by_display.get(str(control.value or "").strip().casefold())
        if option is not None and not self._legal_option(pokemon_id, option):
            self._restore_move_planner_control(pokemon_id, slot_index, control)
            self._show_save_error("That move or acquisition method is not supported for this Pokémon in base Scarlet/Violet.")
            return
        super()._handle_move_planner_select(event, pokemon_id, slot_index, control)
