"""
Battle Compass primary view.
Manages battle-selection controls, calls the existing engine through the
Battle Compass ViewModel, and renders live recommendation components.
"""
from __future__ import annotations
from collections.abc import Awaitable, Callable
from dataclasses import replace
import json
from pathlib import Path
import re
from typing import cast
import flet as ft
from ui.components.full_analysis import (
    FULL_ANALYSIS_SCROLL_KEY,
    FullAnalysis,
)
from ui.components.opponent_card import OpponentCard
from ui.components.strategy_move_card import strategy_move_card
from ui.components.other_strong_options import (
    OtherStrongOptions,
    StrongOptionData,
    StrongOptionNote,
)
from ui.components.recommendation_card import RecommendationCard
from engine.base_stats_registry import base_stat_profiles
from engine.battle_context import BattleContext
from engine.mechanics import (
    entry_weather, get_active_tera_type,
    get_effective_pokemon_types, get_direct_ability_power_multiplier,
)
from engine.calculations import (calculate_move_score, get_weather_ability_power_multiplier,
    resolve_scored_move, move_item_score_multiplier, get_move_type_multiplier)
from engine.learnsets import supported_strategy_move_methods, supported_strategy_move_names
from engine.coverage_planning import catalog_team_member
from engine.team_coverage import team_coverage
from engine.team_complementarity import rank_with_team_coverage
from ui.components.team_coverage_panel import team_coverage_panel
from engine.strategy_capabilities import (
    evaluate_strategy_recommendations,
    evaluate_strategy_viability,
    recognize_team_capabilities,
    recognize_pokemon_capabilities,
    recommend_strategy_pokemon_additions,
    recommend_strategy_moves_for_added_pokemon,
    strategy_move_guidance,
)
from engine.strategy_definitions import (
    RECOMMENDER_STRATEGY_IDS,
    get_strategy_definition,
)
from ui.components.reference_dialogs import (
    show_type_matchup_dialog,
)
from ui.rendering import (
    asset_exists,
    get_sprite_path,
    opponent_uses_gmax,
)
from ui.theme import (
    BORDER_DEFAULT,
    CONTENT_MAX_WIDTH,
    PRIMARY_BLUE,
    SUCCESS,
    WARNING,
    SURFACE,
    SURFACE_RAISED,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_SIZE_FEATURED_TITLE,
    TEXT_SIZE_CARD_TITLE,
    FONT_FAMILY_HEADER,
)
from ui.viewmodels.app_state import AppState
from ui.pokemon_display import pokemon_display_name
from ui.strategy_ui import (
    TEAM_STRATEGY_LABELS,
    strategy_color,
    strategy_compact_description,
    strategy_label,
)
from ui.viewmodels.battle_compass_vm import (
    BattleCompassViewModel,
    MatchupViewModel,
    build_battle_compass_view_model,
    get_effectiveness_label,
)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = PROJECT_ROOT / "assets"
DATA_DIR = PROJECT_ROOT / "data"
TRAINER_TEXTURE_DIR = (
    ASSETS_DIR
    / "raw"
    / "pokesprite"
    / "pokemon-gen8"
    / "regular"
)
STARTER_OPTIONS = [
    "Grookey",
    "Scorbunny",
    "Sobble",
]
class BattleCompassView:
    """Interactive Battle Compass view backed by the existing engine."""
    def __init__(
        self,
        page: ft.Page,
        *,
        app_state: AppState,
        team_data: list[dict] | None = None,
        selected_starter: str | None = None,
        on_start_new_journey: Callable[[], None] | None = None,
    ) -> None:
        self.page = page
        self.app_state = app_state
        from engine.tera_selection import BattleTeraSelection
        self.tera_selection = BattleTeraSelection()
        self.on_start_new_journey = on_start_new_journey
        self.on_strategy_updated: Callable[[str], None] | None = None
        self.on_journey_updated: Callable[[], None] | None = None
        self.on_scroll_to: Callable[..., Awaitable[None]] | None = None
        reference_data = app_state.reference_data
        self.team_data = (
            team_data
            if team_data is not None
            else reference_data["team_data"]
        )
        self.opponents = reference_data["opponents"]
        self.items = reference_data["items"]
        self.ability_rules = reference_data["ability_rules"]
        self.ability_descriptions = {
            row["Ability"]: row["Description"]
            for row in reference_data.get(
                "ability_descriptions",
                [],
            )
            if isinstance(row, dict)
            and isinstance(row.get("Ability"), str)
            and isinstance(row.get("Description"), str)
        }
        self.moves_data = reference_data["moves_data"]
        self.move_lookup = {
            move["Move"]: move
            for move in self.moves_data
            if isinstance(
                move.get("Move"),
                str,
            )
            and move.get("Move")
        }
        self.type_chart = reference_data["type_chart"]
        self.learnsets_data = reference_data["learnsets"]
        self.starter_options = ["Sprigatito", "Fuecoco", "Quaxly"] if app_state.game in ("Scarlet", "Violet") else STARTER_OPTIONS
        self.strategy_pokemon_catalog = self._load_strategy_json(
            DATA_DIR / "journey_pokemon.json"
        )
        self.strategy_item_catalog = self._load_strategy_json(
            DATA_DIR / "journey_items.json"
        )
        from engine.game_support import matches_game
        self.strategy_pokemon_catalog = [r for r in self.strategy_pokemon_catalog if matches_game(r, app_state.game)]
        self.strategy_item_catalog = [r for r in self.strategy_item_catalog if matches_game(r, app_state.game)]
        self.journey_starter = (
            selected_starter
            if selected_starter in self.starter_options
            else self.starter_options[0]
        )
        self.selected_starter = self.journey_starter
        self.pending_starter: str | None = None
        saved_selection = (
            self.app_state.battle_compass_selection
        )
        self.selected_trainer = (
            saved_selection.get("trainer")
            or ""
        )
        self.selected_battle = (
            saved_selection.get("battle")
            or ""
        )
        self.selected_opponent_name = (
            saved_selection.get("opponent")
            or ""
        )
        self.filtered_opponents: list[dict] = []
        self.battle_opponents: list[dict] = []
        # Battle-scoped, player-correctable weather; no speculative roster simulation.
        self.current_weather: str | None = None
        self._weather_state_battle = (self.selected_trainer, self.selected_battle)

        self.starter_dropdown = ft.Dropdown(
            label="Your Starter",
            value=self.selected_starter,
            options=self._dropdown_options(
                self.starter_options
            ),
            on_select=self._handle_starter_change,
        )
        self.trainer_dropdown = ft.Dropdown(
            label="Trainer",
            on_select=self._handle_trainer_change,
            col={
                "xs": 12,
                "md": 4,
            },
        )
        self.battle_dropdown = ft.Dropdown(
            label="Battle",
            on_select=self._handle_battle_change,
            col={
                "xs": 12,
                "md": 4,
            },
        )
        self.opponent_dropdown = ft.Dropdown(
            label="Opponent Pokémon",
            on_select=self._handle_opponent_change,
        )
        self.strategy_status = ft.Text(
            "",
            size=12,
            color=TEXT_MUTED,
            visible=False,
        )
        self.team_strategy_dropdown = ft.Dropdown(
            label="Team Strategy",
            value=self.app_state.team_strategy,
            options=self._team_strategy_options(),
            width=330,
            on_select=self._handle_team_strategy_change,
            text_style=ft.TextStyle(
                color=strategy_color(self.app_state.team_strategy),
                weight=ft.FontWeight.BOLD,
            ),
        )
        self.strategy_description_text = ft.Text(
            strategy_compact_description(self.app_state.team_strategy),
            size=13,
            color=TEXT_SECONDARY,
            tooltip="",  # Already visible in full; avoid a duplicate hover overlay.
        )
        self.strategy_recommender_button = ft.IconButton(
            icon=ft.Icons.HELP_OUTLINE_ROUNDED,
            icon_color=SUCCESS,
            icon_size=28,
            tooltip="Which strategy fits this team?",
            on_click=self._show_strategy_recommender,
        )
        self.results_host = ft.Container(
            width=CONTENT_MAX_WIDTH,
        )
        self._initialize_selections()
        self._refresh_results()
    @staticmethod
    def _load_strategy_json(path: Path) -> list[dict]:
        """Load optional Journey catalog data used by the strategy recommender."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return []
        return [record for record in data if isinstance(record, dict)] if isinstance(data, list) else []

    @staticmethod
    def _strategy_name_key(value: object) -> str:
        return " ".join(str(value or "").strip().casefold().split())

    def _strategy_catalog_record_for_name(self, pokemon_name: str) -> dict | None:
        """Resolve a recommendation name back to its Team Planner catalog row."""
        wanted = self._strategy_name_key(re.sub(r"\s+\((?:male|female)\)$", "", pokemon_name, flags=re.IGNORECASE))
        if not wanted:
            return None
        for record in self.strategy_pokemon_catalog:
            names = {
                self._strategy_name_key(record.get("pokemon")),
                self._strategy_name_key(record.get("acquire_as")),
            }
            for step in record.get("evolution_steps", []):
                if isinstance(step, dict):
                    names.add(self._strategy_name_key(step.get("from")))
                    names.add(self._strategy_name_key(step.get("to")))
            if wanted in names:
                return record
        return None

    def _strategy_candidate_record(self, catalog_record: dict) -> dict:
        """Adapt one Journey catalog row to the capability recognizer shape."""
        candidate = dict(catalog_record)
        candidate["Pokemon"] = str(
            catalog_record.get("pokemon")
            or catalog_record.get("Pokemon")
            or catalog_record.get("acquire_as")
            or ""
        ).strip()
        aliases = {
            "Ability": ("Ability", "ability"),
            "Type1": ("Type1", "type1", "primary_type"),
            "Type2": ("Type2", "type2", "secondary_type"),
            "Form": ("Form", "form"),
            "Gender": ("Gender", "gender"),
            "Nature": ("Nature", "nature"),
            "BaseSPE": ("BaseSPE", "BaseSpe", "BaseSpeed", "base_speed"),
        }
        for target, sources in aliases.items():
            for source in sources:
                value = catalog_record.get(source)
                if value not in (None, ""):
                    candidate[target] = value
                    break
        if not candidate.get("Ability"):
            abilities = catalog_record.get("abilities")
            if isinstance(abilities, list) and len(abilities) == 1:
                candidate["Ability"] = str(abilities[0])
        return candidate

    def _strategy_candidate_pokemon_data(self) -> list[dict]:
        """Return all Sword catalog final forms, regardless of earned badges."""
        earned_badges = self.app_state.earned_badges
        active_names = {
            self._strategy_name_key(pokemon.get("Pokemon"))
            for pokemon in self.team_data
            if isinstance(pokemon, dict) and pokemon.get("Pokemon")
        }
        candidates: list[dict] = []
        seen: set[str] = set()
        for record in self.strategy_pokemon_catalog:
            name = str(record.get("pokemon") or record.get("Pokemon") or "").strip()
            if not name:
                continue
            try:
                required_badge = int(record.get("required_badge", 0) or 0)
            except (TypeError, ValueError):
                required_badge = 0
            name_key = self._strategy_name_key(name)
            if name_key in active_names or name_key in seen:
                continue
            candidate = self._strategy_candidate_record(record)
            candidate["required_badge"] = required_badge
            candidate["_journey_starter"] = self.journey_starter
            candidate["_available_now"] = required_badge <= earned_badges
            if candidate.get("Pokemon"):
                # Only form-dependent species are expanded. A single Journey
                # objective still represents the species; recommendations
                # evaluate both learnsets and Ability eligibility separately.
                if name_key in {"meowstic", "indeedee"} and not candidate.get("Gender"):
                    for gender in ("Male", "Female"):
                        variant = dict(candidate, Gender=gender, _strategy_gender_variant=True)
                        candidates.append(variant)
                else:
                    candidates.append(candidate)
                seen.add(name_key)
        return candidates

    def _strategy_planner_status(self, pokemon_id: str) -> tuple[bool, list[str], int]:
        """Current Journey plan, keyed by catalog ID (including evolution lines)."""
        state = self.app_state.my_journey_data
        planned = pokemon_id in state.get("planned_pokemon_ids", [])
        slots = state.get("planned_moves", {}).get(pokemon_id, [])
        names = [str(slot.get("move_name") or "").strip()
                 for slot in slots if isinstance(slot, dict) and slot.get("move_name")]
        return planned, names, max(0, 4 - len([slot for slot in slots if slot is not None]))

    def _strategy_plan_preflight(self, pokemon_id: str, move_names: list[str]) -> str | None:
        """Prevent stale dialogs from trying to overwrite a filled move plan."""
        planned, existing, free = self._strategy_planner_status(pokemon_id)
        existing_keys = {name.casefold() for name in existing}
        additions = {name.strip().casefold() for name in move_names
                     if name.strip() and name.strip().casefold() not in existing_keys}
        if len(additions) > free:
            return (f"Already planned: this Pokémon has {free} free Move Planner slot(s), "
                    f"but you selected {len(additions)} new move(s). "
                    "Review its existing moves in My Journey before adding more.")
        if planned and not additions:
            return "Already planned in My Journey. No new moves need adding."
        return None

    def _strategy_move_source_id(
        self,
        pokemon: dict,
        move_name: str,
    ) -> str | None:
        """Return a required TM/TR Journey item when no free supported method exists."""
        methods = supported_strategy_move_methods(
            pokemon,
            move_name,
            self.learnsets_data,
        )
        if not methods:
            return None
        if any(
            str(method.get("method") or "").casefold()
            not in {"tm", "tr"}
            and not method.get("item")
            for method in methods
        ):
            return None
        item_codes = [
            str(method.get("item") or "").strip().upper()
            for method in methods
            if str(method.get("item") or "").strip()
        ]
        if not item_codes:
            return None
        for item_code in item_codes:
            match = re.match(r"^(TM|TR)\s*0*(\d+)$", item_code, re.IGNORECASE)
            if match is None:
                continue
            kind, number = match.group(1).upper(), str(int(match.group(2)))
            for item in self.strategy_item_catalog:
                item_name = str(item.get("name") or "").strip()
                item_match = re.match(
                    r"^(TM|TR)\s*0*(\d+)\b",
                    item_name,
                    re.IGNORECASE,
                )
                if (
                    item_match is not None
                    and item_match.group(1).upper() == kind
                    and str(int(item_match.group(2))) == number
                ):
                    return str(item.get("id") or "").strip() or None
        return None

    @staticmethod
    def _strategy_viability_color(viability: str) -> str:
        if viability == "Strong":
            return SUCCESS
        if viability == "Viable":
            return PRIMARY_BLUE
        return WARNING

    def _strategy_analysis(self, strategy_key: str):
        return evaluate_strategy_recommendations(
            strategy_key,
            self.team_data,
            [] if self.app_state.game in ("Scarlet", "Violet") else self._strategy_candidate_pokemon_data(),
            self.moves_data,
            self.learnsets_data,
            pokemon_limit=3,
            move_limit=5,
        )

    def _team_coverage_in_recommender(self, members: list[dict]) -> ft.Control:
        """Coverage uses equipped moves for My Team and saved moves for goals."""
        prepared = []
        for mon in members[:6]:
            if mon.get('Type1'):
                prepared.append(mon)
                continue
            record = self._strategy_catalog_record_for_name(str(mon.get('Pokemon') or ''))
            if record is None:
                prepared.append(mon)
                continue
            moves = [str(mon.get(f'Move{i}') or '') for i in range(1,5)]
            prepared.append(catalog_team_member(record,moves=moves,
                ability=str(mon.get('Ability') or ''),form=str(mon.get('Form') or ''),
                gender=str(mon.get('Gender') or '')))
        gen9 = self.app_state.game in ('Scarlet', 'Violet')
        coverage = team_coverage(prepared, self.type_chart, self.moves_data, gen9=gen9)
        return team_coverage_panel(self.page, coverage, heading='Current Team Coverage' if gen9 else 'Projected Team Coverage', gen9=gen9)

    def _show_strategy_recommender(
        self,
        event: ft.Event[ft.IconButton] | None = None,
    ) -> None:
        """Compare canonical strategies against the current equipped team."""
        del event
        gen9 = self.app_state.game in ("Scarlet", "Violet")
        analyses = {
            key: self._strategy_analysis(key)
            for key in RECOMMENDER_STRATEGY_IDS
        }
        self._strategy_recommender_results = analyses

        cards: list[ft.Control] = []
        for strategy_key in RECOMMENDER_STRATEGY_IDS:
            definition = get_strategy_definition(strategy_key)
            analysis = analyses[strategy_key]
            viability = analysis.viability
            if not gen9:
                planned_viability, _, projected_members, omitted_count = self._strategy_planned_snapshot(strategy_key, rank=False)
            viability_color = self._strategy_viability_color(viability.viability)

            detail_controls: list[ft.Control] = [
                ft.Row(
                    controls=[
                        ft.Text(
                            definition.label,
                            size=18,
                            weight=ft.FontWeight.BOLD,
                            color=definition.color,
                            expand=True,
                        ),
                        ft.Container(
                            content=ft.Text(
                                viability.viability,
                                size=12,
                                weight=ft.FontWeight.BOLD,
                                color=viability_color,
                            ),
                            padding=ft.Padding.symmetric(horizontal=10, vertical=5),
                            border=ft.Border.all(1, viability_color),
                            border_radius=14,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Text(
                    definition.compact_description,
                    size=13,
                    color=TEXT_SECONDARY,
                ),
                ft.Text("Current Team Readiness: " + viability.viability,
                        size=12, color=TEXT_MUTED),
            ]
            if gen9:
                detail_controls.append(ft.Text(viability.summary, size=13, color=TEXT_PRIMARY))
                for change in analysis.move_changes[:3]:
                    detail_controls.append(ft.Text(change.summary, size=12, color=TEXT_SECONDARY))
            else:
                detail_controls.extend([
                    ft.Text("Planned Strategy Readiness: " + planned_viability.viability,
                            size=13, weight=ft.FontWeight.BOLD,
                            color=self._strategy_viability_color(planned_viability.viability)),
                    # The two snapshots often give identical missing-requirement
                    # explanations. Show that text once instead of duplicating it.
                    ft.Text(viability.summary, size=13, color=TEXT_PRIMARY)
                    if viability.summary != planned_viability.summary
                    else ft.Container(),
                    ft.Text(planned_viability.summary, size=12, color=TEXT_SECONDARY),
                    ft.Text("Counted in plan: " + (", ".join(self._strategy_member_display(p) for p in projected_members) or "none")
                            + (f" ({omitted_count} planned selection(s) beyond six; see planning details)" if omitted_count else ""),
                            size=12, color=TEXT_MUTED),
                ])
            if viability.contributing_pokemon:
                detail_controls.append(
                    ft.Text(
                        "Current contributors: "
                        + ", ".join(viability.contributing_pokemon),
                        size=12,
                        color=TEXT_MUTED,
                    )
                )
            if analysis.one_change_away:
                detail_controls.append(
                    ft.Text(
                        "You are one supported change away from a viable version of this strategy.",
                        size=12,
                        color=SUCCESS,
                        weight=ft.FontWeight.W_600,
                    )
                )

            if viability.viability in {"Viable", "Strong"}:
                action = ft.Button(
                    content=(
                        "Selected Strategy"
                        if strategy_key == self.app_state.team_strategy
                        else "Use This Strategy"
                    ),
                    icon=(
                        ft.Icons.CHECK_CIRCLE_ROUNDED
                        if strategy_key == self.app_state.team_strategy
                        else ft.Icons.ARROW_FORWARD_ROUNDED
                    ),
                    disabled=strategy_key == self.app_state.team_strategy,
                    on_click=(
                        lambda e, key=strategy_key:
                        self._select_strategy_from_recommender(e, key)
                    ),
                )
            elif not gen9:
                action = ft.Button(
                    content="Build toward this strategy",
                    icon=ft.Icons.EDIT_NOTE_ROUNDED,
                    on_click=(
                        lambda e, key=strategy_key:
                        self._show_strategy_build_options(e, key)
                    ),
                )
            else:
                action = ft.Text("Choose this strategy directly in Battle Settings to experiment.", size=12, color=TEXT_MUTED)
            detail_controls.append(action)
            if not gen9 and strategy_key != "strongest_matchup" and viability.viability in {"Viable", "Strong"}:
                detail_controls.append(ft.Button(
                    content="Continue Planning This Strategy",
                    icon=ft.Icons.ADD_CIRCLE_OUTLINE_ROUNDED,
                    on_click=lambda e, key=strategy_key: self._show_strategy_build_options(e, key),
                ))

            cards.append(
                ft.Container(
                    content=ft.Column(
                        controls=detail_controls,
                        spacing=8,
                        tight=True,
                    ),
                    padding=16,
                    bgcolor=SURFACE_RAISED,
                    border=ft.Border.all(1, definition.color),
                    border_radius=12,
                )
            )

        if gen9:
            cards.insert(0, self._team_coverage_in_recommender(self.team_data))
            cards.append(ft.Text("Journey planning and new teammate suggestions will be enabled with My Journey.", size=12, color=TEXT_MUTED))
        else:
            _, _, coverage_team, _ = self._strategy_planned_snapshot(self.app_state.team_strategy,rank=False)
            cards.insert(0,self._team_coverage_in_recommender(coverage_team))

        cards.append(
            ft.Text(
                (
                    "Incomplete does not lock a strategy. Close this window and choose "
                    "any strategy directly from Team Strategy if you want to experiment "
                    "with the current team anyway."
                ),
                size=12,
                color=TEXT_MUTED,
                italic=True,
            )
        )

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(
                    "Strategy Recommender",
                    weight=ft.FontWeight.BOLD,
                    font_family=FONT_FAMILY_HEADER,
                    color=TEXT_PRIMARY,
                ),
                content=ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Text(
                                (
                                    "Battle Compass compares your currently equipped team "
                                    "against each strategy. Readiness is guidance, not a lock."
                                ),
                                size=14,
                                color=TEXT_SECONDARY,
                            ),
                            *cards,
                        ],
                        spacing=12,
                        scroll=ft.ScrollMode.AUTO,
                    ),
                    width=720,
                    height=590,
                ),
                actions=[
                    ft.Button(
                        content="Close",
                        on_click=lambda e: self.page.pop_dialog(),
                    )
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    def _select_strategy_from_recommender(
        self,
        event: ft.Event[ft.Button],
        strategy_key: str,
    ) -> None:
        del event
        self.page.pop_dialog()
        self._apply_team_strategy_style(strategy_key)
        self.team_strategy_dropdown.disabled = True
        self.page.update()
        self.page.run_task(self._persist_team_strategy, strategy_key)

    @staticmethod
    def _strategy_member_display(pokemon: dict) -> str:
        """Show known gender/form without altering the species used by the engine."""
        name = str(pokemon.get("Pokemon") or "Unknown Pokémon")
        gender = str(pokemon.get("Gender") or "").strip()
        form = str(pokemon.get("Form") or "").strip()
        if name in {"Meowstic", "Indeedee"} and gender in {"Male", "Female"}:
            return f"{name} ({gender})"
        if name == "Toxtricity" and form in {"Amped", "Low Key"}:
            return f"{name} ({form})"
        if form and form.casefold() != name.casefold() and not name.casefold().startswith(form.casefold()):
            return f"{name} ({form})"
        return name

    def _strategy_planned_snapshot(self, strategy_key: str, *, rank: bool = True):
        """Projected six-member plan; unlike live readiness, uses selected planned moves.

        Owned party members use their equipped moves. Unowned planned members use only
        committed Move Planner slots. No learnable moves or hypothetical Hidden Abilities
        are treated as already equipped/selected.
        """
        state = self.app_state.my_journey_data
        planned_ids = list(state.get("planned_pokemon_ids", []))
        planned_slots = state.get("planned_moves", {})
        planned_forms = state.get("planned_pokemon_forms", {})
        lookup = self.move_lookup
        owned = [p for p in self.team_data if isinstance(p, dict) and p.get("Pokemon")]
        # The active party defines the first slots; remaining ordered plan fills to six.
        team = [dict(p) for p in owned[:6]]
        results = [recognize_pokemon_capabilities(p, lookup) for p in team]
        included_ids: list[str] = []
        for pokemon_id in planned_ids:
            record = next((r for r in self.strategy_pokemon_catalog
                           if str(r.get("id") or "").strip() == pokemon_id.split("~", 1)[0]), None)
            if not record:
                continue
            if any(self.app_state._planned_pokemon_matches_owned_record(record, p) for p in owned):
                included_ids.append(pokemon_id)
                continue
            if len(team) >= 6:
                break
            build = self._strategy_candidate_record(record)
            preferences = planned_forms.get(pokemon_id, {})
            if isinstance(preferences, dict):
                if preferences.get("gender"):
                    build["Gender"] = preferences["gender"]
                if preferences.get("form"):
                    build["Form"] = preferences["form"]
            # No speculative Ability: use an explicitly stored one if available;
            # otherwise the planned build receives move-derived capabilities only.
            build["Ability"] = str(preferences.get("ability") or "") if isinstance(preferences, dict) else ""
            for index, slot in enumerate(planned_slots.get(pokemon_id, [])[:4], 1):
                if isinstance(slot, dict):
                    build[f"Move{index}"] = str(slot.get("move_name") or "")
            team.append(build)
            results.append(recognize_pokemon_capabilities(build, lookup))
            included_ids.append(pokemon_id)
        viability = evaluate_strategy_viability(strategy_key, results, team_data=team)
        candidates = []
        for candidate in self._strategy_candidate_pokemon_data():
            record = self._strategy_catalog_record_for_name(str(candidate.get("Pokemon") or ""))
            if record and any(pid.split("~", 1)[0] == str(record.get("id") or "") for pid in planned_ids):
                continue
            if any(self.app_state._planned_pokemon_matches_owned_record(record, p)
                   for p in team if isinstance(p, dict)) if record else False:
                continue
            candidates.append(candidate)
        additions = (recommend_strategy_pokemon_additions(
            strategy_key, results, candidates, self.moves_data, self.learnsets_data,
            limit=None) if rank and len(team) < 6 else [])
        if rank:
            self._coverage_suggestions = {}
            if viability.viability == 'Strong' and strategy_key in {
                'defensive_attrition', 'status_control_punish', 'setup_offense'
            }:
                assessed = rank_with_team_coverage(
                    strategy_key, viability.viability, team, additions, candidates,
                    self.type_chart, self.moves_data, self.learnsets_data,
                )
                additions = [row.recommendation for row in assessed]
                self._coverage_suggestions = {
                    row.recommendation.pokemon_name.casefold(): row for row in assessed
                }
        excluded = max(0, len(planned_ids) - len(included_ids))
        return viability, additions, team, excluded

    def _show_strategy_build_options(
        self, event, strategy_key: str, *, from_dialog: bool = True,
        confirmation: str | None = None, page_index: int = 0,
    ) -> None:
        """Plan against selected Journey teammates, not live battle readiness."""
        del event
        if from_dialog:
            self.page.pop_dialog()
        viability, additions, planned_team, excluded = self._strategy_planned_snapshot(strategy_key)
        definition = get_strategy_definition(strategy_key)
        self._strategy_build_page = max(0, page_index)
        controls: list[ft.Control] = []
        if confirmation:
            controls.append(ft.Container(
                content=ft.Text(confirmation, color=SUCCESS, weight=ft.FontWeight.BOLD),
                padding=12, border=ft.Border.all(1, SUCCESS), border_radius=10))
        controls.extend([
            ft.Text("Planned Strategy Readiness: " + viability.viability,
                    size=17, weight=ft.FontWeight.BOLD,
                    color=self._strategy_viability_color(viability.viability)),
            ft.Text(viability.summary, size=14, color=TEXT_SECONDARY),
            ft.Text(f"Projected lineup: {len(planned_team)}/6 — "
                    + (", ".join(f"{self._strategy_member_display(p)} ({'My Team' if index < sum(1 for m in self.team_data if isinstance(m, dict) and m.get('Pokemon')) else 'Team Planner'})"
                                 for index, p in enumerate(planned_team)) or "none"),
                    size=12, color=TEXT_MUTED),
        ])
        controls.append(self._team_coverage_in_recommender(planned_team))
        if excluded:
            # Show the precise omitted selections, not just a mysterious count.
            credited_planned = set()
            for member in planned_team:
                for record in self.strategy_pokemon_catalog:
                    record_id = str(record.get("id") or "")
                    if record_id in self.app_state.my_journey_data.get("planned_pokemon_ids", []) and (
                        self.app_state._planned_pokemon_matches_owned_record(record, member)
                        or self._strategy_name_key(record.get("pokemon"))
                        == self._strategy_name_key(member.get("Pokemon"))
                    ):
                        credited_planned.add(record_id)
            omitted = [r for pokemon_id in self.app_state.my_journey_data.get("planned_pokemon_ids", [])
                       for r in self.strategy_pokemon_catalog
                       if str(r.get("id") or "") == pokemon_id and pokemon_id not in credited_planned]
            names = ", ".join(str(r.get("pokemon") or r.get("acquire_as") or r.get("id"))
                              for r in omitted)
            controls.append(ft.Text(
                f"Not counted (outside the six-member projection): {names or str(excluded) + ' selection(s)'}. "
                "My Team fills slots first, then Team Planner order; edit either list to change the projection.",
                size=12, color=WARNING))
        if viability.missing_required_roles:
            controls.append(ft.Text("Still needed: " + ", ".join(viability.missing_required_roles),
                                    color=WARNING, size=13))
        else:
            controls.append(ft.Text("All required planning roles are covered. "
                "You can strengthen the package or revise planned moves.",
                color=SUCCESS, size=13))
        # Existing members remain editable, but never masquerade as new additions.
        state = self.app_state.my_journey_data
        planned_ids = list(state.get("planned_pokemon_ids", []))
        if planned_ids:
            controls.append(ft.Text("Already in Team Planner — review planned moves",
                                    size=15, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY))
            for pokemon_id in planned_ids:
                record = next((r for r in self.strategy_pokemon_catalog
                               if str(r.get("id") or "") == pokemon_id.split("~", 1)[0]), None)
                if not record:
                    continue
                name = str(record.get("pokemon") or "")
                preferences = state.get("planned_pokemon_forms", {}).get(pokemon_id, {})
                label = self._strategy_member_display({
                    "Pokemon": name,
                    "Gender": preferences.get("gender", ""),
                    "Form": preferences.get("form", ""),
                })
                _, existing, free = self._strategy_planner_status(pokemon_id)
                controls.append(ft.Row(controls=[
                    ft.Text(f"{label}: {', '.join(existing) if existing else 'No moves planned'} "
                            f"({free} free)", expand=True, size=12, color=TEXT_SECONDARY),
                    ft.Button(content="Edit moves", on_click=lambda e, n=label, k=strategy_key, pid=pokemon_id:
                              self._show_strategy_pokemon_plan(e, k, n, planned_id=pid)),
                ], spacing=8))
        if len(planned_team) < 6:
            controls.append(ft.Text("Recommended new teammates", size=16,
                                    weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY))
            limit = 5
            max_page = max(0, (len(additions) - 1)//limit)
            page_index = min(max(0, page_index), max_page)
            for candidate in additions[page_index*limit:(page_index+1)*limit]:
                controls.append(self._build_strategy_recommendation_row(
                    candidate.summary, "Plan this Pokémon",
                    lambda e, name=candidate.pokemon_name, key=strategy_key:
                        self._show_strategy_pokemon_plan(e, key, name),
                    pokemon_name=candidate.pokemon_name,
                    recommendation_reason=self._strategy_recommendation_reason(candidate.pokemon_name)))
            if not additions:
                controls.append(ft.Text("No further qualifying teammate suggestions.",
                                        color=TEXT_MUTED))
            if max_page:
                controls.append(ft.Row(controls=[
                    ft.Button(content="Previous 5", disabled=page_index == 0,
                              on_click=lambda e, i=page_index-1: (
                                  self.page.pop_dialog(), self._show_strategy_build_options(
                                      None, strategy_key, from_dialog=False, page_index=i))),
                    ft.Text(f"Page {page_index + 1} of {max_page + 1}"),
                    ft.Button(content="Next 5", disabled=page_index >= max_page,
                              on_click=lambda e, i=page_index+1: (
                                  self.page.pop_dialog(), self._show_strategy_build_options(
                                      None, strategy_key, from_dialog=False, page_index=i))),
                ], spacing=10))
        else:
            controls.append(ft.Container(
                content=ft.Text(
                    "Your projected lineup is full (6/6). The Recommender counts active-party "
                    "Pokémon in My Team first, then available Team Planner choices. To free a "
                    "slot, move an active Pokémon into the Box using My Team, or remove a "
                    "planned Pokémon from Team Planner in My Journey. Boxing preserves the "
                    "Pokémon and its moves; Team Planner changes never affect My Team or Box.",
                    color=TEXT_SECONDARY, size=13),
                padding=12, bgcolor=SURFACE_RAISED,
                border=ft.Border.all(1, BORDER_DEFAULT), border_radius=10))
        self.page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text(f"Build toward {definition.label}",
                weight=ft.FontWeight.BOLD, font_family=FONT_FAMILY_HEADER,
                color=definition.color),
            content=ft.Container(content=ft.Column(controls=controls, spacing=12,
                scroll=ft.ScrollMode.AUTO), width=700, height=550),
            actions=[ft.Button(content="Back", on_click=self._return_to_strategy_recommender),
                     ft.Button(content="Close", on_click=lambda e: self.page.pop_dialog())],
            actions_alignment=ft.MainAxisAlignment.END))

    def _strategy_move_badge(self, move_name: str | None) -> ft.Control:
        name = str(move_name or "Unknown Move")
        move_type = str(self.move_lookup.get(name, {}).get("Type") or "")
        badge_src = self._type_badge_asset(move_type) if move_type else None
        return strategy_move_card(name, move_type, badge_src, width=174)

    def _strategy_base_stat_display(self, pokemon_name: str) -> ft.Control:
        match = re.search(r"\((Male|Female)\)$", pokemon_name, re.IGNORECASE)
        species = re.sub(r"\s*\((Male|Female)\)$", "", pokemon_name, flags=re.IGNORECASE)
        candidate = self._strategy_candidate_record(
            self._strategy_catalog_record_for_name(species) or {"pokemon": species})
        if match:
            candidate["Gender"] = match.group(1).title()
        profiles = base_stat_profiles(candidate)
        if not profiles:
            return ft.Text("Base stats unavailable for this form.", size=12, color=TEXT_MUTED)
        form_name, stats = profiles[0]
        entries = []
        for key, label in (("HP", "HP"), ("ATK", "Atk"), ("DEF", "Def"),
                           ("SPA", "SpA"), ("SPD", "SpD"), ("SPE", "Spe")):
            entries.append(ft.Container(col={"xs": 12, "sm": 6}, content=ft.Row(controls=[
                ft.Text(label, width=34, size=12, color=TEXT_SECONDARY),
                ft.ProgressBar(value=stats[key]/255, expand=True, height=7,
                               color=PRIMARY_BLUE, bgcolor=SURFACE),
                ft.Text(str(stats[key]), width=30, size=12, color=TEXT_PRIMARY,
                        text_align=ft.TextAlign.RIGHT)], spacing=8)))
        heading = f"Base stats · BST {sum(stats.values())}"
        if len(profiles) > 1:
            heading += f" · {form_name.replace('-', ' ').title()} (other forms vary)"
        return ft.Column(controls=[ft.Text(heading, size=12, color=TEXT_SECONDARY,
                                           weight=ft.FontWeight.BOLD),
                                   ft.ResponsiveRow(controls=entries, spacing=8, run_spacing=6)],
                         spacing=7, tight=True)

    def _strategy_recommender_type_badges(self, pokemon_name: str) -> ft.Control | None:
        """Use the Journey catalog's final-form typing in every strategy's candidate row."""
        species = re.sub(r"\s*\((?:Male|Female)\)$", "", pokemon_name,
                         flags=re.IGNORECASE).strip()
        record = self._strategy_catalog_record_for_name(species)
        if not record:
            return None
        forms = record.get("types")
        species_types = forms.get(species) if isinstance(forms, dict) else None
        if species_types is None and isinstance(forms, dict):
            # Sword's native regional species may have an unprefixed display
            # name while the Journey catalog keys the typing by full form.
            matches = [v for k, v in forms.items()
                       if str(k).casefold().endswith(" " + species.casefold())]
            if len(matches) == 1:
                species_types = matches[0]
        if not isinstance(species_types, list):
            return None
        types = [t for t in species_types if isinstance(t, str) and t.strip()]
        if not types:
            return None
        badges = [ft.Image(src=self._type_badge_asset(t), width=105, height=22,
                           fit=ft.BoxFit.CONTAIN, semantics_label=f"{t} type")
                  for t in types]
        return ft.GestureDetector(
            content=ft.Column(controls=badges, spacing=3,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                              tight=True),
            mouse_cursor=ft.MouseCursor.CLICK,
            on_tap=lambda e, selected=tuple(types): self._show_type_matchups(list(selected)),
        )

    def _strategy_recommendation_reason(self, pokemon_name: str) -> str:
        suggestion = getattr(self, '_coverage_suggestions', {}).get(pokemon_name.casefold())
        reason = suggestion.recommendation_reason if suggestion else 'Core Strategy'
        if suggestion and suggestion.coverage_focus:
            reason += f" ({suggestion.coverage_focus})"
        return 'Currently Recommended for: ' + reason

    def _build_strategy_recommendation_row(
        self, summary: str, button_text: str, on_click,
        *, pokemon_name: str | None = None, move_name: str | None = None,
        recommendation_reason: str | None = None,
    ) -> ft.Control:
        if pokemon_name:
            gender_match = re.search(r"\((Male|Female)\)$", pokemon_name, re.IGNORECASE)
            gender = gender_match.group(1).title() if gender_match else None
            species = re.sub(r"\s*\((Male|Female)\)$", "", pokemon_name, flags=re.IGNORECASE)
            src = self._pokemon_asset(species, gender=gender, use_texture=True)
            art = (ft.Image(src=src, width=110, height=118, fit=ft.BoxFit.CONTAIN)
                   if src else ft.Icon(ft.Icons.CATCHING_POKEMON, size=54, color=PRIMARY_BLUE))
            type_badges = self._strategy_recommender_type_badges(pokemon_name)
            visual = ft.Container(
                content=ft.Column(
                    controls=[art, *([type_badges] if type_badges else [])],
                    spacing=4, tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                width=124, alignment=ft.Alignment.CENTER, bgcolor=SURFACE,
            )
            heading = ft.Text(pokemon_name, weight=ft.FontWeight.BOLD, size=17, color=TEXT_PRIMARY)
        else:
            visual = ft.Container(content=self._strategy_move_badge(move_name), width=188,
                                  height=90, alignment=ft.Alignment.CENTER, bgcolor=SURFACE)
            heading = ft.Text("Recommended move", weight=ft.FontWeight.BOLD,
                              size=16, color=TEXT_PRIMARY)
        # An independent, bounded header prevents wrapping/expanding text
        # from disturbing the fixed-size artwork column.
        heading.expand = True
        title_controls: list[ft.Control] = [heading]
        if recommendation_reason and pokemon_name:
            title_controls.append(ft.Container(
                content=ft.Text(recommendation_reason, size=12,
                                color=TEXT_SECONDARY, text_align=ft.TextAlign.RIGHT),
                width=280,
            ))
        card_heading = ft.Row(controls=title_controls,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER)
        details = ft.Column(controls=[
            ft.Text(summary, size=13, color=TEXT_SECONDARY),
            *([self._strategy_base_stat_display(pokemon_name)] if pokemon_name else []),
            ft.Button(content=button_text, icon=ft.Icons.ADD_ROUNDED,
                      bgcolor=PRIMARY_BLUE, color="#FFFFFF", icon_color="#FFFFFF", on_click=on_click),
        ], spacing=8, tight=True, expand=True)
        return ft.Container(
            content=ft.Column(controls=[
                card_heading,
                ft.Row(controls=[visual, details], spacing=14,
                       vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ], spacing=8),
            padding=12, bgcolor=SURFACE_RAISED,
            border=ft.Border.all(1, BORDER_DEFAULT), border_radius=10,
        )

    def _return_to_strategy_recommender(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        del event
        self.page.pop_dialog()
        self._show_strategy_recommender()

    def _show_strategy_pokemon_plan(
        self,
        event: ft.Event[ft.Button] | None,
        strategy_key: str,
        pokemon_name: str,
        *,
        planned_id: str | None = None,
    ) -> None:
        """Edit one individual planned Pokémon, preserving its saved gender/form."""
        del event
        self.page.pop_dialog()
        record = self._strategy_catalog_record_for_name(pokemon_name)
        if record is None:
            self._show_strategy_build_options(None, strategy_key, from_dialog=False,
                confirmation="This Pokémon could not be found in the Journey catalog.")
            return
        pokemon = self._strategy_candidate_record(record)
        gender = re.search(r"\((Male|Female)\)$", pokemon_name, re.IGNORECASE)
        if gender and self._strategy_name_key(pokemon.get("Pokemon")) in {"meowstic", "indeedee"}:
            pokemon["Gender"] = gender.group(1).title()
        catalog_id = str(record.get("id") or "").strip()
        data = self.app_state.my_journey_data
        known_ids = list(data.get("planned_pokemon_ids", []))
        if planned_id is not None:
            if planned_id not in known_ids or planned_id.split("~", 1)[0] != catalog_id:
                self._show_strategy_build_options(None, strategy_key, from_dialog=False,
                    confirmation="That planned Pokémon is no longer available. Reopen the plan.")
                return
            pokemon_id = planned_id
        else:
            candidates = [item for item in known_ids if item.split("~", 1)[0] == catalog_id]
            requested_gender = gender.group(1).title() if gender else None
            if requested_gender:
                candidates = [item for item in candidates
                    if data.get("planned_pokemon_forms", {}).get(item, {}).get("gender") == requested_gender]
            pokemon_id = candidates[0] if candidates else catalog_id
        prefs = data.get("planned_pokemon_forms", {}).get(pokemon_id, {})
        if isinstance(prefs, dict):
            if prefs.get("gender"):
                pokemon["Gender"] = prefs["gender"]
            if prefs.get("form"):
                pokemon["Form"] = prefs["form"]
        pokemon_name = self._strategy_member_display(pokemon)
        original_slots = list(data.get("planned_moves", {}).get(pokemon_id, [None]*4))[:4]
        original_slots += [None] * (4-len(original_slots))
        existing = [str(slot.get("move_name") or "").strip() for slot in original_slots
                    if isinstance(slot, dict) and slot.get("move_name")]
        planned = pokemon_id in data.get("planned_pokemon_ids", [])
        recommended = recommend_strategy_moves_for_added_pokemon(
            strategy_key, recognize_team_capabilities(self.team_data, self.moves_data, game=self.app_state.game),
            pokemon, self.moves_data, self.learnsets_data)
        guidance = strategy_move_guidance(strategy_key, pokemon, self.moves_data, self.learnsets_data)
        notes = {name.casefold(): (purpose, method) for name, purpose, method in guidance}
        coverage = getattr(self, '_coverage_suggestions', {}).get(pokemon_name.casefold())
        coverage_moves = ([name for name, _, _ in coverage.coverage_moves]
                          if coverage and not planned else [])
        # First honor saved moves and a compact strategy package; then present
        # feasible offensive complements in the remaining slots.
        choices = list(dict.fromkeys([*existing, *recommended, *coverage_moves]))
        # Additional guidance moves are optional alternatives, not preselected.
        choices.extend(name for name, _, _ in guidance if name.casefold() not in {x.casefold() for x in choices})
        boxes: list[ft.Checkbox] = []
        initial_choices = {n.casefold() for n in existing}
        if not planned:
            starting = list(dict.fromkeys([*recommended[:2], *coverage_moves, *recommended[2:]]))[:4]
            initial_choices.update(n.casefold() for n in starting)
        count = ft.Text("", size=12, color=TEXT_SECONDARY)
        warning = ft.Text("", size=12, color=WARNING)
        def update_count():
            used = sum(box.value is True for box in boxes)
            count.value = f"{used} of 4 planned move slots selected. Uncheck a move to make room for another."
        # Preview the proposed saved move changes before committing them.
        coverage_host = ft.Container()
        def refresh_coverage():
            _, _, projected, _ = self._strategy_planned_snapshot(strategy_key,rank=False)
            replacements = [str(box.data) for box in boxes if box.value is True]
            if planned:
                for member in projected:
                    if self._strategy_name_key(member.get('Pokemon')) == self._strategy_name_key(pokemon.get('Pokemon')):
                        for n in range(1,5):
                            member[f'Move{n}'] = replacements[n-1] if n <= len(replacements) else ''
                        break
            elif len(projected) < 6:
                candidate = dict(pokemon)
                for n in range(1,5):
                    candidate[f'Move{n}'] = replacements[n-1] if n <= len(replacements) else ''
                projected.append(candidate)
            coverage_host.content = self._team_coverage_in_recommender(projected)
        def toggle_move(event):
            if sum(box.value is True for box in boxes) > 4:
                event.control.value = False
                warning.value = "Only four moves fit. Uncheck an existing move before choosing a replacement."
            else:
                warning.value = ""
            update_count()
            refresh_coverage()
            self.page.update()
        for move_name in coverage_moves:
            notes[move_name.casefold()] = (
                'Potential offensive coverage for gaps in your team',
                'See My Journey for acquisition details',
            )
        rows = []
        for move_name in choices:
            toggle = ft.Checkbox(value=move_name.casefold() in initial_choices,
                                 data=move_name, on_change=toggle_move)
            boxes.append(toggle)
            purpose, method = notes.get(move_name.casefold(),
                ("Currently planned" if toggle.value else "Suggested strategy alternative", "See Move Planner"))
            rows.append(ft.Row(controls=[toggle, self._strategy_move_badge(move_name),
                ft.Text(f"{purpose}. How to learn: {method}.", size=12,
                        color=TEXT_SECONDARY, expand=True, max_lines=None)],
                spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        rows_host = ft.Column(controls=rows,spacing=10,tight=True)
        valid_moves = supported_strategy_move_names(pokemon,self.learnsets_data,self.moves_data)
        picker = ft.Dropdown(label='Add any supported move',width=400,menu_height=280,
            options=[ft.DropdownOption(key=name,text=name) for name in valid_moves])
        def add_custom_move(event):
            name = str(picker.value or '')
            if not name or any(str(box.data).casefold() == name.casefold() for box in boxes):
                return
            if sum(box.value is True for box in boxes) >= 4:
                warning.value = 'Uncheck an existing move before adding another.'
                self.page.update()
                return
            toggle = ft.Checkbox(value=True,data=name,on_change=toggle_move)
            boxes.append(toggle)
            rows_host.controls.append(ft.Row(controls=[toggle,self._strategy_move_badge(name),
                ft.Text('Custom supported move · source tracked in My Journey',
                        size=12,color=TEXT_SECONDARY,expand=True)],spacing=10))
            warning.value = ''
            update_count()
            refresh_coverage()
            self.page.update()
        picker.on_select = add_custom_move
        update_count()
        refresh_coverage()
        definition = get_strategy_definition(strategy_key)
        self.page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Plan {pokemon_name}", weight=ft.FontWeight.BOLD,
                          font_family=FONT_FAMILY_HEADER, color=definition.color),
            content=ft.Container(width=620, height=450, content=ft.Column(controls=[
                ft.Text(("Already in Team Planner. Its current moves are checked below; "
                         "uncheck any to replace them. Changes affect the Journey plan, not equipped moves."
                         if planned else "Choose up to four planned moves. Suggested moves are optional."),
                        color=TEXT_SECONDARY),
                count, warning,
                ft.Text("Existing moves and strategy suggestions", size=14,
                        weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                rows_host,
                picker,
                coverage_host,
            ], spacing=10, scroll=ft.ScrollMode.AUTO)),
            actions=[
                ft.Button(content="Back to recommendations", on_click=lambda e: (
                    self.page.pop_dialog(), self._show_strategy_build_options(None, strategy_key, from_dialog=False))),
                ft.Button(content="Save move plan" if planned else "Add to My Journey",
                    disabled=False,
                    icon=ft.Icons.PLAYLIST_ADD_CHECK_ROUNDED, bgcolor=PRIMARY_BLUE,
                    color=TEXT_PRIMARY, icon_color=TEXT_PRIMARY,
                    on_click=lambda e: self._confirm_strategy_full_move_plan(
                        strategy_key, pokemon_id, pokemon, original_slots, boxes)),
            ], actions_alignment=ft.MainAxisAlignment.END))

    def _confirm_strategy_full_move_plan(self, strategy_key, pokemon_id, pokemon,
                                         original_slots, boxes):
        selected = [str(box.data) for box in boxes if box.value is True]
        if len(selected) > 4:
            self._show_strategy_message("Choose at most four moves before saving.")
            return
        previous_by_name = {str(slot.get("move_name") or "").casefold(): slot
                            for slot in original_slots if isinstance(slot, dict)}
        slots = []
        for name in selected:
            old = previous_by_name.get(name.casefold())
            slots.append(dict(old) if old else {
                "move_name": name, "source_item_id": self._strategy_move_source_id(pokemon, name)})
        slots += [None] * (4 - len(slots))
        self.page.pop_dialog()
        self.page.run_task(self._save_strategy_full_move_plan,
                           strategy_key, pokemon_id, original_slots, slots)

    async def _save_strategy_full_move_plan(self, strategy_key, pokemon_id, original_slots, slots):
        try:
            saved = await self.app_state.replace_strategy_plan_moves(
                pokemon_id=pokemon_id, expected_slots=original_slots, slots=slots)
        except (RuntimeError, ValueError) as error:
            self._show_strategy_build_options(None, strategy_key, from_dialog=False,
                confirmation=f"Move plan not saved: {error}")
            return
        if not saved:
            self._show_strategy_build_options(None, strategy_key, from_dialog=False,
                confirmation="Move plan could not be saved; your previous choices are unchanged.")
            return
        if self.on_journey_updated:
            self.on_journey_updated()
        self._show_strategy_build_options(None, strategy_key, from_dialog=False,
            confirmation="Move plan saved in My Journey. You can continue building this strategy.")

    def _show_strategy_move_plan(
        self,
        event: ft.Event[ft.Button],
        strategy_key: str,
        recommendation,
    ) -> None:
        """Confirm one recommended move change before writing it to Move Planner."""
        del event
        catalog_record = self._strategy_catalog_record_for_name(
            recommendation.pokemon_name
        )
        if catalog_record is None:
            self._show_strategy_message(
                "That Pokémon could not be matched to the current Team Planner catalog."
            )
            return
        pokemon = next(
            (
                row for row in self.team_data
                if isinstance(row, dict)
                and self._strategy_name_key(row.get("Pokemon"))
                == self._strategy_name_key(recommendation.pokemon_name)
            ),
            self._strategy_candidate_record(catalog_record),
        )
        plan_id = str(catalog_record.get("id") or "")
        planned, existing, free = self._strategy_planner_status(plan_id)
        already = str(recommendation.move_name or "").casefold() in {name.casefold() for name in existing}
        if planned:
            self._show_strategy_pokemon_plan(None, strategy_key, recommendation.pokemon_name)
            return
        self.page.pop_dialog()
        block = already or free == 0
        replacement_note = (
            f" It is intended to replace {recommendation.replace_move_name} on the live build."
            if recommendation.replace_move_name
            else ""
        )
        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(
                    f"Plan {recommendation.move_name}",
                    weight=ft.FontWeight.BOLD,
                    font_family=FONT_FAMILY_HEADER,
                    color=get_strategy_definition(strategy_key).color,
                ),
                content=ft.Text(
                    (
                        f"Add {recommendation.move_name} to "
                        f"{recommendation.pokemon_name}'s Move Planner row."
                        f"{replacement_note} This does not change the currently "
                        "equipped move in My Team."
                        + (" This move is already planned; no duplicate is needed." if already else
                           " All four move slots are occupied. Review My Journey before adding it." if free == 0 else
                           " This Pokémon is already in Team Planner; its other moves are preserved." if planned else "")
                    ),
                    color=TEXT_SECONDARY,
                ),
                actions=[
                    ft.Button(
                        content="Cancel",
                        on_click=lambda e: self.page.pop_dialog(),
                    ),
                    ft.Button(
                        content="Already planned" if already else "Move Planner full" if free == 0 else "Add to My Journey",
                        disabled=block,
                        icon=ft.Icons.PLAYLIST_ADD_CHECK_ROUNDED,
                        bgcolor=PRIMARY_BLUE,
                        color=TEXT_PRIMARY,
                        icon_color=TEXT_PRIMARY,
                        on_click=lambda e, record=catalog_record, mon=pokemon, rec=recommendation, key=strategy_key: self._confirm_strategy_move_plan(
                            e, key, record, mon, rec
                        ),
                    ),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    def _confirm_strategy_move_plan(
        self,
        event: ft.Event[ft.Button],
        strategy_key: str,
        catalog_record: dict,
        pokemon: dict,
        recommendation,
    ) -> None:
        del event
        move_name = str(recommendation.move_name or "").strip()
        pokemon_id = str(catalog_record.get("id") or "").strip()
        moves = [{
            "move_name": move_name,
            "source_item_id": self._strategy_move_source_id(pokemon, move_name),
        }]
        issue = self._strategy_plan_preflight(pokemon_id, [move_name])
        if issue:
            self._show_strategy_message(issue)
            return
        self.page.pop_dialog()
        self.page.run_task(
            self._save_strategy_journey_plan,
            strategy_key,
            pokemon_id,
            moves,
        )

    async def _save_strategy_journey_plan(
        self,
        strategy_key: str,
        pokemon_id: str,
        moves: list[dict[str, str | None]],
    ) -> None:
        """Persist a confirmed strategy recommendation to My Journey."""
        previous_planned, previous_moves, _ = self._strategy_planner_status(pokemon_id)
        old_names = {name.casefold() for name in previous_moves}
        new_names = {str(m.get("move_name") or "").strip().casefold() for m in moves} - old_names
        if previous_planned and not new_names:
            self._show_strategy_message("Already planned in My Journey; nothing new to add.")
            return
        try:
            saved = await self.app_state.add_strategy_plan_to_journey(
                pokemon_id=pokemon_id,
                moves=moves,
            )
        except (RuntimeError, ValueError) as error:
            self._show_strategy_message(
                f"The recommendation could not be added to My Journey: {error}"
            )
            return
        if not saved:
            self._show_strategy_message(
                "The recommendation could not be added to My Journey."
            )
            return
        if self.on_journey_updated is not None:
            self.on_journey_updated()
        definition = get_strategy_definition(strategy_key)
        self._show_strategy_message(
            (f"Added {len(new_names)} missing move(s) for {definition.label}; existing plans preserved."
             if previous_planned else f"Added to My Journey for {definition.label}.")
        )

    def _show_strategy_message(self, message: str) -> None:
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message),
            )
        )

    def refresh_team_data(
        self,
        team_data: list[dict],
    ) -> None:
        """Refresh recommendation results after the shared team is saved."""
        self.team_data = team_data
        self._refresh_results()
    @staticmethod
    def _team_strategy_options() -> list[ft.DropdownOption]:
        """Build color-coded Team Strategy options."""
        return [
            ft.DropdownOption(
                key=strategy,
                text=label,
                content=ft.Text(
                    label,
                    color=strategy_color(strategy),
                    weight=ft.FontWeight.BOLD,
                ),
            )
            for strategy, label in TEAM_STRATEGY_LABELS.items()
        ]

    def _apply_team_strategy_style(self, strategy: str) -> None:
        """Apply the shared strategy identity to the selector and explainer."""
        self.team_strategy_dropdown.value = strategy
        self.team_strategy_dropdown.text_style = ft.TextStyle(
            color=strategy_color(strategy),
            weight=ft.FontWeight.BOLD,
        )
        self.strategy_description_text.value = strategy_compact_description(strategy)

    def refresh_team_strategy(
        self,
        strategy: str | None = None,
    ) -> None:
        """Refresh the active strategy and recommendation results."""
        active_strategy = strategy or self.app_state.team_strategy
        self._apply_team_strategy_style(active_strategy)
        self.strategy_status.visible = False
        self.strategy_status.value = ""
        if hasattr(self, "results_host"):
            self._refresh_results()
        try:
            self.team_strategy_dropdown.update()
        except RuntimeError:
            pass

    def _handle_team_strategy_change(
        self,
        event: ft.Event[ft.Dropdown],
    ) -> None:
        """Persist a strategy selected from Battle Settings."""
        strategy = str(
            event.control.value or "strongest_matchup"
        )
        self._apply_team_strategy_style(strategy)
        self.team_strategy_dropdown.disabled = True
        self.strategy_status.visible = False
        self.page.update()
        self.page.run_task(
            self._persist_team_strategy,
            strategy,
        )

    async def _persist_team_strategy(
        self,
        strategy: str,
    ) -> None:
        """Save the strategy, then refresh all visible strategy surfaces."""
        previous_strategy = self.app_state.team_strategy
        if previous_strategy == "weather_control" and strategy != "weather_control":
            self._reset_current_weather()
        try:
            save_succeeded = await self.app_state.save_team_strategy(
                strategy
            )
        except (RuntimeError, ValueError) as error:
            self.team_strategy_dropdown.disabled = False
            self._apply_team_strategy_style(previous_strategy)
            self.strategy_status.value = (
                f"Team Strategy could not be saved: {error}"
            )
            self.strategy_status.color = "#F87171"
            self.strategy_status.visible = True
            self.page.update()
            return

        if not save_succeeded:
            self.team_strategy_dropdown.disabled = False
            self._apply_team_strategy_style(previous_strategy)
            self.strategy_status.value = (
                "Team Strategy could not be saved."
            )
            self.strategy_status.color = "#F87171"
            self.strategy_status.visible = True
            self.page.update()
            return

        self.team_strategy_dropdown.disabled = False
        self.refresh_team_strategy(strategy)
        if self.on_strategy_updated:
            self.on_strategy_updated(strategy)
        self.page.update()

    def build(self) -> ft.Control:
        """Return the complete interactive Battle Compass view."""
        # Keep each dropdown in normal left-to-right direction; reversing an
        # entire Row also reverses the arrows and floating labels in Flet.
        self.team_strategy_dropdown.width = 215
        opponent_field = ft.Container(
            content=self.opponent_dropdown,
            col={"xs": 12, "md": 4},
            alignment=ft.Alignment.CENTER_LEFT,
        )
        strategy_field = ft.Container(
            content=ft.Row(
                controls=[self.team_strategy_dropdown, self.strategy_recommender_button],
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.START,
            ),
            col={"xs": 12, "md": 4},
            alignment=ft.Alignment.CENTER_LEFT,
        )
        explanation_field = ft.Container(
            content=ft.Column(
                controls=[self.strategy_description_text, self.strategy_status],
                spacing=5,
                tight=True,
            ),
            col={"xs": 12, "md": 4},
            alignment=ft.Alignment.CENTER_LEFT,
        )
        # On narrow/mobile builds the frequently used Opponent selector goes
        # last. Desktop puts it first, aligned with Your Starter above.
        narrow = float(self.page.width or 940) < 900
        settings_fields = (
            [strategy_field, explanation_field, opponent_field]
            if narrow else
            [opponent_field, strategy_field, explanation_field]
        )
        settings_card = ft.Container(
            content=ft.Column(
                controls=cast(
                    list[ft.Control],
                    [
                        ft.Text(
                            "Battle Settings",
                            size=TEXT_SIZE_FEATURED_TITLE,
                            weight=ft.FontWeight.BOLD,
                            font_family=FONT_FAMILY_HEADER,
                            color=TEXT_PRIMARY,
                        ),
                        ft.ResponsiveRow(
                            controls=cast(
                                list[ft.Control],
                                [
                                    self._build_starter_control(),
                                    self.trainer_dropdown,
                                    self.battle_dropdown,
                                ],
                            ),
                            columns=12,
                            spacing=14,
                            run_spacing=14,
                        ),
                        ft.ResponsiveRow(
                            controls=cast(list[ft.Control], settings_fields),
                            columns=12,
                            spacing=14,
                            run_spacing=12,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                    ],
                ),
                spacing=16,
            ),
            width=940,
            padding=20,
            bgcolor=SURFACE,
            border=ft.Border.all(
                1,
                BORDER_DEFAULT,
            ),
            border_radius=16,
        )
        preview_notice = ([ft.Text("Scarlet/Violet Battle Compass — development preview. "
                                  "Final UI validation is still in development.",
                                  color=TEXT_SECONDARY, size=13)]
                          if self.app_state.game in ("Scarlet", "Violet") else [])
        return ft.Column(
            controls=cast(
                list[ft.Control],
                [
                    *preview_notice,
                    settings_card,
                    self.results_host,
                ],
            ),
            spacing=24,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
    def _build_starter_control(self) -> ft.Control:
        """Build the starter dropdown with its Journey help popup."""
        help_popup = ft.PopupMenuButton(
            icon=ft.Icons.INFO_OUTLINE_ROUNDED,
            icon_color=PRIMARY_BLUE,
            tooltip="About changing your starter",
            bgcolor=SURFACE,
            menu_padding=6,
            size_constraints=ft.BoxConstraints(
                min_width=280,
                max_width=320,
            ),
            items=[
                ft.PopupMenuItem(
                    padding=0,
                    content=ft.Container(
                        content=ft.Column(
                            controls=cast(
                                list[ft.Control],
                                [
                                    ft.Text(
                                        "New Journey or Explore?",
                                        size=15,
                                        weight=ft.FontWeight.BOLD,
                                        color=TEXT_PRIMARY,
                                    ),
                                    ft.Text(
                                        (
                                            "Choose a different starter here "
                                            "when you want to begin a new "
                                            "Journey or temporarily Explore "
                                            "another starter path."
                                        ),
                                        size=13,
                                        color=TEXT_SECONDARY,
                                    ),
                                    ft.Text(
                                        (
                                            "Explore changes only the Battle "
                                            "Compass matchup filter. Starting "
                                            "a new Journey returns you to the "
                                            "Welcome screen and lets you reset "
                                            "the app for a new playthrough."
                                        ),
                                        size=13,
                                        color=TEXT_MUTED,
                                    ),
                                ],
                            ),
                            spacing=8,
                        ),
                        width=292,
                        padding=12,
                        bgcolor=SURFACE,
                        border_radius=10,
                    ),
                ),
            ],
        )
        return ft.Container(
            content=ft.Row(
                controls=cast(
                    list[ft.Control],
                    [
                        ft.Container(
                            content=self.starter_dropdown,
                            expand=True,
                        ),
                        help_popup,
                    ],
                ),
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            col={
                "xs": 12,
                "md": 4,
            },
        )
    @staticmethod
    def _dropdown_options(
        values: list[str],
    ) -> list[ft.DropdownOption]:
        return [
            ft.DropdownOption(
                key=value,
                text=value,
            )
            for value in values
        ]
    def _initialize_selections(self) -> None:
        """Restore saved selections, falling back when necessary."""
        self._refresh_starter_filter()
        trainer_names = self._trainer_names()
        if self.selected_trainer not in trainer_names:
            self._select_first_trainer()
        battle_names = self._battle_names()
        if self.selected_battle not in battle_names:
            legacy = next((self._battle_label(row) for row in self.filtered_opponents
                           if row.get("Trainer") == self.selected_trainer
                           and self.selected_battle == f"{row.get('Battle')} (Battle {row.get('BattleOrder')})"), None)
            if legacy is None:
                legacy = next((name for name in battle_names if name.startswith(self.selected_battle + " (Battle ")), None)
            if legacy:
                self.selected_battle = legacy
            else:
                self._select_first_battle()
        self._refresh_battle_opponents()
        opponent_names = [
            row["Pokemon"]
            for row in self.battle_opponents
            if row.get("Pokemon")
        ]
        if (
            self.selected_opponent_name
            not in opponent_names
        ):
            self._select_first_opponent()
        self._sync_dropdowns()
    def _refresh_starter_filter(self) -> None:
        self.filtered_opponents = [
            row
            for row in self.opponents
            if self._row_matches_starter(
                row,
                self.selected_starter,
            )
        ]
    @staticmethod
    def _row_matches_starter(
        row: dict,
        selected_starter: str,
    ) -> bool:
        player_starter = row.get("PlayerStarter")
        return (
            not player_starter
            or player_starter == selected_starter
        )
    def _trainer_names(self) -> list[str]:
        return sorted(
            {
                row["Trainer"]
                for row in self.filtered_opponents
                if row.get("Trainer")
            }
        )
    def _battle_label(self, row: dict) -> str:
        """Disambiguate repeated Paldean locations without changing engine records."""
        location = row.get("Battle") or ""
        if self.app_state.game not in ("Scarlet", "Violet"):
            return location
        orders = {r.get("BattleOrder") for r in self.filtered_opponents
                  if r.get("Trainer") == row.get("Trainer") and r.get("Battle") == location}
        if len(orders) > 1:
            order = row.get("BattleOrder")
            if location.endswith((" Gym", " Squad Base")):
                return location if order == min(orders) else f"{location} (PG)"
            return f"{location} (Battle {order})"
        return location

    def _battle_names(self) -> list[str]:
        trainer_rows = [
            row
            for row in self.filtered_opponents
            if row.get("Trainer")
            == self.selected_trainer
        ]
        battle_order_lookup: dict[str, int] = {}
        for row in trainer_rows:
            battle_name = self._battle_label(row)
            if not battle_name:
                continue
            battle_order = row.get(
                "BattleOrder",
                9999,
            )
            if not isinstance(
                battle_order,
                int,
            ):
                battle_order = 9999
            if battle_name not in battle_order_lookup:
                battle_order_lookup[
                    battle_name
                ] = battle_order
            else:
                battle_order_lookup[
                    battle_name
                ] = min(
                    battle_order_lookup[
                        battle_name
                    ],
                    battle_order,
                )
        return sorted(
            battle_order_lookup,
            key=lambda battle_name: (
                battle_order_lookup[
                    battle_name
                ],
                battle_name,
            ),
        )
    def _refresh_battle_opponents(self) -> None:
        matching_opponents = [
            row
            for row in self.filtered_opponents
            if (
                row.get("Trainer")
                == self.selected_trainer
                and self._battle_label(row)
                == self.selected_battle
            )
        ]
        def slot_sort_key(
            row: dict,
        ) -> int:
            slot = row.get("Slot")
            if isinstance(slot, int):
                return slot
            return 9999
        self.battle_opponents = sorted(
            matching_opponents,
            key=slot_sort_key,
        )
    def _select_first_trainer(self) -> None:
        trainers = self._trainer_names()
        if not trainers:
            raise RuntimeError(
                "No trainers are available "
                "for the selected starter."
            )
        if "Hop" in trainers:
            self.selected_trainer = "Hop"
        elif self.app_state.game in ("Scarlet", "Violet") and "Nemona" in trainers:
            self.selected_trainer = "Nemona"
        else:
            self.selected_trainer = trainers[0]
    def _select_first_battle(self) -> None:
        battles = self._battle_names()
        if not battles:
            raise RuntimeError(
                "No battles are available "
                "for the selected trainer."
            )
        if (
            self.selected_trainer == "Hop"
            and "Postwick" in battles
        ):
            self.selected_battle = "Postwick"
        else:
            self.selected_battle = battles[0]
    def _select_first_opponent(self) -> None:
        self._refresh_battle_opponents()
        if not self.battle_opponents:
            raise RuntimeError(
                "No opponents are available "
                "for the selected battle."
            )
        self.selected_opponent_name = (
            self.battle_opponents[0][
                "Pokemon"
            ]
        )
    def _sync_dropdowns(self) -> None:
        trainer_names = self._trainer_names()
        battle_names = self._battle_names()
        opponent_names = [
            row["Pokemon"]
            for row in self.battle_opponents
            if row.get("Pokemon")
        ]
        self.starter_dropdown.value = (
            self.selected_starter
        )
        self.trainer_dropdown.options = (
            self._dropdown_options(
                trainer_names
            )
        )
        self.trainer_dropdown.value = (
            self.selected_trainer
        )
        self.battle_dropdown.options = (
            self._dropdown_options(
                battle_names
            )
        )
        self.battle_dropdown.value = (
            self.selected_battle
        )
        self.opponent_dropdown.options = (
            self._dropdown_options(
                opponent_names
            )
        )
        self.opponent_dropdown.value = (
            self.selected_opponent_name
        )
    def _selected_opponent(self) -> dict:
        return next(
            row
            for row in self.battle_opponents
            if (
                row.get("Pokemon")
                == self.selected_opponent_name
            )
        )
    def _handle_starter_change(
        self,
        event: ft.Event[ft.Dropdown],
    ) -> None:
        """Handle a Battle Settings starter selection."""
        requested_starter = event.control.value
        if (
            requested_starter
            not in self.starter_options
        ):
            self._sync_dropdowns()
            self.page.update()
            return
        if (
            requested_starter
            == self.selected_starter
        ):
            return
        if (
            requested_starter
            == self.journey_starter
        ):
            self._apply_starter_selection(
                requested_starter
            )
            return
        self.pending_starter = (
            requested_starter
        )
        # Keep the visible dropdown on the currently active
        # selection until the player chooses an action.
        self.starter_dropdown.value = (
            self.selected_starter
        )
        self.page.update()
        self.page.show_dialog(
            self._build_starter_change_dialog(
                requested_starter
            )
        )
    def _build_starter_change_dialog(
        self,
        requested_starter: str,
    ) -> ft.AlertDialog:
        """Build the Explore / New Journey decision dialog."""
        return ft.AlertDialog(
            modal=True,
            title=ft.Text(
                "A second starter?",
                color=TEXT_PRIMARY,
                weight=ft.FontWeight.BOLD,
            ),
            content=ft.Column(
                controls=cast(
                    list[ft.Control],
                    [
                        ft.Text(
                            (
                                f"Wow, {requested_starter} too? "
                                "Are you exploring another path, "
                                "or thinking of beginning a new "
                                "Journey?"
                            ),
                            color=TEXT_SECONDARY,
                            size=15,
                        ),
                        ft.Text(
                            (
                                "Exploring changes only the Battle "
                                "Compass matchup filter. Your saved "
                                "Journey and team will stay exactly "
                                "as they are."
                            ),
                            color=TEXT_MUTED,
                            size=13,
                        ),
                        ft.Text(
                            (
                                "Starting a new Journey opens the "
                                "Welcome screen. Your current Journey "
                                "will remain safe unless you finish "
                                "onboarding and click Prepare My "
                                "Journey."
                            ),
                            color=TEXT_MUTED,
                            size=13,
                        ),
                    ],
                ),
                spacing=12,
                tight=True,
            ),
            actions=cast(
                list[ft.Control],
                [
                    ft.Button(
                        content="Cancel",
                        on_click=(
                            self._cancel_starter_change
                        ),
                    ),
                    ft.Button(
                        content="Just Exploring",
                        icon=ft.Icons.EXPLORE_OUTLINED,
                        on_click=(
                            self._explore_pending_starter
                        ),
                    ),
                    ft.Button(
                        content="Start a New Journey",
                        icon=ft.Icons.RESTART_ALT_ROUNDED,
                        bgcolor=PRIMARY_BLUE,
                        color=TEXT_PRIMARY,
                        icon_color=TEXT_PRIMARY,
                        on_click=(
                            self._start_new_journey
                        ),
                    ),
                ],
            ),
            actions_alignment=(
                ft.MainAxisAlignment.END
            ),
        )
    def _cancel_starter_change(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Cancel the pending starter change."""
        del event
        self.pending_starter = None
        self.page.pop_dialog()
        self._sync_dropdowns()
        self.page.update()
    def _explore_pending_starter(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Apply the alternate starter only to Battle Settings."""
        del event
        requested_starter = (
            self.pending_starter
        )
        self.pending_starter = None
        self.page.pop_dialog()
        if (
            requested_starter
            in self.starter_options
        ):
            self._apply_starter_selection(
                requested_starter
            )
            return
        self._sync_dropdowns()
        self.page.update()
    def _start_new_journey(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Open onboarding without changing persistent Journey data."""
        del event
        self.pending_starter = None
        self.page.pop_dialog()
        if self.on_start_new_journey is None:
            self._sync_dropdowns()
            self.page.update()
            return
        self.on_start_new_journey()
    def _apply_starter_selection(
        self,
        starter_name: str,
    ) -> None:
        """Apply a starter to the current Battle Compass session."""
        self.selected_starter = starter_name
        self._refresh_starter_filter()
        self._select_first_trainer()
        self._select_first_battle()
        self._select_first_opponent()
        self._reset_current_weather()
        self._sync_dropdowns()
        self._refresh_results()
        self.page.update()
    async def _save_selection(self) -> None:
        """Persist the active Battle Compass dropdown chain."""
        await (
            self.app_state
            .save_battle_compass_selection(
                trainer=self.selected_trainer,
                battle=self.selected_battle,
                opponent=(
                    self.selected_opponent_name
                ),
            )
        )
    async def _handle_trainer_change(
        self,
        event: ft.Event[ft.Dropdown],
    ) -> None:
        if event.control.value:
            self.selected_trainer = (
                event.control.value
            )
        self._select_first_battle()
        self._select_first_opponent()
        self._reset_current_weather()
        self._sync_dropdowns()
        self._refresh_results()
        await self._save_selection()
        self.page.update()
    async def _handle_battle_change(
        self,
        event: ft.Event[ft.Dropdown],
    ) -> None:
        if event.control.value:
            self.selected_battle = (
                event.control.value
            )
        self._select_first_opponent()
        self._reset_current_weather()
        self._sync_dropdowns()
        self._refresh_results()
        await self._save_selection()
        self.page.update()
    async def _handle_opponent_change(
        self,
        event: ft.Event[ft.Dropdown],
    ) -> None:
        if event.control.value:
            self.selected_opponent_name = (
                event.control.value
            )
        self._refresh_results()
        await self._save_selection()
        self.page.update()
    def _refresh_results(self) -> None:
        battle_key = (self.selected_trainer, self.selected_battle)
        if battle_key != self._weather_state_battle:
            self._reset_current_weather()
        if self.current_weather not in (None, "None") and self.current_weather not in self._available_team_weather():
            self.current_weather = None
        selected_foe = self._selected_opponent()
        self.tera_selection.sync(self.app_state.game, self.selected_trainer,
                                 self.selected_battle, self.team_data,
                                 battle_order=selected_foe.get("BattleOrder") if selected_foe else None)
        def calculate():
            return build_battle_compass_view_model(
                team_data=self.team_data, opponent=self._selected_opponent(),
                items=self.items, ability_rules=self.ability_rules,
                moves_data=self.moves_data, team_strategy=self.app_state.team_strategy,
                battle_roster=self.battle_opponents,
                current_weather=self.current_weather,
                game=self.app_state.game,
                terastallized_member_id=self.tera_selection.member_id,
            )
        # Rendering a recommendation must never mutate player-reported weather.
        # Browsing opponents or returning to Not specified is deterministic.
        view_model = calculate()
        if self.app_state.game in ("Scarlet", "Violet"):
            self.tera_selection.member_id = view_model.terastallized_member_id

        if view_model.recommendation is None:
            explanation = view_model.empty_state_message
            opponent = self._selected_opponent()
            types = set(get_effective_pokemon_types(view_model.opponent)) if self.app_state.game in ("Scarlet", "Violet") else {str(opponent.get(key) or "") for key in ("Type1", "Type2")}
            if "Ghost" in types and self.team_data:
                attacks = [str(member.get(f"Move{i}") or "")
                           for member in self.team_data for i in range(1, 5)]
                if attacks and all(move in {"", "Tackle", "Pound", "Scratch", "Growl"}
                                   for move in attacks):
                    explanation = (
                        "No damaging move on your current team can hit this Ghost-type "
                        "opponent. Normal-type attacks such as Tackle have no effect. "
                        "Teach or add a move that can hit Ghost types and save your team."
                    )
            if view_model.tera_opportunity_note is not None:
                explanation = " ".join(filter(None, (explanation, view_model.tera_opportunity_note.text)))
            empty = self._build_no_recommendation_state(explanation)
            if self.app_state.game in ("Scarlet", "Violet"):
                self.results_host.content = ft.Column([
                    self._build_opponent_card(view_model.opponent, show_threat=False),
                    empty, self._build_full_analysis(view_model),
                ], spacing=20)
            else:
                self.results_host.content = empty
            return
        self.results_host.content = self._build_results(view_model)
    @staticmethod
    def _build_no_recommendation_state(
        message: str | None,
    ) -> ft.Control:
        """Build a friendly empty state when no damaging move is available."""
        return ft.Container(
            content=ft.Column(
                controls=cast(
                    list[ft.Control],
                    [
                        ft.Icon(
                            ft.Icons.INFO_OUTLINE_ROUNDED,
                            size=34,
                            color=PRIMARY_BLUE,
                        ),
                        ft.Text(
                            "No Battle Recommendation Yet",
                            size=TEXT_SIZE_CARD_TITLE,
                            weight=ft.FontWeight.BOLD,
                            font_family=FONT_FAMILY_HEADER,
                            color=TEXT_PRIMARY,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Text(
                            (
                                message
                                or (
                                    "Add at least one damaging move to "
                                    "your team, save it, and return here."
                                )
                            ),
                            size=15,
                            color=TEXT_SECONDARY,
                            text_align=ft.TextAlign.CENTER,
                        ),
                    ],
                ),
                spacing=12,
                horizontal_alignment=(
                    ft.CrossAxisAlignment.CENTER
                ),
            ),
            width=940,
            padding=28,
            bgcolor=SURFACE,
            border=ft.Border.all(
                1,
                BORDER_DEFAULT,
            ),
            border_radius=16,
            alignment=ft.Alignment.CENTER,
        )
    def _weather_card_overlay(self, view_model: BattleCompassViewModel) -> tuple[str | None, float]:
        """Decorative only: never change weather calculations or another strategy's cards.

        Current Weather wins when explicitly selected; a recommended automatic
        setter overrides that with the weather it activates on entry. When the
        selector is unspecified, use the weather in the selected plan heading.
        """
        if view_model.team_strategy != "weather_control":
            return None, 0.0

        weather = self.current_weather if self.current_weather in {
            "Rain", "Sun", "Hail", "Snow", "Sandstorm"} else None
        if self.current_weather is None:
            plan = view_model.selected_strategy_plan
            heading = str(plan.sequence_heading or "") if plan else ""
            weather = next((name for name in ("Sandstorm", "Rain", "Hail", "Snow", "Sun")
                            if name in heading), None)

        recommended = view_model.recommendation
        if recommended is not None:
            weather = entry_weather(recommended.pokemon, context=BattleContext(self.app_state.game)) or weather

        files = {"Rain": ("rain.png", 0.34),
                 "Sun": ("harsh_sunlight.png", 0.29),
                 "Hail": ("hail.png", 0.38),
                 "Snow": ("hail.png", 0.38),
                 "Sandstorm": ("sandstorm.png", 0.21)}
        if weather not in files:
            return None, 0.0
        filename, opacity = files[weather]
        asset = ASSETS_DIR / "Weather Overlays" / filename
        if not asset.is_file():
            return None, 0.0
        return f"Weather Overlays/{filename}", opacity

    def _build_results(
        self,
        view_model: BattleCompassViewModel,
    ) -> ft.Control:
        recommendation = view_model.recommendation
        if recommendation is None:
            return self._build_no_recommendation_state(
                view_model.empty_state_message
            )

        opponent = view_model.opponent
        display_matchup_label = recommendation.matchup_label
        display_matchup_level = recommendation.matchup_level

        card_move = recommendation.best_move
        card_move_score = recommendation.best_move_score
        card_item_boosted = recommendation.item_boosted
        # A direct Weather Control fallback still uses the player-reported weather.
        # The strategy-neutral recommendation and Full Analysis remain unchanged.
        ability_weather_bonus: tuple[str, str, float, float] | None = None
        card_effectiveness_label = get_effectiveness_label(
            recommendation.best_move_type_multiplier,
            mode="offense",
        )
        card_effectiveness_color = self._effectiveness_color(
            recommendation.best_move_type_multiplier,
            mode="offense",
        )
        move_panel_label = "Best Move"
        score_label = "Move Score"
        score_text: str | None = None

        selected_plan = view_model.selected_strategy_plan
        action_type = ""
        plan_role = ""
        fit_explanation = ""
        tactical_fit = None
        show_move_score = True
        if selected_plan is not None:
            tactical_fit = selected_plan.fit
            fit_explanation = selected_plan.fit_explanation
            action_type = selected_plan.action_type
            plan_role = selected_plan.plan_role
            if view_model.team_strategy == 'weather_control' and not selected_plan.lead_move:
                ability = str(recommendation.pokemon.get('Ability') or 'Weather Ability')
                strategic_move = {'Move': f'{ability} (on entry)', 'Category': 'Status'}
                move_panel_label = 'Automatic Weather Ability'
            else:
                strategic_move = dict(self.move_lookup.get(selected_plan.lead_move, {}))
                strategic_move['Move'] = selected_plan.lead_move
                move_panel_label = 'Recommended Move'
            card_move = strategic_move
            show_move_score = (str(card_move.get("Category") or "") in {"Physical", "Special"}
                               and float(card_move.get("Power") or 0) > 0)
            card_item_boosted = False
            if show_move_score:
                if selected_plan.attack_move_score is not None:
                    card_move_score = selected_plan.attack_move_score
                elif card_move.get("Move") == recommendation.best_move.get("Move"):
                    card_move_score = recommendation.best_move_score
                    card_item_boosted = recommendation.item_boosted
                else:
                    # Never present a different move's score as this attack's.
                    show_move_score = False
                if selected_plan.attack_score_conditional:
                    if view_model.team_strategy == "weather_control":
                        weather_name = next((name for name in ("Rain", "Sun", "Sandstorm", "Hail", "Snow")
                                             if name in selected_plan.sequence_heading), "weather")
                        score_label = f"Conditional Move Score ({weather_name.lower()} active)"
                    elif view_model.team_strategy == "status_control_punish":
                        score_label = "Conditional Move Score (status active)"
                    elif view_model.team_strategy in {"poison_attrition", "poison_offensive_pressure"}:
                        score_label = "Conditional Move Score (poison active)"
                    else:
                        score_label = "Conditional Move Score (setup active)"
            card_effectiveness_label = action_type or "Strategic Action"
            card_effectiveness_color = strategy_color(view_model.team_strategy)

        # Show the actual weather-adjusted Move Score even on a direct fallback.
        # This is a display projection: do not alter the shared selection, ratios,
        # OHKO classifications, or raw Full Analysis with this presentation step.
        active_weather = None
        if view_model.team_strategy == "weather_control" and show_move_score:
            active_weather = self.current_weather if self.current_weather in {
                "Rain", "Sun", "Sandstorm", "Hail", "Snow"
            } else None
            if selected_plan is not None:
                for candidate_weather in ("Rain", "Sun", "Sandstorm", "Hail", "Snow"):
                    if candidate_weather in selected_plan.sequence_heading:
                        active_weather = candidate_weather
                        break
            # The candidate may override reported weather with its entry Ability.
            entry_weather_name = entry_weather(recommendation.pokemon, context=BattleContext(self.app_state.game))
            if entry_weather_name and active_weather:
                active_weather = entry_weather_name
            if active_weather and isinstance(card_move, dict):
                move_data = dict(self.move_lookup.get(str(card_move.get("Move") or ""), card_move))
                if move_data.get("Category") in {"Physical", "Special"}:
                    score = float(calculate_move_score(
                        recommendation.pokemon, opponent, move_data, self.items,
                        self.ability_rules, weather_override=active_weather))
                    # For direct fallbacks, raw scores cannot represent reported weather.
                    card_move_score = score
                    score_label = f"Conditional Move Score ({active_weather.lower()} active)"
                    multiplier = get_weather_ability_power_multiplier(
                        recommendation.pokemon, move_data, active_weather)
                    if multiplier > 1.0 and card_move_score > 0:
                        ability_weather_bonus = (
                            str(recommendation.pokemon.get("Ability")), active_weather,
                            card_move_score / multiplier, card_move_score)

        if show_move_score and isinstance(card_move, dict):
            # The catalog's type/category can differ from the active attack (Tera
            # Blast, Raging Bull, Revelation Dance, Galvanize, Weather Ball).
            source_move = dict(self.move_lookup.get(str(card_move.get("Move") or ""), card_move))
            card_move = resolve_scored_move(recommendation.pokemon, opponent, source_move, active_weather)

        # An Ability's damage modifier is part of the shared calculation in every
        # strategy, not just Weather Control. Surface the *same* modifier beside
        # the Move Score regardless of which strategy selected the attacker.
        # Speed-only and conditional battle-state Abilities do not earn damage badges.
        if show_move_score and isinstance(card_move, dict) and card_move.get("Category") in {"Physical", "Special"}:
            resolved_move = card_move
            direct_modifier = get_direct_ability_power_multiplier(recommendation.pokemon, resolved_move)
            weather_modifier = 1.0
            ability_weather_name = ""
            if view_model.team_strategy == "weather_control":
                if ability_weather_bonus is not None:
                    ability_weather_name = ability_weather_bonus[1]
                else:
                    ability_weather_name = next(
                        (name for name in ("Rain", "Sun", "Sandstorm", "Hail", "Snow")
                         if selected_plan is not None and name in selected_plan.sequence_heading),
                        self.current_weather if self.current_weather in {"Rain", "Sun", "Sandstorm", "Hail", "Snow"} else "",
                    )
                    entry_weather_name = entry_weather(recommendation.pokemon, context=BattleContext(self.app_state.game))
                    if entry_weather_name and ability_weather_name:
                        ability_weather_name = entry_weather_name
                if ability_weather_name:
                    weather_modifier = get_weather_ability_power_multiplier(
                        recommendation.pokemon, resolved_move, ability_weather_name)
            combined_ability_modifier = direct_modifier * weather_modifier
            if combined_ability_modifier > 1.000001 and card_move_score > 0:
                ability_weather_bonus = (
                    str(recommendation.pokemon.get("Ability") or "Ability"),
                    ability_weather_name if weather_modifier > 1.000001 else "",
                    card_move_score / combined_ability_modifier,
                    card_move_score,
                )

        # A strategy action badge describes the tactic, not type effectiveness.
        # Keep the attacking move's matchup indicator alongside it.
        strategic_effectiveness_label = None
        if selected_plan is not None and show_move_score:
            if card_move.get("Type"):
                multiplier = get_move_type_multiplier(card_move, get_effective_pokemon_types(opponent))
                strategic_effectiveness_label = get_effectiveness_label(multiplier, mode="offense")

        # The shared direct recommendation may have chosen a *different* best
        # move from the weather/strategy attack shown above. Its cached item
        # multiplier and baseline therefore cannot describe this card reliably.
        # Rebuild the multiplier using the currently displayed Pokémon, move,
        # and weather-resolved type, so boxing/unboxing and held-item edits do
        # not leave a stale or mismatched item tooltip behind.
        card_item_multiplier = 1.0
        card_item_base = card_move_score
        card_item_bonus = 0.0
        if show_move_score and isinstance(card_move, dict):
            if card_move.get("Category") in {"Physical", "Special"}:
                card_item_multiplier = move_item_score_multiplier(
                    recommendation.pokemon, opponent, card_move, self.items, self.ability_rules,
                    weather_override=active_weather)
                card_item_boosted = card_item_multiplier > 1.000001
                if card_item_boosted and card_move_score is not None:
                    card_item_base = card_move_score / card_item_multiplier
                    card_item_bonus = card_move_score - card_item_base
        else:
            card_item_boosted = False

        # Ordinary weather damage and a held-item multiplier are independent
        # modifiers. Attribute the existing score; never multiply it again.
        # Reuse the existing combined bonus icon/popup path for Rain + Mystic
        # Water (and the equivalent Sun + Fire-boosting item combinations).
        if (view_model.team_strategy == "weather_control"
                and show_move_score and card_move_score > 0
                and ability_weather_bonus is None):
            displayed_weather = (score_label.split("(", 1)[1].split(" active", 1)[0].title()
                                 if score_label.startswith("Conditional Move Score (")
                                 and " active" in score_label else "")
            displayed_type = str(card_move.get("Type") or "")
            if ((displayed_weather == "Rain" and displayed_type == "Water")
                    or (displayed_weather == "Sun" and displayed_type == "Fire")):
                weather_factor = 1.5
                ability_weather_bonus = (
                    displayed_weather, displayed_weather,
                    card_move_score / weather_factor, card_move_score,
                )

        weather_overlay_src, weather_overlay_opacity = self._weather_card_overlay(view_model)
        recommendation_card = RecommendationCard(
            weather_overlay_src=weather_overlay_src,
            weather_overlay_opacity=weather_overlay_opacity,
            pokemon_name=pokemon_display_name(recommendation.pokemon),
            gender_symbol=self._gender_symbol(
                recommendation.pokemon.get("Gender")
            ),
            artwork_src=self._pokemon_asset(
                recommendation.pokemon["Pokemon"],
                gender=recommendation.pokemon.get("Gender"),
                use_texture=True,
                held_item=recommendation.pokemon.get("Held Item"),
                nature=recommendation.pokemon.get("Nature"),
                form=recommendation.pokemon.get("Form"),
            ),
            type_badges=self._pokemon_type_badges(
                recommendation.pokemon
            ),
            best_move=card_move["Move"],
            best_move_type=str(
                card_move.get("Type") or "Unknown"
            ),
            best_move_type_badge_src=(
                self._type_badge_asset(card_move.get("Type"))
                if card_move.get("Type") else None
            ),
            effectiveness_label=card_effectiveness_label,
            effectiveness_color=card_effectiveness_color,
            strategic_effectiveness_label=strategic_effectiveness_label,
            move_score=card_move_score,
            item_boosted=card_item_boosted,
            held_item=recommendation.pokemon.get("Held Item"),
            item_multiplier=card_item_multiplier,
            base_move_score=card_item_base,
            item_bonus_amount=card_item_bonus,
            ability_weather_bonus=ability_weather_bonus,
            matchup_label=display_matchup_label,
            matchup_ratio=(None if recommendation.best_move.get("Category") == "Status"
                           and recommendation.best_move_score == 0 else recommendation.ratio),
            matchup_level=display_matchup_level,
            why_text=view_model.why_text,
            battle_notes=[
                (
                    note.icon,
                    note.text,
                    self._note_style(note.category),
                )
                for note in recommendation.battle_notes
            ],
            on_full_analysis_click=self._scroll_to_full_analysis,
            on_type_badge_click=self._show_type_matchups,
            on_move_type_badge_click=self._show_offensive_type_matchups,
            move_panel_label=move_panel_label,
            score_label=score_label,
            score_text=score_text,
            strategy_fit=tactical_fit if view_model.team_strategy != "strongest_matchup" else None,
            strategy_fit_explanation=fit_explanation,
            action_type=action_type,
            plan_role=plan_role,
            condition_detail=(selected_plan.condition_detail if selected_plan else ""),
            show_move_score=show_move_score,
            setup_followup_move=(selected_plan.setup_followup_move if selected_plan else None),
            setup_followup_type_badge_src=(self._type_badge_asset(selected_plan.setup_followup_type)
                if selected_plan and selected_plan.setup_followup_type else None),
            setup_followup_score=(selected_plan.setup_followup_score if selected_plan else None),
            setup_followup_base_score=(selected_plan.setup_followup_base_score if selected_plan else None),
            setup_followup_effectiveness=(get_effectiveness_label(
                selected_plan.setup_followup_effectiveness, mode="offense")
                if selected_plan and selected_plan.setup_followup_effectiveness is not None else None),
            setup_followup_likely_ohko=(selected_plan.setup_followup_likely_ohko if selected_plan else False),
        )

        threat_score = recommendation.incoming_worst_score
        threat_move_name = str(recommendation.worst_move["Move"])
        threat_category = str(
            recommendation.worst_move.get("Category", "Unknown")
        )
        threat_move_type = str(
            recommendation.worst_move.get("Type") or "Unknown"
        )
        threat_multiplier = recommendation.incoming_type_multiplier
        threat_score_label = "Incoming Worst Score"
        threat_move_label = "Worst Incoming Move"
        strategy_plan = view_model.selected_strategy_plan
        # Show the setup actor's threat only for an actual opening action.
        # A later payoff (screens/weather already assumed) and a direct
        # fallback must use the recommended attacker's ordinary raw matchup.
        # Keep the rule shared across strategies, not one exception per mode.
        followup_kinds = {"screen_followup_assumed", "weather_followup"}
        if (strategy_plan is not None
                and strategy_plan.opener_threat_move
                and strategy_plan.plan_kind not in followup_kinds
                and strategy_plan.plan_kind != "weather_entry_payoff"):
            threat_score = strategy_plan.opener_threat_score
            threat_move_name = strategy_plan.opener_threat_move
            threat_category = strategy_plan.opener_threat_category or "Unknown"
            threat_move_type = strategy_plan.opener_threat_type or "Unknown"
            threat_multiplier = strategy_plan.opener_threat_multiplier
            threat_score_label = "Opener Threat Score"
            threat_move_label = (f"Worst Response to {strategy_plan.lead_move}"
                                 if strategy_plan.lead_move else 'Worst Incoming Move on Entry')
        opponent_card = self._build_opponent_card(
            opponent, defender=recommendation.pokemon, threat_score=threat_score,
            threat_move_name=threat_move_name, threat_category=threat_category,
            threat_move_type=threat_move_type, threat_multiplier=threat_multiplier,
            threat_score_label=threat_score_label, threat_move_label=threat_move_label,
            weather_overlay_src=weather_overlay_src, weather_overlay_opacity=weather_overlay_opacity,
        )
        other_options = OtherStrongOptions(
            options=[
                self._build_strong_option(
                    matchup,
                    rank=index,
                )
                for index, matchup in enumerate(
                    view_model.other_options,
                    start=1,
                )
            ],
            on_type_badge_click=(
                self._show_type_matchups
            ),
            on_move_type_badge_click=(
                self._show_offensive_type_matchups
            ),
        )
        # FullAnalysis consumes display-only copies; species-based calculations
        # and the original member records retain their canonical Pokemon names.
        full_analysis = self._build_full_analysis(view_model)
        strategy_action_panel = self._build_strategy_action_panel(view_model)
        result_controls: list[ft.Control] = []
        if strategy_action_panel is not None:
            result_controls.append(strategy_action_panel)
        result_controls.extend(
            [
                ft.ResponsiveRow(
                        controls=[
                            ft.Container(
                                content=recommendation_card,
                                col={
                                    "xs": 12,
                                    "xl": 6,
                                },
                            ),
                            ft.Container(
                                content=opponent_card,
                                col={
                                    "xs": 12,
                                    "xl": 6,
                                },
                            ),
                        ],
                        columns=12,
                        spacing=20,
                        run_spacing=20,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                    ),
                other_options,
                full_analysis,
            ]
        )
        return ft.Column(
            controls=result_controls,
            spacing=28,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
    def _build_opponent_card(self, opponent, *, defender=None, show_threat=True,
                             threat_score=0.0, threat_move_name="—", threat_category="Unknown",
                             threat_move_type="Unknown", threat_multiplier=1.0,
                             threat_score_label="Incoming Worst Score", threat_move_label="Worst Incoming Move",
                             weather_overlay_src=None, weather_overlay_opacity=0.0):
        """Identity and moves remain inspectable even without a recommendation."""
        has_trainer = (
            self.selected_trainer.strip()
            != str(
                opponent.get("Pokemon")
                or ""
            ).strip()
        )
        opponent_moves: list[dict] = []
        for slot in range(1, 5):
            move_name = opponent.get(
                f"Move{slot}"
            )
            if (
                not isinstance(move_name, str)
                or not move_name
            ):
                continue
            move = dict(
                self.move_lookup.get(
                    move_name,
                    {},
                )
            )
            move["Move"] = move_name
            move["Type"] = opponent.get(
                f"Move{slot}Type"
            )
            move["Category"] = opponent.get(
                f"Move{slot}Category"
            )
            move["Power"] = opponent.get(
                f"Move{slot}Power"
            )
            move["Accuracy"] = opponent.get(
                f"Move{slot}Accuracy"
            )
            if self.app_state.game in ("Scarlet", "Violet"):
                from engine.calculations import resolve_move_for_matchup
                move = resolve_move_for_matchup(opponent, defender or {}, move)
            move["BadgeSrc"] = (
                self._type_badge_asset(
                    move.get("Type")
                )
            )
            opponent_moves.append(
                move
            )
        return OpponentCard(
            gen9=self.app_state.game in ("Scarlet", "Violet"),
            show_threat=show_threat,
            weather_overlay_src=weather_overlay_src,
            weather_overlay_opacity=weather_overlay_opacity,
            page=self.page,
            trainer_name=(
                self._display_trainer_name(
                    self.selected_trainer
                )
                if has_trainer
                else None
            ),
            trainer_artwork_src=(
                self._trainer_asset(
                    self.selected_trainer
                )
                if has_trainer
                else None
            ),
            pokemon_name=opponent["Pokemon"],
            artwork_src=self._pokemon_asset(
                opponent["Pokemon"],
                use_gmax=(
                    opponent_uses_gmax(
                        opponent
                    )
                ),
                use_texture=True,
                gender=opponent.get("Gender") if self.app_state.game in ("Scarlet", "Violet") else None,
                nature=opponent.get("Nature") if self.app_state.game in ("Scarlet", "Violet") else None,
                form=opponent.get("Form"),
                held_item=opponent.get(
                    "Held Item"
                ),
            ),
            level=opponent.get("Level"),
            type_badges=(
                self._pokemon_type_badges(
                    opponent
                )
            ),
            opponent_moves=opponent_moves,
            ability_name=opponent.get("Ability"),
            ability_descriptions=self.ability_descriptions,
            ability_rules=self.ability_rules,
            incoming_worst_score=threat_score,
            worst_incoming_move=threat_move_name,
            incoming_category=threat_category,
            incoming_move_type=threat_move_type,
            incoming_type_badge_src=(
                self._type_badge_asset(
                    threat_move_type
                )
            ),
            defensive_effectiveness_label=(
                get_effectiveness_label(
                    threat_multiplier,
                    mode="defense",
                )
            ),
            defensive_effectiveness_color=(
                self._effectiveness_color(
                    threat_multiplier,
                    mode="defense",
                )
            ),
            defensive_effectiveness_background=(
                self._effectiveness_background(
                    threat_multiplier,
                    mode="defense",
                )
            ),
            on_type_badge_click=(
                self._show_type_matchups
            ),
            on_move_type_badge_click=(
                self._show_offensive_type_matchups
            ),
            threat_score_label=threat_score_label,
            threat_move_label=threat_move_label,
        )
    def _build_full_analysis(self, view_model):
        gen9 = self.app_state.game in ("Scarlet", "Violet")
        return FullAnalysis(
            matchups=[replace(matchup, pokemon={**matchup.pokemon,
                      "Pokemon": pokemon_display_name(matchup.pokemon)})
                      for matchup in view_model.all_matchups],
            tera_members=self.team_data if gen9 else None,
            tera_member_id=self.tera_selection.member_id if gen9 else None,
            on_tera_change=self._handle_tera_change if gen9 else None,
        )

    def _handle_tera_change(self, member_id, checked):
        if checked and self.tera_selection.member_id != member_id:
            self.tera_selection.toggle(member_id, self.team_data)
        elif not checked and self.tera_selection.member_id == member_id:
            self.tera_selection.toggle(member_id, self.team_data)
        self._refresh_results()
        self.page.update()

    def _available_team_weather(self) -> list[str]:
        """Offer only weather the active team can establish, plus clear/unknown."""
        context = BattleContext(self.app_state.game)
        cold = "Snow" if context.mechanics_family == "sv" else "Hail"
        moves = {"Rain Dance": "Rain", "Sunny Day": "Sun",
                 "Snowscape" if cold == "Snow" else "Hail": cold,
                 "Sandstorm": "Sandstorm"}
        found = set()
        for member in self.team_data:
            weather = entry_weather(member, context=context)
            if weather:
                found.add(weather)
            for slot in range(1, 5):
                name = member.get(f"Move{slot}")
                if name in moves:
                    found.add(moves[name])
        return [weather for weather in ("Rain", "Sun", cold, "Sandstorm") if weather in found]

    def _build_current_weather_dropdown(self) -> ft.Control:
        options = [ft.DropdownOption(key="", text="Not specified"),
                   ft.DropdownOption(key="None", text="No weather")]
        options.extend(ft.DropdownOption(key=w, text=w)
                       for w in self._available_team_weather())
        return ft.Dropdown(
            label="Current Weather", width=185, dense=True,
            value=self.current_weather or "", options=options,
            on_select=self._handle_current_weather_change,
        )

    def _handle_current_weather_change(self, event: ft.Event[ft.Dropdown]) -> None:
        chosen = str(event.control.value or "")
        self.current_weather = chosen or None
        self._refresh_results()
        self.page.update()

    def _reset_current_weather(self) -> None:
        self.current_weather = None
        self._weather_state_battle = (self.selected_trainer, self.selected_battle)

    def _build_strategy_action_panel(
        self,
        view_model: BattleCompassViewModel,
    ) -> ft.Control | None:
        """Show the selected strategy plan, readiness, or tactical fallback."""

        if view_model.team_strategy == "strongest_matchup":
            return None

        if view_model.team_strategy not in {"poison_attrition", "poison_offensive_pressure", "screen_control", "status_control_punish", "setup_offense", "defensive_attrition", "weather_control"}:
            readiness = evaluate_strategy_viability(
                view_model.team_strategy,
                recognize_team_capabilities(self.team_data, self.moves_data, game=self.app_state.game),
                team_data=self.team_data,
            )
            readiness_color = self._strategy_viability_color(readiness.viability)
            details: list[ft.Control] = [
                ft.Text(
                    strategy_label(view_model.team_strategy) + " Readiness",
                    size=TEXT_SIZE_CARD_TITLE,
                    weight=ft.FontWeight.BOLD,
                    font_family=FONT_FAMILY_HEADER,
                    color=TEXT_PRIMARY,
                ),
                ft.Text(
                    readiness.viability,
                    size=19,
                    weight=ft.FontWeight.BOLD,
                    color=readiness_color,
                ),
                ft.Text(
                    readiness.summary,
                    size=14,
                    color=TEXT_SECONDARY,
                ),
            ]
            if readiness.contributing_pokemon:
                details.append(
                    ft.Text(
                        "Current contributors: " + ", ".join(readiness.contributing_pokemon),
                        size=12,
                        color=TEXT_MUTED,
                    )
                )
            details.append(
                ft.Text(
                    (view_model.strategy_fallback_reason
                     or ("Live strategy guidance is conditional; confirm screen duration "
                         "and the actual field state during play."
                         if view_model.team_strategy in {"screen_control", "status_control_punish"}
                         else "This strategy's live tactical branch is not yet specialized.")),
                    size=12,
                    color=TEXT_MUTED,
                )
            )
            return ft.Container(
                content=ft.Column(controls=details, spacing=8),
                width=940,
                padding=16,
                bgcolor=SURFACE_RAISED,
                border=ft.Border.all(1, strategy_color(view_model.team_strategy)),
                border_radius=14,
            )

        plan = view_model.selected_strategy_plan
        if plan is not None:
            action = plan.sequence_heading or plan.action
            detail = plan.action_detail
            if view_model.team_strategy in {"screen_control", "status_control_punish", "setup_offense", "defensive_attrition", "weather_control"}:
                footer = " ".join(part for part in (
                    plan.state_assumption if plan.plan_kind == "screen_followup_assumed" else None,
                    plan.fallback_if_assumption_fails,
                    "Full Analysis remains strategy-neutral for direct comparisons.",
                ) if part)
            else:
                footer = (
                    "Full Analysis remains strategy-neutral so you can still compare direct options."
                )
        else:
            action = "Direct fallback recommended"
            detail = (
                view_model.strategy_fallback_reason
                or "No safe strategy opening is available for this matchup."
            )
            footer = (
                "Screen Control remains selected; use the direct recommendation until a safe "
                "screen sequence is available."
                if view_model.team_strategy == "screen_control" else
                "The selected strategy remains active for other matchups."
                if view_model.team_strategy in {"poison_attrition", "poison_offensive_pressure"} else
                "The selected strategy is still active; Battle Compass is deviating "
                "because the modeled matchup does not support a safe strategic opener."
            )

        return ft.Container(
            content=ft.Column(
                controls=[
                    # ResponsiveRow uses the space available to this panel rather
                    # than page.width captured at view-model construction time.
                    # On narrow windows the dropdown occupies its own line.
                    (ft.ResponsiveRow(
                        controls=[
                            ft.Container(
                                content=ft.Text(
                                    TEAM_STRATEGY_LABELS.get(view_model.team_strategy, "Team Strategy") + " Plan",
                                    size=TEXT_SIZE_CARD_TITLE,
                                    weight=ft.FontWeight.BOLD,
                                    font_family=FONT_FAMILY_HEADER,
                                    color=TEXT_PRIMARY,
                                ),
                                col={"xs": 12, "lg": 8},
                            ),
                            ft.Container(
                                content=self._build_current_weather_dropdown(),
                                col={"xs": 12, "lg": 4},
                                alignment=ft.Alignment(1, 0),
                            ),
                        ],
                        spacing=10,
                        run_spacing=10,
                    ) if view_model.team_strategy == "weather_control"
                    else ft.Text(
                        TEAM_STRATEGY_LABELS.get(view_model.team_strategy, "Team Strategy") + " Plan",
                        size=TEXT_SIZE_CARD_TITLE,
                        weight=ft.FontWeight.BOLD,
                        font_family=FONT_FAMILY_HEADER,
                        color=TEXT_PRIMARY,
                    )),
                    ft.Text(
                        action,
                        size=19,
                        weight=ft.FontWeight.BOLD,
                        color=strategy_color(view_model.team_strategy),
                    ),
                    (ft.Text(
                        spans=[
                            ft.TextSpan(detail.split("**", 2)[1],
                                        style=ft.TextStyle(weight=ft.FontWeight.BOLD)),
                            ft.TextSpan(detail.split("**", 2)[2]),
                        ],
                        size=14,
                        color=TEXT_SECONDARY,
                    ) if (view_model.team_strategy == "weather_control"
                          and detail.startswith("**Weather opportunity:")
                          and detail.count("**") >= 2)
                     else ft.Text(detail, size=14, color=TEXT_SECONDARY)),
                    *([ft.Text(plan.payoff_comparison, size=16, weight=ft.FontWeight.BOLD,
                               color=TEXT_PRIMARY),
                       ft.Text(plan.payoff_risk, size=14, color=TEXT_SECONDARY)]
                      if plan and plan.payoff_comparison else []),
                    ft.Text(
                        footer,
                        size=12,
                        color=TEXT_MUTED,
                    ),
                ],
                spacing=8,
            ),
            width=940,
            padding=16,
            bgcolor=SURFACE_RAISED,
            border=ft.Border.all(1, strategy_color(view_model.team_strategy)),
            border_radius=14,
        )
    def _show_type_matchups(
        self,
        pokemon_types: list[str],
    ) -> None:
        """Show the Pokémon's combined defensive type matchups."""
        show_type_matchup_dialog(
            page=self.page,
            pokemon_types=pokemon_types,
            type_chart=self.type_chart,
            gen9=self.app_state.game in ("Scarlet", "Violet"),
        )
    def _show_offensive_type_matchups(
        self,
        move_type: str,
    ) -> None:
        """Show offensive single-type matchup information."""
        show_type_matchup_dialog(
            page=self.page,
            pokemon_type=move_type,
            type_chart=self.type_chart,
            mode="offensive",
            gen9=self.app_state.game in ("Scarlet", "Violet"),
        )
    async def _scroll_to_full_analysis(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Scroll smoothly to the Full Analysis section."""
        del event
        scroll = self.on_scroll_to or self.page.scroll_to
        await scroll(
            scroll_key=FULL_ANALYSIS_SCROLL_KEY,
            duration=600,
            curve=ft.AnimationCurve.EASE_IN_OUT,
        )
    def _build_strong_option(
        self,
        matchup: MatchupViewModel,
        *,
        rank: int,
    ) -> StrongOptionData:
        pokemon = matchup.pokemon
        return StrongOptionData(
            rank=rank,
            pokemon_name=pokemon_display_name(pokemon),
            sprite_src=self._pokemon_asset(
                pokemon["Pokemon"],
                gender=pokemon.get("Gender"),
                use_texture=False,
                held_item=pokemon.get(
                    "Held Item"
                ),
                            nature=pokemon.get(
                    "Nature"
                ),
                form=pokemon.get("Form"),
            ),
            type_badges=(
                self._pokemon_type_badges(
                    pokemon
                )
            ),
            matchup_label=(
                matchup.matchup_label
            ),
            matchup_ratio=matchup.ratio,
            best_move=(
                matchup.best_move["Move"]
            ),
            best_move_type=str(
                matchup.best_move.get("Type")
                or "Unknown"
            ),
            best_move_type_badge_src=(
                self._type_badge_asset(
                    matchup.best_move.get(
                        "Type"
                    )
                )
            ),
            effectiveness_label=(
                get_effectiveness_label(
                    matchup.best_move_type_multiplier,
                    mode="offense",
                )
            ),
            effectiveness_color=(
                self._effectiveness_color(
                    matchup.best_move_type_multiplier,
                    mode="offense",
                )
            ),
            notes=[
                StrongOptionNote(
                    icon=note.icon,
                    text=note.text,
                    category=self._note_style(
                        note.category
                    ),
                )
                for note
                in matchup.battle_notes
            ],
        )
    def _pokemon_type_badges(
        self,
        pokemon: dict,
    ) -> list[tuple[str, str]]:
        types = get_effective_pokemon_types(
            pokemon
        )
        return [
            (
                pokemon_type,
                self._type_badge_asset(
                    pokemon_type, tera=bool(get_active_tera_type(pokemon))
                ),
            )
            for pokemon_type in types
            if (
                isinstance(
                    pokemon_type,
                    str,
                )
                and pokemon_type
            )
        ]
    def _pokemon_asset(
        self,
        pokemon_name: str,
        *,
        gender: str | None = None,
        use_gmax: bool = False,
        use_texture: bool,
        held_item: object = None,
        nature: object = None,
        form: str | None = None,
    ) -> str:
        if self.app_state.game in ("Scarlet", "Violet"):
            from ui.gen9_battle_art import resolve_artwork
            from ui.constants import SPRITE_DIR
            asset_path = resolve_artwork(pokemon_name, gender=gender, nature=nature, held_item=held_item, form=form,
                                         gen9_root=ASSETS_DIR / "raw/pokesprite/pokemon-gen9", gen8_root=SPRITE_DIR, exists=asset_exists)
            return self._asset_src(asset_path) if asset_path else ""
        asset_path = get_sprite_path(
            pokemon_name,
            gender=gender,
            use_gmax=use_gmax,
            use_texture=use_texture,
            held_item=held_item,
                    nature=nature,
        )
        if asset_path is None:
            # A missing form-specific asset must never prevent a Journey from
            # reopening. Nor should we show another form's artwork instead.
            # UI component contracts require a string source, so an empty
            # source intentionally renders no artwork rather than the wrong form.
            return ""
        return self._asset_src(
            asset_path
        )
    def _trainer_asset(
        self,
        trainer_name: str,
    ) -> str:
        """Return the trainer texture for the selected opponent."""
        normalized_name = trainer_name.strip()
        if normalized_name.startswith("BT "):
            filename = "bt-texture.png"
        elif normalized_name == "HT Sebastian":
            filename = "ht-sebastian-texture.png"
        elif normalized_name in {
            "HT Aria",
            "HT Camilla",
        }:
            filename = (
                "ht-aria-camilla-texture.png"
            )
        else:
            trainer_slug = (
                normalized_name
                .lower()
                .replace(" ", "-")
            )
            filename = (
                f"{trainer_slug}-texture.png"
            )
        if self.app_state.game in ("Scarlet", "Violet"):
            from ui.gen9_battle_art import trainer_art_candidates
            for filename in trainer_art_candidates(normalized_name, self.app_state.game):
                for directory in (ASSETS_DIR / "raw/pokesprite/pokemon-gen9", ASSETS_DIR / "raw/pokesprite/pokemon-gen9/regular"):
                    candidate = directory / filename
                    if asset_exists(candidate):
                        return self._asset_src(candidate)
            return ""
        trainer_path = (
            TRAINER_TEXTURE_DIR
            / filename
        )
        if not asset_exists(trainer_path):
            # Optional trainer art must not crash the entire battle UI.
            # Keep the trainer's name visible without substituting wrong art.
            return ""
        return self._asset_src(
            trainer_path
        )
    @staticmethod
    def _display_trainer_name(
        trainer_name: str,
    ) -> str:
        """Remove stadium-trainer prefixes from the displayed name."""
        normalized_name = trainer_name.strip()
        if normalized_name.startswith(
            ("BT ", "HT ")
        ):
            return normalized_name[3:]
        return normalized_name
    def _type_badge_asset(
        self,
        pokemon_type: object,
        *, tera: bool = False,
    ) -> str:
        if (
            not isinstance(
                pokemon_type,
                str,
            )
            or not pokemon_type
        ):
            raise ValueError(
                "Move or Pokémon type is missing."
            )
        if self.app_state.game in ("Scarlet", "Violet"):
            if pokemon_type not in {"Normal", "Fire", "Water", "Electric", "Grass", "Ice", "Fighting", "Poison", "Ground", "Flying", "Psychic", "Bug", "Rock", "Ghost", "Dragon", "Dark", "Steel", "Fairy"}:
                return ""
            return f"gen9_type_badges/{pokemon_type.lower()}{'-tera' if tera else ''}.png"
        return self._asset_src(
            ASSETS_DIR
            / "type_badges"
            / f"{pokemon_type}.png"
        )
    @staticmethod
    def _asset_src(
        file_path: str | Path,
    ) -> str:
        path = Path(file_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path.resolve().relative_to(
            ASSETS_DIR.resolve()
        ).as_posix()
    @staticmethod
    def _gender_symbol(
        gender: object,
    ) -> str | None:
        if not isinstance(gender, str):
            return None
        normalized_gender = (
            gender.strip().lower()
        )
        if normalized_gender == "male":
            return "♂︎"
        if normalized_gender == "female":
            return "♀︎"
        return None
    @staticmethod
    def _note_style(
        category: str,
    ) -> str:
        styles = {
            "info": "info",
            "opportunity": "info",
            "caution": "warning",
            "warning": "warning",
        }
        return styles.get(
            category,
            "info",
        )
    @staticmethod
    def _effectiveness_color(
        multiplier: float,
        *,
        mode: str,
    ) -> str:
        if mode == "offense":
            if multiplier > 1:
                return "#7EE2A1"
            if multiplier == 1:
                return "#D1D5DB"
            if multiplier == 0:
                return "#F87171"
            return "#FACC15"
        if multiplier < 1:
            return "#4ADE80"
        if multiplier == 1:
            return "#D1D5DB"
        if multiplier < 4:
            return "#FACC15"
        return "#F87171"
    @staticmethod
    def _effectiveness_background(
        multiplier: float,
        *,
        mode: str,
    ) -> str:
        if mode == "defense":
            if multiplier < 1:
                return "#174B35"
            if multiplier == 1:
                return "#303640"
            if multiplier < 4:
                return "#4A3A17"
            return "#4B2025"
        return "#182A24"
