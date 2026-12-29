"""Scarlet/Violet My Team preview.

Familiar My Team editor, selected-Pokémon details and box, deliberately
isolated from the Sword/Shield battle, legality, strategy and journey engines.
"""
from __future__ import annotations

import json
import asyncio
from copy import deepcopy
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from uuid import uuid4

import flet as ft
import flet_datatable2 as fdt

from ui.constants import POKEMON_TYPES, TYPE_COLORS_GEN9 as TYPE_COLORS, SPRITE_DIR
from ui.theme import (
    BORDER_DEFAULT, CARD_RADIUS, PRIMARY_BLUE, SURFACE, SURFACE_RAISED,
    TEXT_MUTED, TEXT_PRIMARY, TEXT_SECONDARY, PRIMARY_BLUE_SOFT,
    FONT_FAMILY_DISPLAY, SUCCESS_SOFT,
)
from ui.viewmodels.app_state import AppState
from ui.storage.journey_storage import (
    serialize_journey_export, parse_journey_export, journey_export_filename,
)
from ui.rendering import get_sprite_path, asset_exists, get_item_sprite_src
from ui.components.reference_dialogs import show_type_matchup_dialog, show_move_dialog, show_item_dialog, show_ability_dialog
from ui.components.team_coverage_panel import team_coverage_panel
from ui.components.party_box_actions import PartyBoxActions
from ui.components.item_recommendation_dialogs import ItemRecommendationDialogs
from ui.components.evolution_dialogs import EvolutionDialogs
from ui.components.next_milestone import next_milestone
from engine.next_milestone import sv_evolution_levels
from ui.components.box_tiles import box_tiles, saved_member_location
from engine.team_coverage import team_coverage
from engine.mechanics import get_effective_move_type
from engine.battle_context import BattleContext

from engine.gen9_evolution_info import (evolution_info, evolution_steps,
                                        load_evolution_families, external_evolution_target)
from ui.gen9_detail_style import gen9_move_card_color
from engine.gen9_editor_validation import unverified_changes
from ui.components.move_override_dialog import show_unverified_move_dialog
from engine.gen9_team_fields import load_species_types, canonical_option, apply_species_types

ASSETS = Path(__file__).resolve().parents[2] / 'assets'
GEN9_ART = ASSETS / 'raw' / 'pokesprite' / 'pokemon-gen9'
GEN9_BADGES = ASSETS / 'gen9_type_badges'
STAT_KEYS = ('HP', 'ATK', 'DEF', 'SPA', 'SPD', 'SPE')
STAT_NAMES = {'HP':'HP','ATK':'Attack','DEF':'Defense','SPA':'Sp. Atk','SPD':'Sp. Def','SPE':'Speed'}
MOVE_KEYS = ('Move1', 'Move2', 'Move3', 'Move4')
# Match Gen VIII My Team exactly, inserting editable Tera Type beside the
# two natural types.
FIELDS = ('Pokemon','Nickname','Gender','Nature','Type1','Type2','TeraType','Level',
          *STAT_KEYS,*MOVE_KEYS,'Ability','Held Item')
LABELS = {'Pokemon':'Pokémon','Type1':'Primary Type','Type2':'Secondary Type',
          'TeraType':'Tera Type','ATK':'ATK','DEF':'DEF','SPA':'SPA','SPD':'SPD','SPE':'SPE',
          'Held Item':'Held Item', **{f'Move{i}':f'Move {i}' for i in range(1,5)}}
# Only these are editable as numeric values. Avoid Gen VIII stat estimates.
NUMERIC = set(STAT_KEYS) | {'Level'}
GENDER_OPTIONS = ('Male', 'Female', 'Genderless')
NATURE_OPTIONS = (
    'Adamant', 'Bashful', 'Bold', 'Brave', 'Calm', 'Careful', 'Docile',
    'Gentle', 'Hardy', 'Hasty', 'Impish', 'Jolly', 'Lax', 'Lonely', 'Mild',
    'Modest', 'Naive', 'Naughty', 'Quiet', 'Quirky', 'Rash', 'Relaxed',
    'Sassy', 'Serious', 'Timid',
)


def artwork_path(name: str, *, gender: str | None = None, nature: str | None = None, held_item: str | None = None, form: str | None = None) -> Path | None:
    from ui.gen9_battle_art import resolve_artwork
    return resolve_artwork(name, gender=gender, nature=nature, held_item=held_item,
                           form=form, gen9_root=GEN9_ART, gen8_root=SPRITE_DIR, exists=asset_exists)


class Gen9TeamView(PartyBoxActions, ItemRecommendationDialogs, EvolutionDialogs):
    def __init__(self, page: ft.Page, *, app_state: AppState, on_start_new_journey=None, on_journey_loaded=None, on_scroll_to=None):
        self.page, self.app_state = page, app_state
        self.on_start_new_journey = on_start_new_journey
        self.on_journey_loaded = on_journey_loaded
        self.on_scroll_to = on_scroll_to
        self.party = deepcopy(app_state.team_data)
        self.box = deepcopy(app_state.box_data)
        self.saved_party, self.saved_box = deepcopy(self.party), deepcopy(self.box)
        self.selected, self.show_box = 0, False
        # Controls stay mounted while the user edits; never rebuild on blur.
        self.editor_controls: dict[tuple[int, str], ft.Control] = {}
        self.party_management_host = ft.Container()
        self.party_management_selected_index = None
        self.pending_party_action = None
        self.pending_box_index = None
        self.pending_swap_party_index = None
        from engine.data_loader import load_json
        from engine.game_support import matches_game
        self.journey_item_by_name = {
            self._normalize_item_name(row["name"]): row
            for row in load_json("journey_items") if matches_game(row, app_state.game)
        }
        self._recommendation_target_source = None
        self._recommendation_target_index = None
        self._pending_recommended_item = None
        self._pending_save_evolution_prompts = []
        self._evolution_celebration_target = None
        self._evolution_celebration_sparkles = []
        self._evolution_celebration_row_index = None
        self.show_nicknames = bool(app_state.my_journey_data.get("show_nicknames", False))
        self.status = ft.Text('', color=TEXT_SECONDARY, size=13)
        self.host = ft.Container()
        self.journey_status = ft.Text('', color=TEXT_SECONDARY, size=13)
        # Name and learnset validation are enabled; battle evaluation is still deferred.
        self.move_types = self._read_move_types()
        self.moves_data = app_state.reference_data['moves_data']
        self.move_lookup = {str(move['Move']).casefold(): move for move in self.moves_data if move.get('Move')}
        self.type_chart = app_state.reference_data['type_chart']
        self.items_data = app_state.reference_data['items']
        data_dir = ASSETS.parent / 'data'
        self.species_types = load_species_types(data_dir)
        self.learnsets = app_state.reference_data["learnsets"]["pokemon"]
        self.ability_options = sorted(app_state.reference_data["abilities"])
        self.move_options = sorted({str(m['Move']) for m in self.moves_data if m.get('Move')})
        self.ability_descriptions = {row["Ability"]: row["Description"] for row in app_state.reference_data["ability_descriptions"]}
        self.ability_rules = app_state.reference_data.get('ability_rules', [])
        self.evolution_families = load_evolution_families(data_dir)
        self.item_options = ['None', *json.loads((data_dir / 'item_validation_sv.json').read_text(encoding='utf-8'))]
        self.item_options = list(dict.fromkeys(self.item_options))
        for record in self.party + self.box:
            apply_species_types(record, self.species_types)
        self.saved_party, self.saved_box = deepcopy(self.party), deepcopy(self.box)

    @property
    def has_unsaved_changes(self) -> bool:
        return self.party != self.saved_party or self.box != self.saved_box

    @property
    def working_team(self):
        return self.party

    @property
    def working_box(self):
        return self.box

    def discard_unsaved_changes(self) -> None:
        self.party, self.box = deepcopy(self.saved_party), deepcopy(self.saved_box)
        self.pending_party_action = self.pending_box_index = self.pending_swap_party_index = self.party_management_selected_index = None
        self.status.value = "Team is up to date."
        self.status.color = "#4ADE80"
        self.selected, self.show_box = 0, False
        self._render()
        self.page.update()

    def build(self) -> ft.Control:
        self._render()
        return self.host

    def _list(self) -> list[dict]:
        return self.saved_box if self.show_box else self.saved_party

    def _select(self, index: int, boxed: bool) -> None:
        self.show_box, self.selected = boxed, index
        self._render()
        self.page.update()

    def _add(self, event=None) -> None:
        if len(self.party) >= 6:
            return
        self.party.append({'Pokemon': None, 'Level': None, 'MemberID': f'pkm_{uuid4().hex}'})
        self._refresh_after_box_action()

    def begin_prefilled_pokemon_entry(self, pokemon_name: str) -> bool:
        """Prefill one unsaved editor row, or direct a full party to management."""
        name = canonical_option(pokemon_name, self.species_types)
        if not name:
            self.page.show_dialog(ft.SnackBar(content=ft.Text("Select a valid Scarlet/Violet Pokémon in My Team.")))
            return True
        if len(self.party) >= 6:
            self.page.show_dialog(ft.SnackBar(content=ft.Text("Party full. Move a Pokémon to My Box, then add the new Pokémon.")))
            return True
        record = {"Pokemon": name, "Level": None, "MemberID": f"pkm_{uuid4().hex}"}
        apply_species_types(record, self.species_types)
        self.party.append(record)
        self._refresh_after_box_action()
        return True

    def _party_management_artwork(self, pokemon):
        return self._image(pokemon, 46)

    def _refresh_after_box_action(self):
        self.status.value = 'Unsaved changes — select Save Team to keep these details.'
        self.status.color = TEXT_SECONDARY
        self._render()
        self.page.update()

    def _inspect_box_tile(self, pokemon):
        location = saved_member_location(pokemon, self.saved_party, self.saved_box)
        if location is not None:
            source, index = location
            self._select(index, source == 'box')

    async def _scroll_to_team_editor(self, *, offset=0, delay=0.10):
        if self.on_scroll_to is not None:
            await asyncio.sleep(delay)
            await self.on_scroll_to(offset=offset, duration=360, curve=ft.AnimationCurve.EASE_OUT_CUBIC)

    def _after_box_retrieval(self):
        self.page.run_task(self._scroll_to_team_editor)

    def _toggle_nickname_column(self, event=None):
        self.show_nicknames = not self.show_nicknames
        self._render()
        self.page.update()
        self.page.run_task(self.app_state.save_nickname_column_preference, self.show_nicknames)

    async def _save(self, event=None, *, confirmed=None) -> None:
        for record in self.party + self.box:
            if not apply_species_types(record, self.species_types):
                self.status.value = f"Choose a valid Scarlet/Violet Pokémon species or form: {record.get('Pokemon') or '(blank)'}"
                self.status.color = '#F87171'; self.page.update(); return
            for key in ('TeraType', 'Held Item', 'Ability', *MOVE_KEYS):
                raw = record.get(key)
                canonical = canonical_option(raw, self._options(key))
                if raw and not canonical:
                    if key in MOVE_KEYS:
                        self.status.value = f'Invalid move selection: {raw}'
                    elif key == 'Ability':
                        self.status.value = f'Invalid Ability selection: {raw}'
                    else:
                        self.status.value = f'Choose a valid {LABELS.get(key,key)}.' 
                    self.status.color = '#F87171'; self.page.update(); return
                record[key] = canonical
            for key in NUMERIC:
                value = record.get(key)
                if value in (None, ''): continue
                if not str(value).isdecimal() or (key == 'Level' and not 1 <= int(value) <= 100) or (key != 'Level' and not 0 <= int(value) <= 999):
                    self.status.value = f'{LABELS.get(key,key)} must be a valid number.'
                    self.status.color = '#F87171'
                    self.page.update()
                    return
        if any(not str(row.get('Pokemon') or '').strip() for row in self.party+self.box):
            self.status.value = 'Enter a species for each occupied slot before saving.'
            self.status.color = '#F87171'; self.page.update(); return
        draft = self.party + self.box
        unverified = unverified_changes(draft, self.saved_party, self.saved_box, self.learnsets)
        if unverified and confirmed != draft:
            snapshot = deepcopy(draft)
            async def keep(event=None):
                self.page.pop_dialog()
                await self._save(confirmed=snapshot)
            show_unverified_move_dialog(self.page, unverified, keep)
            return
        selected_rows = self._list()
        selected_member = selected_rows[self.selected] if 0 <= self.selected < len(selected_rows) else None
        pending_evolution_prompts = self._collect_save_evolution_prompts()
        saved = await self.app_state.save_gen9_tracker(self.party,self.box)
        if saved:
            self.party=deepcopy(self.app_state.team_data)
            self.box=deepcopy(self.app_state.box_data)
            self.saved_party,self.saved_box=deepcopy(self.party),deepcopy(self.box)
            location = saved_member_location(selected_member, self.saved_party, self.saved_box) if selected_member else None
            if location is not None:
                source, self.selected = location
                self.show_box = source == 'box'
            else:
                self.show_box, self.selected = not bool(self.saved_party), 0
            self.status.value='Team saved.'
            self.status.color='#4ADE80'
        else:
            self.status.value='Save failed; previous Journey retained.'
            self.status.color='#F87171'
        self._render(); self.page.update()
        if saved:
            self._pending_save_evolution_prompts = pending_evolution_prompts
            self._show_next_save_evolution_prompt()

    async def _export_journey(self, event=None) -> None:
        if self.has_unsaved_changes:
            self.journey_status.value = 'Save or discard changes before exporting.'
            self.journey_status.color = '#FFE5A3'; self.page.update(); return
        try:
            try: app_version = version('pokemon-battle-compass')
            except PackageNotFoundError: app_version = '0.3.1'
            serialized = serialize_journey_export(
                self.app_state.get_journey_export_copy(), app_version=app_version)
            await ft.FilePicker().save_file(
                dialog_title='Export Journey', file_name=journey_export_filename(),
                file_type=ft.FilePickerFileType.CUSTOM,allowed_extensions=['json'],
                src_bytes=serialized.encode('utf-8'))
            self.journey_status.value = 'Journey export requested.'
            self.journey_status.color = TEXT_SECONDARY
        except (OSError, RuntimeError, ValueError) as error:
            self.journey_status.value = f'Export failed: {error}'
            self.journey_status.color = '#F87171'
        self.page.update()

    async def _load_journey(self, event=None) -> None:
        if self.has_unsaved_changes:
            self.journey_status.value = 'Save or discard changes before loading a Journey.'
            self.journey_status.color = '#FFE5A3'; self.page.update(); return
        if self.page.web:
            self.journey_status.value = 'In the web version, use the Journey import page.'
            self.page.update()
            return
        try:
            selections = await ft.FilePicker().pick_files(
                dialog_title='Load Journey',allow_multiple=False,
                file_type=ft.FilePickerFileType.CUSTOM,allowed_extensions=['json'],
                with_data=True,cancel_upload_on_window_blur=False)
            if not selections: return
            selected=selections[0]
            if selected.bytes is not None:
                raw=selected.bytes.decode('utf-8')
            elif selected.path:
                raw=Path(selected.path).read_text(encoding='utf-8')
            else:
                raise ValueError('The selected file could not be read.')
            parsed=parse_journey_export(raw)
            if parsed.status != 'valid' or parsed.journey is None:
                raise ValueError(parsed.error or 'Invalid Journey export.')
            incoming=parsed.journey
            incoming_game = incoming.get('game', 'Sword')
        except (OSError, UnicodeError, ValueError, RuntimeError) as error:
            self.journey_status.value = f'Load failed: {error}'
            self.journey_status.color = '#F87171'; self.page.update(); return

        async def confirm(event=None):
            self.page.pop_dialog()
            if await self.app_state.import_journey(incoming):
                # The saved Journey, not the previous screen, determines the game.
                if self.app_state.game != incoming_game:
                    self.journey_status.value = (
                        f'Journey saved, but expected {incoming_game} and found '
                        f'{self.app_state.game}. Restart the application to reload it.'
                    )
                    self.journey_status.color = '#F87171'
                    self._render(); self.page.update()
                    return
                # Switching Sword/Shield <-> Scarlet/Violet must reconstruct
                # AppShell: its game-specific views are chosen at build time.
                if self.on_journey_loaded is not None:
                    self.on_journey_loaded()
                    return
                self.party=deepcopy(self.app_state.team_data)
                self.box=deepcopy(self.app_state.box_data)
                self.saved_party,self.saved_box=deepcopy(self.party),deepcopy(self.box)
                self.selected,self.show_box=0,False
                self.journey_status.value='Journey loaded.'
                self.journey_status.color='#4ADE80'
            else:
                self.journey_status.value='Could not save imported Journey.'
                self.journey_status.color='#F87171'
            self._render(); self.page.update()

        self.page.show_dialog(ft.AlertDialog(modal=True,
            title=ft.Text('Replace current Journey?'),
            content=ft.Text(
                f'Load the Pokémon {incoming_game} Journey? This replaces the '
                'current saved team and box and switches to that game.'),
            actions=[ft.TextButton('Cancel',on_click=lambda e:self.page.pop_dialog()),
                     ft.Button('Load Journey',on_click=confirm)]))

    def _options(self, key):
        if key in MOVE_KEYS:
            return self.move_options
        return {'Pokemon': list(self.species_types), 'TeraType': POKEMON_TYPES,
                'Held Item': self.item_options, 'Ability': self.ability_options}.get(key, ())

    def _suggestions(self, key, value):
        query = str(value or '').strip().casefold()
        options = self._options(key)
        if not query:
            return []
        matches = sorted((x for x in options if query in x.casefold()),
                         key=lambda x: (not x.casefold().startswith(query), x.casefold()))[:30]
        return [ft.AutoCompleteSuggestion(key=x, value=x) for x in matches]

    def _sync_editor_action_state(self):
        """Refresh Save/Discard immediately without rebuilding or losing focus."""
        dirty = self.has_unsaved_changes
        for name in ('save_button', 'discard_button'):
            button = getattr(self, name, None)
            if button is not None and button.disabled != (not dirty):
                button.disabled = not dirty
                button.update()
        self.status.value = 'Unsaved changes' if dirty else 'Team is up to date.'
        self.status.color = '#FFE5A3' if dirty else '#4ADE80'
        self.status.update()

    def _reference_change(self, key, control, row, index=None):
        value = str(control.value or '').strip()
        row[key] = canonical_option(value, self._options(key)) or value or None
        control.suggestions = self._suggestions(key, value)
        if key == 'Pokemon':
            apply_species_types(row, self.species_types)
            for field in ('Type1', 'Type2'):
                target = self.editor_controls.get((index, field))
                if target is not None:
                    target.value = row.get(field) or ''
                    target.update()
        self._sync_editor_action_state()
        control.update()

    def _reference_editor(self, key, row, width, index=None):
        value = str(row.get(key) or '')
        def change(event):
            self._reference_change(key, event.control, row, index)
        return ft.AutoComplete(value=value, width=width,
            suggestions=self._suggestions(key, value), suggestions_max_height=240,
            on_change=change, on_select=change)

    def _image(self,row:dict,size:int=128) -> ft.Control:
        name=str(row.get('Pokemon') or '')
        path=artwork_path(name, gender=row.get('Gender'),nature=row.get('Nature'), held_item=row.get('Held Item'), form=row.get('Form'))
        if path is None:
            return ft.Container(content=ft.Text('?',size=35,color=TEXT_MUTED),
                width=size,height=size,alignment=ft.Alignment.CENTER,bgcolor=SURFACE)
        return ft.Image(src=path.relative_to(ASSETS).as_posix(),width=size,height=size,
                        fit=ft.BoxFit.CONTAIN,semantics_label=name)

    def _type_badge(self, value: str | None, label: str = '', height: int = 24) -> ft.Control:
        name = str(value or '').strip().title()
        if name not in POKEMON_TYPES:
            return ft.Text(f'{label}: —' if label else '—', color=TEXT_MUTED, size=13)
        filename = f'{name.lower()}{"-tera" if label == "TERA" else ""}.png'
        path = GEN9_BADGES / filename
        if asset_exists(path):
            badge = ft.Image(src=f'gen9_type_badges/{filename}', height=height,
                             fit=ft.BoxFit.CONTAIN,
                             semantics_label=f'{name} {"Tera " if label == "TERA" else ""}type')
            return badge
        return ft.Container(content=ft.Text(name.upper(),
                color='#FFFFFF',weight=ft.FontWeight.BOLD,size=12),
                bgcolor=TYPE_COLORS[name],border_radius=5,
                padding=ft.Padding.symmetric(horizontal=10,vertical=5))

    def _record_name(self,row:dict) -> str:
        return str(row.get('Nickname') or row.get('Pokemon') or 'New Pokémon')

    def _table_change(self, index: int, key: str, value: str | None) -> None:
        """Change only the in-memory draft; storage changes at Save Team."""
        if not 0 <= index < len(self.party):
            return
        value = str(value or '').strip()
        if key in NUMERIC:
            # Permit an empty/incomplete number while editing. Save validates it.
            self.party[index][key] = int(value) if value.isdecimal() else (value or None)
        else:
            self.party[index][key] = value or None
        self._sync_editor_action_state()

    async def _focus_next_numeric_field(self, row_index: int, key: str) -> None:
        """Enter advances Level -> HP -> ... -> Speed -> next Level."""
        numeric_order = ('Level', *STAT_KEYS)
        if key not in numeric_order:
            return
        position = row_index * len(numeric_order) + numeric_order.index(key) + 1
        if position >= len(self.party) * len(numeric_order):
            return
        target_row, target_key_idx = divmod(position, len(numeric_order))
        target = self.editor_controls.get((target_row, numeric_order[target_key_idx]))
        if isinstance(target, ft.TextField):
            await target.focus()

    def _table_submit(self, index: int, key: str, value: str) -> None:
        """Enter advances focus; never persists or rebuilds the table."""
        self._table_change(index, key, value)
        if key in ('Level', *STAT_KEYS):
            self.page.run_task(self._focus_next_numeric_field, index, key)

    @staticmethod
    def _nature_suggestions(query: str) -> list[ft.AutoCompleteSuggestion]:
        """Small type-to-search list matching Gen VIII Nature entry."""
        query = str(query or '').strip().casefold()
        if not query:
            return []
        matches = ([nature for nature in NATURE_OPTIONS
                    if nature.casefold().startswith(query)] +
                   [nature for nature in NATURE_OPTIONS
                    if query in nature.casefold() and
                    not nature.casefold().startswith(query)])[:8]
        return [ft.AutoCompleteSuggestion(key=nature, value=nature)
                for nature in matches]

    def _nature_change(self, index: int, control: ft.AutoComplete) -> None:
        """Update draft and suggestions without rebuilding the table."""
        value = str(control.value or '')
        self._table_change(index, 'Nature', value)
        control.suggestions = self._nature_suggestions(value)
        control.update()

    def _build_editor_control(self, index: int, key: str, value: object) -> ft.Control:
        """Use Gen VIII's visible edit controls, not borderless display text."""
        current = '' if value is None else str(value)
        if key in ('Pokemon', 'TeraType', 'Held Item', 'Ability', *MOVE_KEYS):
            return self._reference_editor(key, self.party[index], 150 if key in MOVE_KEYS else 145 if key in ('Held Item', 'Ability') else 125, index)
        if key == 'Gender':
            return ft.Dropdown(
                value=current if current in GENDER_OPTIONS else None,
                options=[ft.DropdownOption(key=option, text=option)
                         for option in GENDER_OPTIONS],
                width=115, dense=True, text_size=12,
                on_select=lambda event, i=index, k=key:
                    self._table_change(i, k, event.control.value),
            )
        if key == 'Nature':
            return ft.AutoComplete(
                value=current,
                suggestions=self._nature_suggestions(current),
                suggestions_max_height=240,
                width=115,
                on_change=lambda event, i=index:
                    self._nature_change(i, event.control),
                on_select=lambda event, i=index:
                    self._table_change(i, 'Nature', event.control.value),
            )
        widths = {'Pokemon':125, 'Nickname':152, 'Type1':105, 'Type2':105,
                  'TeraType':105, 'Ability':145, 'Held Item':145,
                  **{move:150 for move in MOVE_KEYS}}
        width = widths.get(key, 64 if key in NUMERIC else 125)
        return ft.TextField(
            value=current, width=width, dense=True, text_size=12, read_only=key in ('Type1', 'Type2'),
            hint_text='Optional nickname' if key == 'Nickname' else None,
            text_align=ft.TextAlign.RIGHT if key in NUMERIC else ft.TextAlign.LEFT,
            keyboard_type=(ft.KeyboardType.NUMBER if key in NUMERIC
                           else ft.KeyboardType.TEXT),
            input_filter=(ft.InputFilter(allow=True, regex_string=r'^[0-9]*$',
                                         replacement_string='')
                          if key in NUMERIC else None),
            # Do not use on_blur to rebuild: focus must remain stable.
            on_change=lambda event, i=index, k=key:
                self._table_change(i, k, event.control.value),
            on_submit=lambda event, i=index, k=key:
                self._table_submit(i, k, event.control.value),
        )

    def _build_team_table(self) -> ft.Control:
        """Gen VIII's visibly editable table and single-Tab focus behavior."""
        widths = {'Pokemon':134,'Nickname':160,'Gender':120,'Nature':130,
                  'Level':76,'Type1':116,'Type2':116,'TeraType':116,
                  'Ability':166,'Held Item':166,
                  **{key:76 for key in STAT_KEYS},
                  **{key:166 for key in MOVE_KEYS}}
        columns = [key for key in FIELDS if key != 'Nickname' or self.show_nicknames]
        rows = []
        self.editor_controls = {}
        for index, record in enumerate(self.party):
            cells = []
            for key in columns:
                editor = self._build_editor_control(index, key, record.get(key))
                self.editor_controls[(index, key)] = editor
                # The pinned Pokémon cell has the same divider as Gen VIII.
                if key == 'Pokemon':
                    editor = ft.Container(
                        content=editor, padding=ft.Padding.only(right=7),
                        border=ft.Border.only(right=ft.BorderSide(1, BORDER_DEFAULT)),
                    )
                cells.append(ft.DataCell(editor))
            # Do not make rows selectable: selectable rows introduce an extra
            # focus stop between text fields in DataTable2 (double Tab).
            rows.append(ft.DataRow(cells=cells))
        return fdt.DataTable2(
            columns=[fdt.DataColumn2(label=ft.Text(LABELS.get(key,key),
                size=14,weight=ft.FontWeight.BOLD,color=TEXT_PRIMARY),
                fixed_width=widths[key]) for key in columns],
            rows=rows,fixed_left_columns=1,fixed_top_rows=1,
            fixed_columns_color=SURFACE,fixed_corner_color=SURFACE_RAISED,
            min_width=sum(widths[key] for key in columns),
            column_spacing=8,horizontal_margin=8,data_row_height=58,
            heading_row_height=46,
            border=ft.Border.all(1,BORDER_DEFAULT),border_radius=12,
            heading_row_color=SURFACE_RAISED,
        )

    def _refresh_selected_detail(self, index: int) -> None:
        if self.show_box or self.selected!=index:
            return
        # Never update the page on blur: it can consume the next Tab key.
        # The details refresh when selection changes or Save Team is pressed.

    @staticmethod
    def _read_move_types() -> dict[str, str]:
        path = Path(__file__).resolve().parents[2] / 'data' / 'moves.json'
        try:
            with path.open(encoding='utf-8') as source:
                moves = json.load(source)
            return {
                str(move['Move']).casefold(): str(move['Type'])
                for move in moves
                if isinstance(move, dict) and move.get('Move') and
                str(move.get('Type') or '') in POKEMON_TYPES
            }
        except (FileNotFoundError, OSError, ValueError, TypeError):
            return {}

    # Gen IX details retain the Gen VIII card structure and styling. The only
    # intentional difference in the header is an additional Tera Type line.
    # No Gen VIII battle, evolution, or legality helpers are invoked here.
    _NATURE_EFFECTS = {
        'Hardy': (None, None), 'Lonely': ('ATK', 'DEF'),
        'Brave': ('ATK', 'SPE'), 'Adamant': ('ATK', 'SPA'),
        'Naughty': ('ATK', 'SPD'), 'Bold': ('DEF', 'ATK'),
        'Docile': (None, None), 'Relaxed': ('DEF', 'SPE'),
        'Impish': ('DEF', 'SPA'), 'Lax': ('DEF', 'SPD'),
        'Timid': ('SPE', 'ATK'), 'Hasty': ('SPE', 'DEF'),
        'Serious': (None, None), 'Jolly': ('SPE', 'SPA'),
        'Naive': ('SPE', 'SPD'), 'Modest': ('SPA', 'ATK'),
        'Mild': ('SPA', 'DEF'), 'Quiet': ('SPA', 'SPE'),
        'Bashful': (None, None), 'Rash': ('SPA', 'SPD'),
        'Calm': ('SPD', 'ATK'), 'Gentle': ('SPD', 'DEF'),
        'Sassy': ('SPD', 'SPE'), 'Careful': ('SPD', 'SPA'),
        'Quirky': (None, None),
    }
    _STAT_COLORS = {
        'HP': '#4ADE80', 'ATK': '#F87171', 'DEF': '#FBBF24',
        'SPA': '#A78BFA', 'SPD': '#60A5FA', 'SPE': '#F472B6',
    }

    def _detail_selector(self) -> ft.Control:
        options = []
        for source, records in (('party', self.saved_party), ('box', self.saved_box)):
            if records:
                options.append(ft.DropdownOption(key=f"heading:{source}", content=ft.Text(f"{source.upper()} · {len(records)}", weight=ft.FontWeight.BOLD, color=TEXT_MUTED)))
            for index, row in enumerate(records):
                name = self._record_name(row)
                options.append(ft.DropdownOption(
                    key=f'{source}:{index}',
                    text=name,
                ))
        value = f'{"box" if self.show_box else "party"}:{self.selected}'
        if not options:
            return ft.Container()
        return ft.Dropdown(
            label='Select Pokémon',
            value=value,
            options=options,
            width=320,
            on_select=self._detail_selected,
        )

    def _detail_selected(self, event) -> None:
        value = str(event.control.value or '')
        if value.startswith('heading:'):
            event.control.value = f'{"box" if self.show_box else "party"}:{self.selected}'
            self.page.update()
            return
        try:
            source, index = value.split(':', 1)
            index = int(index)
        except (ValueError, TypeError):
            return
        if source == 'party' and 0 <= index < len(self.saved_party):
            self._select(index, False)
        elif source == 'box' and 0 <= index < len(self.saved_box):
            self._select(index, True)

    def _nature_summary(self, row: dict) -> ft.Control:
        nature = str(row.get('Nature') or '').strip().title()
        if nature not in self._NATURE_EFFECTS:
            return ft.Text('Nature: —', size=14, color=TEXT_MUTED)
        higher, lower = self._NATURE_EFFECTS[nature]
        controls = [ft.Text(f'Nature: {nature},', size=14,
                            weight=ft.FontWeight.BOLD, color=TEXT_SECONDARY)]
        if higher is None or lower is None:
            controls.append(ft.Text('Neutral', size=14, weight=ft.FontWeight.BOLD,
                                    color=TEXT_MUTED))
        else:
            controls.extend([
                ft.Icon(ft.Icons.ARROW_UPWARD_ROUNDED, size=17, color='#F87171'),
                ft.Text(higher, size=14, weight=ft.FontWeight.BOLD, color='#F87171'),
                ft.Text('/', size=14, color=TEXT_MUTED),
                ft.Icon(ft.Icons.ARROW_DOWNWARD_ROUNDED, size=17, color='#60A5FA'),
                ft.Text(lower, size=14, weight=ft.FontWeight.BOLD, color='#60A5FA'),
            ])
        return ft.Row(controls, spacing=4, tight=True, wrap=True,
                      vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def _stat_row(self, key: str, value: object, nature: str) -> ft.Control:
        try:
            number = int(value) if value is not None else 0
        except (ValueError, TypeError):
            number = 0
        up, down = self._NATURE_EFFECTS.get(nature, (None, None))
        value_color = ('#F87171' if key == up else '#60A5FA'
                       if key == down else TEXT_PRIMARY)
        return ft.Row([
            ft.Text(key, width=44, weight=ft.FontWeight.BOLD,
                    color=TEXT_SECONDARY),
            ft.ProgressBar(value=min(1.0, max(0.0, number / 300)),
                           expand=True, height=10,
                           color=self._STAT_COLORS[key], bgcolor='#22FFFFFF',
                           border_radius=6),
            ft.Text(str(number) if value not in (None, '') else '—',
                    width=40, text_align=ft.TextAlign.RIGHT,
                    weight=ft.FontWeight.BOLD, color=value_color),
        ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def _show_type_matchups(self, types):
        show_type_matchup_dialog(page=self.page, type_chart=self.type_chart,
                                  pokemon_types=list(types), gen9=True)

    def _header_badges(self, row):
        types = tuple(dict.fromkeys(row[k] for k in ('Type1', 'Type2') if row.get(k) in POKEMON_TYPES))
        badges = []
        if types:
            badges.append(ft.GestureDetector(content=ft.Row(
                [self._type_badge(t, height=20) for t in types], spacing=8, tight=True),
                mouse_cursor=ft.MouseCursor.CLICK,
                on_tap=lambda e: self._show_type_matchups(types)))
        tera = row.get('TeraType')
        if tera in POKEMON_TYPES:
            if badges:
                badges.append(ft.Container(width=1, height=23, bgcolor=TEXT_MUTED))
            badges.append(ft.GestureDetector(content=self._type_badge(tera, 'TERA', height=20),
                tooltip=f'{tera} defensive matchups when Terastallized', mouse_cursor=ft.MouseCursor.CLICK,
                on_tap=lambda e: self._show_type_matchups((tera,))))
        return ft.Row(badges, spacing=8, tight=True, wrap=True,
                      alignment=ft.MainAxisAlignment.CENTER,
                      vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def _move_cards(self, row: dict) -> ft.Control:
        cards = []
        for key in MOVE_KEYS:
            name = str(row.get(key) or '').strip()
            move = self.move_lookup.get(name.casefold())
            if move and move.get('Move') in {'Raging Bull', 'Revelation Dance'}:
                move = dict(move, Type=get_effective_move_type(row, move, context=BattleContext(self.app_state.game)))
            move_type = move.get('Type') if move else None
            elements = [ft.Text(name or 'Empty move slot', size=16,
                                weight=ft.FontWeight.BOLD,
                                color='#FFFFFFFF' if move else TEXT_SECONDARY, expand=True)]
            if move_type in POKEMON_TYPES:
                elements.append(ft.GestureDetector(content=self._type_badge(move_type, height=18),
                    mouse_cursor=ft.MouseCursor.CLICK, tooltip=f'View {move_type} offensive matchups',
                    on_tap=lambda e,t=move_type: show_type_matchup_dialog(page=self.page,
                        type_chart=self.type_chart, pokemon_type=t, mode='offensive', gen9=True)))
            card = ft.Container(content=ft.Row(elements, spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER), padding=14,
                    bgcolor=gen9_move_card_color(move_type),
                    opacity=1.0 if move else 0.55, border_radius=10,
                    tooltip=f'View details for {name}' if move else None)
            if move:
                card = ft.GestureDetector(content=card, mouse_cursor=ft.MouseCursor.CLICK,
                    on_tap=lambda e,m=move: show_move_dialog(page=self.page, move=m, gen9=True, my_team=True))
            cards.append(ft.Container(content=card, col={'xs': 12, 'sm': 6}))
        return ft.ResponsiveRow(cards, columns=12, spacing=12, run_spacing=12)

    def _item_identity(self, name):
        sprite = get_item_sprite_src(name)
        controls = [ft.Image(src=sprite, width=32, height=32, fit=ft.BoxFit.CONTAIN,
                             semantics_label=name)] if sprite else []
        controls.append(ft.Text(name, size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY, expand=True))
        return ft.Row(controls, spacing=9, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def _journey_checklist_contains_item(self, item_id):
        from engine.paldea_planning import item_requirements, sv_planner_catalog
        state = self.app_state.my_journey_data
        if any(r.get("id") == item_id for r in state.get("item_objectives", [])):
            return True
        game = self.app_state.game
        catalog = sv_planner_catalog(game)
        return item_id in item_requirements(catalog, list(self.journey_item_by_name.values()), state)

    def _add_recommended_item_to_checklist(self, event, item_name):
        item = self.journey_item_by_name.get(self._normalize_item_name(item_name))
        if item:
            self.page.pop_dialog()
            self.page.run_task(self._persist_recommended_item_to_checklist, item["id"], item_name)

    async def _persist_recommended_item_to_checklist(self, item_id, item_name):
        try:
            saved = await self.app_state.add_manual_item_objective(item_id=item_id, quantity=1)
        except (RuntimeError, ValueError):
            saved = False
        self.page.show_dialog(ft.SnackBar(content=ft.Text(
            f"{item_name} added to Journey Checklist." if saved else f"{item_name} could not be added to Journey Checklist."
        )))

    def _recommendation_target_record(self):
        source, index = self._recommendation_target_source, self._recommendation_target_index
        if source is None or index is None:
            return None
        records = self.saved_box if source == 'box' else self.saved_party
        if not 0 <= index < len(records):
            return None
        location = saved_member_location(records[index], self.party, self.box)
        return self.party[location[1]] if location is not None and location[0] == 'party' else None

    def _show_item_recommendations(self, row):
        self._recommendation_target_source = 'box' if self.show_box else 'party'
        self._recommendation_target_index = self.selected
        allowed = {name.casefold() for name in self.item_options}
        items = [item for item in self.items_data if str(item.get('Item', '')).casefold() in allowed]
        target = self._recommendation_target_record()
        record = deepcopy(target if target is not None else row)
        known, options = evolution_info(self.evolution_families, record.get('Pokemon'), record.get('Gender'))
        if known:
            record['CanEvolve'] = bool(options) or bool(external_evolution_target(record.get('Pokemon')))
        self._open_item_recommendations(record, items)

    def _apply_recommended_item_to_working_record(self, item_name):
        target = self._recommendation_target_record()
        if target is None or not canonical_option(item_name, self.item_options):
            return
        target['Held Item'] = item_name
        self._refresh_after_box_action()
        self.status.value = f"{item_name} added to {target.get('Pokemon')}. Save Team to keep it."
        self.status.color = '#FFE5A3'
        self.page.update()
        self._show_held_item_added_dialog(item_name, str(target.get('Pokemon') or 'this Pokémon'))

    def _detail_footer(self, row: dict) -> ft.Control:
        ability = str(row.get('Ability') or '—')
        item = str(row.get('Held Item') or '—')
        ability_card = ft.Container(content=ft.Column([
            ft.Text('Ability', size=13, color=TEXT_MUTED),
            ft.Text(ability, size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
        ], spacing=4), height=80, padding=14, bgcolor=PRIMARY_BLUE_SOFT, border_radius=10)
        if ability != '—':
            ability_card = ft.GestureDetector(content=ability_card, mouse_cursor=ft.MouseCursor.CLICK,
                on_tap=lambda e: show_ability_dialog(page=self.page, ability_name=ability,
                    ability_descriptions=self.ability_descriptions, ability_rules=self.ability_rules, modeling_pending=True))
        identity = self._item_identity(item)
        if item not in ('—', 'None'):
            identity = ft.GestureDetector(content=identity, mouse_cursor=ft.MouseCursor.CLICK,
                on_tap=lambda e: show_item_dialog(page=self.page, item_name=item,
                    items=self.items_data, item_sprite_src=get_item_sprite_src(item)))
        item_card = ft.Container(content=ft.Column([
            ft.Row([ft.Text('Held Item', size=13, color=TEXT_MUTED, expand=True),
                ft.IconButton(icon=ft.Icons.HELP_OUTLINE_ROUNDED, icon_size=22,
                    icon_color=SUCCESS_SOFT, width=20, height=20,
                    tooltip='View held item recommendations',
                    style=ft.ButtonStyle(padding=0), on_click=lambda e: self._show_item_recommendations(row))], spacing=6),
            identity], spacing=4), height=80, padding=14,
            bgcolor=PRIMARY_BLUE_SOFT, border_radius=10)
        return ft.ResponsiveRow([
            ft.Container(content=ability_card, col={'xs': 12, 'sm': 6}),
            ft.Container(content=item_card, col={'xs': 12, 'sm': 6}),
        ], columns=12, spacing=12, run_spacing=12)

    def _coverage(self):
        coverage = team_coverage([r for r in self.saved_party if r.get('Pokemon')], self.type_chart, self.moves_data, gen9=True)
        return ft.Container(width=1280, content=ft.Column([
            ft.Text('Based on the saved party’s natural types, equipped moves, and recorded Abilities. Boxed Pokémon, unsaved edits and Terastallization are excluded. Type coverage is not a damage or survival prediction.', size=13, color=TEXT_SECONDARY),
            team_coverage_panel(self.page, coverage, heading='Current Team Coverage', gen9=True,
                offensive_description='Best effectiveness from your team’s currently learned attacking moves against each single defending type; higher is better. No usable move means no coverage credit.')], spacing=12))

    @staticmethod
    def _normalize_pokemon_name(name):
        return str(name or '').strip().casefold()

    def _evolution_options_for_record(self, pokemon):
        _, options = evolution_info(self.evolution_families, pokemon.get('Pokemon'), pokemon.get('Gender'))
        return [{'into': name, 'display_text': requirement} for name, requirement in options]

    def _evolution_step_for(self, from_name, into_name):
        _, steps = evolution_steps(self.evolution_families, from_name)
        # Manual warning thresholds also apply to gender-qualified steps once
        # the selected branch has been filtered for the working record.
        for step in steps:
            if step['to'] == into_name:
                if step['method'] != 'level':
                    _, eligible_steps = evolution_steps(self.evolution_families, from_name, 'Female')
                    step = next((x for x in eligible_steps if x['to'] == into_name), step)
                return step
        return None

    def _is_final_evolution_stage(self, name):
        known, options = evolution_info(self.evolution_families, name)
        return known and not options and not external_evolution_target(name)

    def _request_detail_evolution(self, event=None):
        if self.show_box or not 0 <= self.selected < len(self.saved_party):
            return
        location = saved_member_location(self.saved_party[self.selected], self.party, self.box)
        if location is None or location[0] != 'party':
            return
        index = location[1]
        pokemon = self.party[index]
        options = self._evolution_options_for_record(pokemon)
        if len(options) == 1:
            self._request_evolution_option(index, pokemon, options[0])
        elif options:
            self._show_evolution_choice_dialog(index, pokemon, options, skip_standard_confirmation=False)

    def _apply_evolution_to_editor(self, row_index, old_name, evolved_name, pokemon):
        if not 0 <= row_index < len(self.party):
            return
        record = self.party[row_index]
        if record.get('MemberID') != pokemon.get('MemberID') or record.get('Pokemon') != old_name:
            return
        name = canonical_option(evolved_name, self.species_types)
        if not name:
            return
        old = deepcopy(record)
        record['Pokemon'] = name
        apply_species_types(record, self.species_types)
        self._refresh_after_box_action()
        self._show_evolution_celebration(row_index, old_name, name, old)

    def _evolution_artwork(self, pokemon_name, gender, *, held_item=None, nature=None, size=112):
        return self._image({'Pokemon': pokemon_name, 'Gender': gender,
                            'Held Item': held_item, 'Nature': nature}, size)

    def _collect_save_evolution_prompts(self):
        prompts = []
        for i, current in enumerate(self.party):
            location = saved_member_location(current, self.saved_party, self.saved_box)
            if location is None:
                continue
            previous = (self.saved_party if location[0] == 'party' else self.saved_box)[location[1]]
            if previous.get('Pokemon') != current.get('Pokemon'):
                continue
            old_level, level = self._safe_level(previous.get('Level')), self._safe_level(current.get('Level'))
            old_item = self._normalize_item_name(str(previous.get('Held Item') or ''))
            item = self._normalize_item_name(str(current.get('Held Item') or ''))
            _, steps = evolution_steps(self.evolution_families, current.get('Pokemon'), current.get('Gender'))
            triggered = []
            reason = ''
            for step in steps:
                if step['method'] != 'level':
                    continue
                threshold = self._safe_level(step.get('level'))
                if not threshold or level < threshold:
                    continue
                if old_level < threshold:
                    reason = 'level'
                    triggered.append(step)
                elif old_item == 'everstone' and item != 'everstone':
                    reason = 'everstone_removed'
                    triggered.append(step)
            if triggered:
                prompts.append({'row_index': i, 'pokemon': deepcopy(current), 'steps': triggered, 'reason': reason})
        return prompts

    def _evolution_summary(self, row: dict) -> ft.Control:
        known, options = evolution_info(self.evolution_families, row.get('Pokemon'), row.get('Gender'))
        if not options:
            return ft.Container(content=ft.Text(
                (f'Can evolve into {external_evolution_target(row.get("Pokemon"))} in another game'
                 if external_evolution_target(row.get('Pokemon')) else
                 'Final evolutionary stage' if known else 'Evolution information unavailable'),
                size=14, weight=ft.FontWeight.BOLD, color=TEXT_MUTED,
                text_align=ft.TextAlign.CENTER), margin=ft.Margin.only(top=4))
        controls = [ft.Text('Evolution Options' if len(options) > 1 else 'Next Evolution',
                size=13, weight=ft.FontWeight.BOLD, color=PRIMARY_BLUE,
                text_align=ft.TextAlign.CENTER),
            *[ft.Text(f'{name} — {requirement}', size=14, color=TEXT_SECONDARY,
                      text_align=ft.TextAlign.CENTER) for name, requirement in options]]
        location = saved_member_location(row, self.party, self.box)
        if not self.show_box and location is not None and location[0] == 'party':
            controls.append(ft.Button(content="Evolve!", icon=ft.Icons.AUTO_AWESOME_ROUNDED,
                bgcolor=PRIMARY_BLUE, color=TEXT_PRIMARY, icon_color=TEXT_PRIMARY,
                on_click=self._request_detail_evolution))
        return ft.Container(content=ft.Column(controls, spacing=6,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, tight=True),
            margin=ft.Margin.only(top=4), padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            bgcolor=PRIMARY_BLUE_SOFT, border_radius=10)

    def _detail(self, row: dict) -> ft.Control:
        name = str(row.get('Pokemon') or 'Unknown')
        gender = str(row.get('Gender') or '').strip().lower()
        name_controls = [ft.Text(name, size=32, weight=ft.FontWeight.BOLD,
                                 font_family=FONT_FAMILY_DISPLAY,
                                 color=TEXT_PRIMARY)]
        if gender in ('male', 'female'):
            name_controls.append(ft.Icon(
                ft.Icons.FEMALE if gender == 'female' else ft.Icons.MALE,
                size=22, color='#FF5BA7' if gender == 'female' else PRIMARY_BLUE))

        header = ft.ResponsiveRow([
            ft.Container(content=self._image(row, 170),
                         col={'xs': 12, 'sm': 4},
                         alignment=ft.Alignment.CENTER),
            ft.Container(content=ft.Column([
                ft.Row(name_controls, spacing=6,
                       alignment=ft.MainAxisAlignment.CENTER,
                       vertical_alignment=ft.CrossAxisAlignment.CENTER),
                self._header_badges(row),
                ft.Text(f'Lv. {row.get("Level") or "—"}', size=18,
                        color=TEXT_SECONDARY),
                self._evolution_summary(row),
                next_milestone(
                    row, self.learnsets,
                    sv_evolution_levels(row, evolution_steps(
                        self.evolution_families, row.get('Pokemon'), row.get('Gender'))[1]),
                    game=self.app_state.game,
                ),
            ], spacing=10, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                col={'xs': 12, 'sm': 8}, alignment=ft.Alignment.CENTER),
        ], columns=12, spacing=16, run_spacing=12,
           vertical_alignment=ft.CrossAxisAlignment.CENTER)
        nature = str(row.get('Nature') or '').strip().title()
        return ft.Container(
            content=ft.Column([
                header,
                ft.Divider(color=BORDER_DEFAULT, height=1),
                ft.ResponsiveRow([
                    ft.Container(content=ft.Text('Stats', size=19,
                        weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                        col={'xs': 12, 'sm': 4},
                        alignment=ft.Alignment.CENTER_LEFT),
                    ft.Container(content=self._nature_summary(row),
                        col={'xs': 12, 'sm': 8},
                        alignment=ft.Alignment.CENTER_RIGHT),
                ], columns=12, spacing=12, run_spacing=8,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Column([self._stat_row(key, row.get(key), nature)
                           for key in STAT_KEYS], spacing=9),
                ft.Column([
                    ft.Text('Moves', size=19, weight=ft.FontWeight.BOLD,
                            color=TEXT_PRIMARY),
                ], spacing=3),
                self._move_cards(row),
                self._detail_footer(row),
            ], spacing=16),
            padding=20, bgcolor=SURFACE_RAISED, border_radius=16,
        )

    def _panel(self,title:str,controls:list[ft.Control],width:int=1280) -> ft.Control:
        return ft.Container(content=ft.Column([
            ft.Text(title,size=29,weight=ft.FontWeight.BOLD,color=TEXT_PRIMARY),*controls,
        ],spacing=16),width=width,padding=22,bgcolor=SURFACE,
            border=ft.Border.all(1,BORDER_DEFAULT),border_radius=CARD_RADIUS)

    def _render(self) -> None:
        rows=self._list()
        if not rows and (self.saved_party or self.saved_box):
            self.show_box, self.selected = not bool(self.saved_party), 0
            rows = self._list()
        if self.selected>=len(rows): self.selected=max(0,len(rows)-1)
        selected=rows[self.selected] if rows and self.selected>=0 else None
        editor=[]
        editor.append(ft.Text('Update a level, stat, move, or item below, then save. Gen IX battle features are coming soon.',color=TEXT_SECONDARY))
        editor.append(ft.Text('Swipe horizontally to view additional fields.',size=12,color=TEXT_MUTED,italic=True))
        editor.append(ft.TextButton(content="Hide Nicknames" if self.show_nicknames else "Want to give your Pokémon nicknames? Click here",
            icon=ft.Icons.EDIT_OUTLINED, on_click=self._toggle_nickname_column))
        editor.append(self._build_team_table())
        self.add_pokemon_button = self._team_action_button('add', self._add, disabled=len(self.party) >= 6)
        self.manage_party_button = self._team_action_button('manage', self._show_party_management_dialog, disabled=not self.party)
        self.reorder_party_button = self._reorder_party_button()
        self.save_button = self._team_action_button('save', self._save, disabled=not self.has_unsaved_changes)
        self.discard_button = self._team_action_button('discard', lambda e: self.discard_unsaved_changes(), disabled=not self.has_unsaved_changes)
        editor.append(ft.Row([
            self.add_pokemon_button, self.manage_party_button, self.reorder_party_button,
            self.save_button, self.discard_button, self.status,
        ], spacing=14, wrap=True, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        details=([self._detail_selector(), self._detail(selected)]
                 if selected is not None else
                 [ft.Text('Select or add a Pokémon to see its details.', color=TEXT_SECONDARY)])
        box = [ft.Text('Boxed Pokémon remain part of your Journey. Use the controls below to move or release one; use Pokémon Details only when you want to inspect it.', color=TEXT_SECONDARY)]
        def tile_selected(pokemon):
            location = saved_member_location(pokemon, self.saved_party, self.saved_box)
            return location is not None and location == ('box' if self.show_box else 'party', self.selected)
        box.append(box_tiles(self.box, image=self._image, label=self._record_name,
            selected=tile_selected, inspect=self._inspect_box_tile))
        box.append(ft.Row([
            ft.Button('Move to Party', icon=ft.Icons.SWAP_HORIZ_ROUNDED,
                on_click=self._request_move_boxed_to_party, disabled=not self.box),
            ft.Button('Release', icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                color='#FCA5A5', icon_color='#FCA5A5', on_click=self._request_release_boxed,
                disabled=not self.box),
        ], wrap=True, spacing=14))
        notice = ft.Text('Pokémon Details reflect the saved team and Box. Save Team to see your changes.',
            color=TEXT_MUTED, size=13)
        content=[self._panel('Manage My Team',editor),self._panel('Pokémon Details',[notice,*details],940),
                 self._panel('My Box',box,940), self._coverage()]
        self.host.content=ft.Column(content,spacing=24,horizontal_alignment=ft.CrossAxisAlignment.CENTER)
