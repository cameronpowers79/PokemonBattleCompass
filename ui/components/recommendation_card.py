"""
Recommendation Card component.

Displays the recommended Pokémon, best move, Move Score, matchup
strength, supporting explanation, and structured battle notes.
"""

from __future__ import annotations

from collections.abc import Callable
import re
import math
from typing import Any, cast

import flet as ft

from ui.rendering import get_item_sprite_src

from ui.theme import (
    BORDER_ACCENT,
    BORDER_DEFAULT,
    CARD_PADDING,
    CARD_RADIUS,
    PRIMARY_BLUE,
    PRIMARY_BLUE_LIGHT,
    PRIMARY_BLUE_SOFT,
    SUCCESS,
    SURFACE,
    SURFACE_RAISED,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_SIZE_BODY,
    TEXT_SIZE_BODY_LARGE,
    TEXT_SIZE_DETAIL,
    TEXT_SIZE_FEATURED_TITLE,
    TEXT_SIZE_HERO_MOVE,
    TEXT_SIZE_HERO_NAME,
    TEXT_SIZE_METRIC,
    FONT_FAMILY_DISPLAY,
    FONT_FAMILY_HEADER,
)


class RecommendationCard(ft.Container):
    """Responsive card presenting the primary matchup recommendation."""

    def __init__(
        self,
        *,
        pokemon_name: str,
        gender_symbol: str | None,
        artwork_src: str,
        type_badges: list[tuple[str, str]],
        best_move: str,
        best_move_type: str,
        best_move_type_badge_src: str | None,
        effectiveness_label: str,
        effectiveness_color: str,
        move_score: float,
        item_boosted: bool,
        held_item: str | None,
        item_multiplier: float,
        base_move_score: float | None,
        item_bonus_amount: float,
        matchup_label: str,
        matchup_ratio: float | None,
        matchup_level: int,
        why_text: str,
        battle_notes: list[tuple[str, str, str]],
        on_full_analysis_click: (
            Callable[[ft.Event[ft.Button]], Any]
        ),
        on_type_badge_click: Callable[[list[str]], None],
        on_move_type_badge_click: Callable[[str], None],
        move_panel_label: str = "Best Move",
        score_label: str = "Move Score",
        score_text: str | None = None,
        strategy_fit: str | None = None,
        strategy_fit_explanation: str = "",
        action_type: str = "",
        plan_role: str = "",
        condition_detail: str = "",
        show_move_score: bool = True,
        ability_weather_bonus: tuple[str, str, float, float] | None = None,
        strategic_effectiveness_label: str | None = None,
        setup_followup_move: str | None = None,
        setup_followup_type_badge_src: str | None = None,
        setup_followup_score: float | None = None,
        setup_followup_base_score: float | None = None,
        setup_followup_effectiveness: str | None = None,
        setup_followup_likely_ohko: bool = False,
        weather_overlay_src: str | None = None,
        weather_overlay_opacity: float = 0.0,
    ) -> None:
        self.pokemon_name = pokemon_name
        self.gender_symbol = gender_symbol
        self.artwork_src = artwork_src
        self.type_badges = type_badges

        self.best_move = best_move
        self.best_move_type = best_move_type
        self.best_move_type_badge_src = best_move_type_badge_src
        self.effectiveness_label = effectiveness_label
        self.effectiveness_color = effectiveness_color
        self.move_score = move_score
        self.move_panel_label = move_panel_label
        self.score_label = score_label
        self.score_text = score_text
        self.strategy_fit = strategy_fit
        self.strategy_fit_explanation = strategy_fit_explanation
        self.action_type = action_type
        self.plan_role = plan_role
        self.condition_detail = condition_detail
        self.show_move_score = show_move_score
        self.strategic_effectiveness_label = strategic_effectiveness_label
        self.setup_followup_move = setup_followup_move
        self.setup_followup_type_badge_src = setup_followup_type_badge_src
        self.setup_followup_score = setup_followup_score
        self.setup_followup_base_score = setup_followup_base_score
        self.setup_followup_effectiveness = setup_followup_effectiveness
        self.setup_followup_likely_ohko = setup_followup_likely_ohko

        self.ability_weather_bonus = ability_weather_bonus
        self.item_boosted = item_boosted
        self.held_item = held_item or "Held item"
        self.item_multiplier = item_multiplier
        self.base_move_score = (
            base_move_score
            if base_move_score is not None
            else move_score
        )
        self.item_bonus_amount = item_bonus_amount

        self.matchup_label = matchup_label
        self.matchup_ratio = matchup_ratio
        self.matchup_level = matchup_level

        self.why_text = why_text
        self.battle_notes = battle_notes
        self.on_full_analysis_click = (
            on_full_analysis_click
        )
        self.on_type_badge_click = (
            on_type_badge_click
        )
        self.on_move_type_badge_click = (
            on_move_type_badge_click
        )

        self._tutorial_focus: str | None = None
        self._tutorial_pokemon_type_target: ft.Container | None = None
        self._tutorial_move_type_target: ft.Container | None = None
        self._tutorial_best_move_panel: ft.Container | None = None
        self._tutorial_matchup_panel: ft.Container | None = None

        super().__init__(
            content=self._build_content(),
            expand=True,
            padding=CARD_PADDING,
            bgcolor=SURFACE,
            image=(ft.DecorationImage(src=weather_overlay_src, fit=ft.BoxFit.FILL,
                                      opacity=weather_overlay_opacity)
                   if weather_overlay_src else None),
            border=ft.Border.all(
                1,
                BORDER_ACCENT,
            ),
            border_radius=CARD_RADIUS,
            shadow=ft.BoxShadow(
                blur_radius=22,
                spread_radius=1,
                color="#244F9CFF",
            ),
        )

    def _build_content(self) -> ft.Control:
        controls = cast(
            list[ft.Control],
            [
                self._build_title(),
                self._build_identity_section(),
                ft.Divider(
                    color="#28FFFFFF",
                    height=1,
                ),
                self._build_metrics_section(),
                self._build_why_section(),
                self._build_notes_section(),
            ],
        )

        return ft.Column(
            controls=controls,
            spacing=22,
        )

    @staticmethod
    def _build_title() -> ft.Control:
        title_controls = cast(
            list[ft.Control],
            [
                ft.Icon(
                    ft.Icons.STAR_ROUNDED,
                    color=PRIMARY_BLUE,
                    size=26,
                ),
                ft.Text(
                    "Recommended Pokémon",
                    size=TEXT_SIZE_FEATURED_TITLE,
                    weight=ft.FontWeight.BOLD,
                    font_family=FONT_FAMILY_HEADER,
                    color=TEXT_PRIMARY,
                    no_wrap=False,
                    overflow=ft.TextOverflow.VISIBLE,
                    expand=True,
                ),
            ],
        )

        return ft.ResponsiveRow(
            columns=12,
            controls=cast(
                list[ft.Control],
                [
                    ft.Container(
                        content=ft.Row(
                            controls=title_controls,
                            spacing=8,
                            vertical_alignment=(
                                ft.CrossAxisAlignment.CENTER
                            ),
                        ),
                        col={"xs": 12},
                    ),
                ],
            ),
        )

    def _build_identity_section(self) -> ft.Control:
        name_controls = cast(
            list[ft.Control],
            [
                ft.Text(
                    self.pokemon_name,
                    size=TEXT_SIZE_HERO_NAME,
                    weight=ft.FontWeight.BOLD,
                    font_family=FONT_FAMILY_DISPLAY,
                    color=TEXT_PRIMARY,
                ),
            ],
        )

        if self.gender_symbol:
            if self.gender_symbol.startswith("♀"):
                gender_icon = ft.Icons.FEMALE
                gender_color = "#FF5BA7"
            else:
                gender_icon = ft.Icons.MALE
                gender_color = PRIMARY_BLUE

            name_controls.append(
                ft.Icon(
                    gender_icon,
                    size=24,
                    color=gender_color,
                )
            )

        pokemon_types = [
            pokemon_type
            for pokemon_type, _
            in self.type_badges
        ]

        badge_controls = cast(
            list[ft.Control],
            [
                ft.Image(
                    src=badge_src,
                    height=24,
                    fit=ft.BoxFit.CONTAIN,
                    semantics_label=(
                        f"{pokemon_type} type"
                    ),
                )
                for pokemon_type, badge_src
                in self.type_badges
            ],
        )

        combined_type_badge = ft.GestureDetector(
            content=ft.Row(
                controls=badge_controls,
                spacing=8,
                tight=True,
            ),
            mouse_cursor=ft.MouseCursor.CLICK,
            on_tap=(
                lambda event,
                selected_types=tuple(pokemon_types):
                self.on_type_badge_click(
                    list(selected_types)
                )
            ),
        )

        self._tutorial_pokemon_type_target = ft.Container(
            content=combined_type_badge,
            padding=4,
            border_radius=9,
        )

        artwork_panel = ft.Container(
            content=ft.Image(
                src=self.artwork_src,
                width=180,
                height=180,
                fit=ft.BoxFit.CONTAIN,
                semantics_label=self.pokemon_name,
            ) if self.artwork_src else ft.Container(width=180, height=180),
            col={
                "xs": 12,
                "sm": 4,
            },
            alignment=ft.Alignment.CENTER,
        )

        identity_panel = ft.Container(
            content=ft.Column(
                controls=cast(
                    list[ft.Control],
                    [
                        ft.Row(
                            controls=name_controls,
                            spacing=6,
                            alignment=ft.MainAxisAlignment.CENTER,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Row(
                            controls=[
                                self._tutorial_pokemon_type_target
                            ],
                            spacing=8,
                            wrap=True,
                            alignment=ft.MainAxisAlignment.CENTER,
                        ),
                    ],
                ),
                spacing=12,
                horizontal_alignment=(
                    ft.CrossAxisAlignment.CENTER
                ),
            ),
            col={
                "xs": 12,
                "sm": 8,
            },
            alignment=ft.Alignment.CENTER,
        )

        return ft.ResponsiveRow(
            controls=cast(
                list[ft.Control],
                [
                    artwork_panel,
                    identity_panel,
                ],
            ),
            columns=12,
            spacing=16,
            run_spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _build_metrics_section(self) -> ft.Control:
        best_move_panel = ft.Container(
            content=self._build_best_move_panel(),
            col={
                "xs": 12,
                "md": 7,
            },
            padding=16,
            bgcolor=SURFACE_RAISED,
            border_radius=12,
        )
        self._tutorial_best_move_panel = best_move_panel

        matchup_panel = ft.Container(
            content=(ft.Column(controls=[self._build_strategy_fit_meter(), ft.Divider(color=BORDER_DEFAULT), self._build_matchup_meter()], spacing=13)
                     if self.strategy_fit else self._build_matchup_meter()),
            col={
                "xs": 12,
                "md": 5,
            },
            padding=16,
            bgcolor=SURFACE_RAISED,
            border_radius=12,
        )
        self._tutorial_matchup_panel = matchup_panel

        return ft.ResponsiveRow(
            controls=cast(
                list[ft.Control],
                [
                    best_move_panel,
                    matchup_panel,
                ],
            ),
            columns=12,
            spacing=16,
            run_spacing=16,
        )

    def _build_best_move_panel(self) -> ft.Control:
        """Show role first, then action and its score; conditions are separate."""
        score_value = self.score_text if self.score_text is not None else f"{self.move_score:.2f}"
        score_controls: list[ft.Control] = [ft.Text(
            score_value, size=TEXT_SIZE_METRIC, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY,
        )]
        if self.item_boosted and self.ability_weather_bonus is not None:
            score_controls.append(self._build_combined_boost_popup())
        elif self.item_boosted:
            score_controls.append(self._build_item_boost_popup())
        elif self.ability_weather_bonus is not None:
            ability, weather, base, final = self.ability_weather_bonus
            is_weather = ability in {"Rain", "Sun"}
            context = "" if is_weather else (f" in {weather}" if weather else "")
            source_label = f"Weather: {ability}" if is_weather else f"{ability} damage bonus{context}"
            score_controls.append(ft.PopupMenuButton(
                icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                icon_color=PRIMARY_BLUE,
                tooltip=source_label,
                bgcolor=SURFACE_RAISED,
                items=[ft.PopupMenuItem(content=ft.Column(controls=[
                    ft.Text(source_label, weight=ft.FontWeight.BOLD),
                    ft.Text(f"Before bonus: {base:.2f}"),
                    ft.Text(f"Damage boost: +{final - base:.2f}"),
                    ft.Text(f"Final Move Score: {final:.2f}"),
                ], spacing=5))],
            ))
        controls: list[ft.Control] = []
        if self.plan_role:
            controls.extend([
                ft.Text("Plan Role", size=TEXT_SIZE_BODY, color=TEXT_SECONDARY),
                ft.Text(self.plan_role, size=TEXT_SIZE_BODY_LARGE,
                        weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                ft.Divider(color=BORDER_DEFAULT, height=1),
            ])
        established_sweeper = (
            self.plan_role == "Established Sweeper"
            and bool(self.setup_followup_move)
            and self.setup_followup_score is not None
        )
        if not established_sweeper:
            controls.extend([
                ft.Text(self.move_panel_label, size=TEXT_SIZE_BODY, color=TEXT_SECONDARY),
                ft.Row(controls=[
                    ft.Text(self.best_move, size=TEXT_SIZE_HERO_MOVE,
                            weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    *([self._build_tutorial_move_type_badge()]
                      if self.best_move_type and self.best_move_type_badge_src else []),
                ], spacing=9, wrap=True, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ])
        if self.action_type:
            # Existing colored label is the Action Type; don't repeat its text.
            controls.append(ft.Row(controls=[
                ft.Container(content=ft.Text(self.action_type,
                    size=TEXT_SIZE_BODY_LARGE, weight=ft.FontWeight.BOLD,
                    color=self.effectiveness_color),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=9),
                    bgcolor="#182A24", border_radius=10),
                *([ft.Text("Conditional", size=TEXT_SIZE_BODY, color=PRIMARY_BLUE_LIGHT),
                    ft.PopupMenuButton(
                    icon=ft.Icons.INFO_OUTLINE_ROUNDED,
                    icon_color=PRIMARY_BLUE_LIGHT,
                    tooltip="Conditional — tap to view assumed battle state",
                    items=[ft.PopupMenuItem(
                        content=ft.Container(content=ft.Column(controls=[
                            ft.Text("Conditional recommendation", weight=ft.FontWeight.BOLD,
                                    color=TEXT_PRIMARY, size=TEXT_SIZE_BODY),
                            ft.Text(self.condition_detail, color=TEXT_SECONDARY,
                                    size=TEXT_SIZE_BODY, no_wrap=False),
                        ], spacing=8), width=280, padding=10),
                    )],
                )] if self.condition_detail else []),
            ], spacing=8, wrap=True, vertical_alignment=ft.CrossAxisAlignment.CENTER))
            if self.strategic_effectiveness_label and not established_sweeper:
                effectiveness = self.strategic_effectiveness_label
                # Reuse the direct-matchup color/badge conventions for weather
                # payoff moves. The tactical action label remains separate.
                if "Super Effective" in effectiveness or "4× Effective" in effectiveness:
                    eff_color, eff_background = "#7EE2A1", "#182A24"
                elif "Not Very Effective" in effectiveness:
                    eff_color, eff_background = "#FACC15", "#4A3A17"
                elif "No Effect" in effectiveness:
                    eff_color, eff_background = "#F87171", "#4B2025"
                else:
                    eff_color, eff_background = "#D1D5DB", "#303640"
                controls.append(ft.Container(
                    content=ft.Text(effectiveness,
                                    size=TEXT_SIZE_BODY_LARGE,
                                    weight=ft.FontWeight.BOLD,
                                    color=eff_color),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=9),
                    bgcolor=eff_background, border_radius=10,
                ))
        else:
            controls.append(ft.Container(content=ft.Text(self.effectiveness_label,
                size=TEXT_SIZE_BODY_LARGE, weight=ft.FontWeight.BOLD,
                color=self.effectiveness_color),
                padding=ft.Padding.symmetric(horizontal=14, vertical=9),
                bgcolor="#182A24", border_radius=10))
        if self.show_move_score and not established_sweeper:
            controls.extend([
                ft.Text(self.score_label, size=TEXT_SIZE_BODY, color=TEXT_SECONDARY),
                ft.Row(controls=score_controls, spacing=8,
                       vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ])
        if self.setup_followup_move and self.setup_followup_score is not None:
            # This is the selected setup plan's attack, not a second direct
            # recommendation. Keep its formatting consistent with move badges.
            effectiveness = self.setup_followup_effectiveness or ""
            if "No Effect" in effectiveness:
                effect_color, effect_background = "#F87171", "#3B2026"
            elif "Super Effective" in effectiveness or "4× Effective" in effectiveness:
                effect_color, effect_background = "#7EE2A1", "#182A24"
            elif "Not Very Effective" in effectiveness:
                effect_color, effect_background = "#FACC15", "#3B3017"
            else:
                effect_color, effect_background = "#D1D5DB", "#303640"
            contact_punishment = self.best_move in {"Obstruct", "Baneful Bunker"}
            conditional_payoff = (
                contact_punishment
                and self.setup_followup_base_score is not None
                and self.setup_followup_score > self.setup_followup_base_score + 0.01
            )
            avoidance_setup = self.action_type == "Avoidance Setup"
            followup_score_label = (
                "Conditional Move Score" if conditional_payoff else
                "Move Score" if contact_punishment or avoidance_setup else
                "Boosted Move Score"
            )
            followup_note = (
                "Conditional on blocking a contact move and lowering the opponent's Defense."
                if self.best_move == "Obstruct" else
                "Conditional on blocking a contact move and poisoning the opponent."
                if self.best_move == "Baneful Bunker" and conditional_payoff else
                "The attack score does not assume that contact or poison occurs."
                if self.best_move == "Baneful Bunker" else
                "Avoidance reduces the chance of being hit; it does not boost attack damage."
                if avoidance_setup else
                "Conditional on the boost remaining active."
                if established_sweeper else
                "Conditional on successfully establishing the boost."
            )
            controls.extend([
                *([] if established_sweeper else [ft.Divider(color=BORDER_DEFAULT, height=1)]),
                ft.Text("Recommended Attack" if established_sweeper
                        else "After Setup · Recommended Attack", size=TEXT_SIZE_BODY,
                        color=TEXT_SECONDARY),
                ft.Row(controls=[
                    ft.Text(self.setup_followup_move, size=26,
                            weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    *([ft.Image(src=self.setup_followup_type_badge_src, height=24,
                                fit=ft.BoxFit.CONTAIN)]
                      if self.setup_followup_type_badge_src else []),
                ], spacing=9, wrap=True, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Text(f"{followup_score_label}: {self.setup_followup_score:.2f}",
                        size=TEXT_SIZE_BODY_LARGE, weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY),
                *([ft.Container(
                    content=ft.Text(effectiveness, size=TEXT_SIZE_BODY_LARGE,
                                    weight=ft.FontWeight.BOLD, color=effect_color),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=9),
                    bgcolor=effect_background, border_radius=10,
                )] if effectiveness else []),
                *([ft.Text("Projected reliable OHKO", size=TEXT_SIZE_BODY,
                           weight=ft.FontWeight.BOLD, color=SUCCESS)]
                  if self.setup_followup_likely_ohko else []),
                ft.Text(followup_note, size=TEXT_SIZE_DETAIL, color=TEXT_MUTED),
            ])
        return ft.Column(controls=controls, spacing=9)

    def _build_tutorial_move_type_badge(self) -> ft.Control:
        """Build the clickable move-type badge used by the tutorial target."""

        # Entry Abilities (Drizzle, Drought, etc.) have no move type.
        # No badge and no tutorial move-type target should be fabricated.
        if not self.best_move_type or not self.best_move_type_badge_src:
            self._tutorial_move_type_target = None
            return ft.Container(visible=False)

        clickable_badge = ft.GestureDetector(
            content=ft.Image(
                src=self.best_move_type_badge_src,
                height=22,
                fit=ft.BoxFit.CONTAIN,
                semantics_label=(
                    f"{self.best_move_type} move type"
                ),
            ),
            mouse_cursor=ft.MouseCursor.CLICK,
            on_tap=(
                lambda event:
                self.on_move_type_badge_click(
                    self.best_move_type
                )
            ),
        )

        self._tutorial_move_type_target = ft.Container(
            content=clickable_badge,
            padding=4,
            border_radius=9,
        )

        return self._tutorial_move_type_target

    def set_tutorial_focus(
        self,
        focus: str | None,
    ) -> None:
        """Highlight the precise controls referenced by the guided tutorial."""

        targets = {
            "pokemon_type": self._tutorial_pokemon_type_target,
            "move_type": self._tutorial_move_type_target,
            "best_move": self._tutorial_best_move_panel,
            "matchup": self._tutorial_matchup_panel,
        }

        for target_name, control in targets.items():
            if control is None:
                continue

            active = (
                focus == "type_badges"
                and target_name in {"pokemon_type", "move_type"}
            ) or (
                focus == "metrics"
                and target_name in {"best_move", "matchup"}
            )

            control.border = (
                ft.Border.all(
                    3,
                    PRIMARY_BLUE_LIGHT,
                )
                if active
                else None
            )
            control.shadow = (
                ft.BoxShadow(
                    blur_radius=18,
                    spread_radius=2,
                    color=ft.Colors.with_opacity(
                        0.70,
                        PRIMARY_BLUE,
                    ),
                )
                if active
                else None
            )

    def _build_combined_boost_popup(self) -> ft.Control:
        """One explanation of the multiplicatively stacked item and Ability boosts."""
        assert self.ability_weather_bonus is not None
        ability, weather, _, _ = self.ability_weather_bonus
        is_weather = ability in {"Rain", "Sun"}
        ability_context = "" if is_weather else (f" in {weather}" if weather else "")
        source_label = f"Weather: {ability}" if is_weather else f"Ability: {ability}{ability_context}"
        item_multiplier = float(self.item_multiplier)
        # The weather Ability multiplier is measured against the same move
        # with the equipped item still applied (so it isn't an additive %).
        _, _, before_ability, after_ability = self.ability_weather_bonus
        ability_multiplier = after_ability / before_ability if before_ability > 0 else 1.0
        final = float(self.move_score)
        before_ability = final / ability_multiplier
        raw_base = before_ability / item_multiplier if item_multiplier > 0 else before_ability
        item_gain = before_ability - raw_base
        ability_gain = final - before_ability
        popup_controls: list[ft.Control] = [
            ft.Text("Stacked Move Bonuses Active!", weight=ft.FontWeight.BOLD,
                    size=TEXT_SIZE_BODY_LARGE, color=TEXT_PRIMARY),
            ft.Text(f"Held item: {self.held_item} (+{(item_multiplier - 1) * 100:.0f}%)",
                    color=TEXT_SECONDARY, size=TEXT_SIZE_BODY),
            ft.Text(f"{source_label} (+{(ability_multiplier - 1) * 100:.0f}%)",
                    color=TEXT_SECONDARY, size=TEXT_SIZE_BODY),
            ft.Divider(color=BORDER_DEFAULT, height=1),
            ft.Text(f"Unboosted score: {raw_base:.2f}", size=TEXT_SIZE_DETAIL),
            ft.Text(f"{self.held_item}: +{item_gain:.2f} → {before_ability:.2f}",
                    size=TEXT_SIZE_DETAIL),
            ft.Text(f"{source_label}: +{ability_gain:.2f} → {final:.2f}",
                    size=TEXT_SIZE_DETAIL),
            ft.Text(f"Final Move Score: {final:.2f}", weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY, size=TEXT_SIZE_DETAIL),
        ]
        return ft.PopupMenuButton(
            icon=ft.Icons.ADD_CIRCLE_OUTLINE,
            icon_color="#E5B85C",  # Gold denotes multiple independent active boosts.
            tooltip="View stacked item and Ability bonuses",
            bgcolor=SURFACE_RAISED,
            menu_padding=6,
            items=[ft.PopupMenuItem(
                padding=0,
                content=ft.Container(
                    content=ft.Column(controls=popup_controls, spacing=7),
                    width=305, padding=12, bgcolor=SURFACE_RAISED,
                    border_radius=10),
            )],
        )

    def _build_item_boost_popup(self) -> ft.Control:
        boost_percent = round(
            (self.item_multiplier - 1) * 100
        )

        item_sprite_src = get_item_sprite_src(
                    self.held_item
                )

        item_identity_controls = cast(
            list[ft.Control],
            [],
        )

        if item_sprite_src:
            item_identity_controls.append(
                ft.Image(
                    src=item_sprite_src,
                    width=36,
                    height=36,
                    fit=ft.BoxFit.CONTAIN,
                    semantics_label=self.held_item,
                )
            )

        item_identity_controls.append(
            ft.Column(
                controls=cast(
                    list[ft.Control],
                    [
                        ft.Text(
                            self.held_item,
                            size=TEXT_SIZE_BODY,
                            weight=ft.FontWeight.BOLD,
                            color=PRIMARY_BLUE,
                        ),
                        ft.Text(
                            f"Move bonus: +{boost_percent}%",
                            size=TEXT_SIZE_DETAIL,
                            color=TEXT_SECONDARY,
                        ),
                    ],
                ),
                spacing=2,
                expand=True,
            )
        )

        popup_controls = cast(
            list[ft.Control],
            [
                ft.Text(
                    "Held Item Bonus Active!",
                    size=TEXT_SIZE_BODY_LARGE,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                ft.Row(
                    controls=item_identity_controls,
                    spacing=9,
                    vertical_alignment=(
                        ft.CrossAxisAlignment.CENTER
                    ),
                ),
                ft.Divider(
                    color=BORDER_DEFAULT,
                    height=1,
                ),
                ft.Text(
                    f"Base score: {self.base_move_score:.2f}",
                    size=TEXT_SIZE_DETAIL,
                    color=TEXT_SECONDARY,
                ),
                ft.Text(
                    f"Item boost: +{self.item_bonus_amount:.2f}",
                    size=TEXT_SIZE_DETAIL,
                    color=TEXT_SECONDARY,
                ),
                ft.Text(
                    f"Final score: {self.move_score:.2f}",
                    size=TEXT_SIZE_DETAIL,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
            ],
        )

        return ft.PopupMenuButton(
            icon=ft.Icons.ADD_CIRCLE_OUTLINE,
            icon_color=PRIMARY_BLUE,
            tooltip="View held item bonus",
            bgcolor=SURFACE_RAISED,
            menu_padding=6,
            size_constraints=ft.BoxConstraints(
                min_width=242,
                max_width=242,
            ),
            items=[
                ft.PopupMenuItem(
                    padding=0,
                    content=ft.Container(
                        content=ft.Column(
                            controls=popup_controls,
                            spacing=7,
                        ),
                        width=230,
                        padding=10,
                        bgcolor=PRIMARY_BLUE_SOFT,
                        border_radius=10,
                    ),
                ),
            ],
        )

    def _build_strategy_fit_meter(self) -> ft.Control:
        """An ordinal four-zone semicircular indicator; not a second Ratio meter."""
        levels = {"Unsafe": 0, "Risky": 1, "Viable": 2, "Strong": 3}
        index = levels.get(self.strategy_fit or "", 1)
        colors = ["#D95A5A", "#E99A42", "#D8C44F", "#4ABB83"]
        # Each quarter of the semicircle is a separate arc. The needle points
        # at the midpoint of the currently selected qualitative zone.
        chunks = []
        for i, color in enumerate(colors):
            a1 = math.pi - i * math.pi / 4
            a2 = math.pi - (i + 1) * math.pi / 4
            x1,y1 = 110 + 78*math.cos(a1), 101 - 78*math.sin(a1)
            x2,y2 = 110 + 78*math.cos(a2), 101 - 78*math.sin(a2)
            chunks.append(f'<path d="M {x1:.1f} {y1:.1f} A 78 78 0 0 1 {x2:.1f} {y2:.1f}" fill="none" stroke="{color}" stroke-width="16" opacity="{1 if i==index else .42}"/>')
        angle = math.pi - (index+.5)*math.pi/4
        x,y = 110+61*math.cos(angle),101-61*math.sin(angle)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="220" height="115" viewBox="0 0 220 115">'
               + ''.join(chunks) + f'<path d="M110 101 L{x:.1f} {y:.1f}" stroke="#FFFFFF" stroke-width="4" stroke-linecap="round"/>'
               + '<circle cx="110" cy="101" r="6" fill="#FFFFFF"/></svg>')
        figure = ft.Image(src=svg, width=220, height=115, fit=ft.BoxFit.CONTAIN)
        return ft.Column(controls=[
            ft.Text("Strategic Fit", size=TEXT_SIZE_BODY, color=TEXT_SECONDARY),
            figure,
            ft.Text(self.strategy_fit or "Viable", size=20, weight=ft.FontWeight.BOLD, color=colors[index]),
            ft.Text(self.strategy_fit_explanation, size=14, color=TEXT_SECONDARY, no_wrap=False),
        ], spacing=5, horizontal_alignment=ft.CrossAxisAlignment.CENTER)

    def _build_matchup_meter(self) -> ft.Control:
        # A dedicated weather setter can have a valid tactical role without
        # having a direct damaging matchup. Do not display a fabricated ratio.
        if self.matchup_ratio is None:
            return ft.Column(controls=[
                ft.Text("Direct Matchup" if self.strategy_fit else "Matchup Strength",
                        size=TEXT_SIZE_BODY, color=TEXT_SECONDARY),
                ft.Text("No usable damaging move", size=TEXT_SIZE_DETAIL, color=TEXT_MUTED),
            ], spacing=8)
        segment_colors = [
            "#C84B4B",
            "#D98235",
            "#C9B936",
            "#47B96B",
            "#4F9CFF",
        ]

        active_color = segment_colors[
            self.matchup_level
        ]

        segments = cast(
            list[ft.Control],
            [
                ft.Container(
                    height=15 if index == self.matchup_level else 13,
                    expand=True,
                    bgcolor=color,
                    opacity=(
                        1.0
                        if index == self.matchup_level
                        else 0.16
                    ),
                    border=ft.Border.all(
                        2 if index == self.matchup_level else 1,
                        (
                            "#FFFFFFFF"
                            if index == self.matchup_level
                            else "#18FFFFFF"
                        ),
                    ),
                    border_radius=2,
                    shadow=(
                        ft.BoxShadow(
                            blur_radius=8,
                            spread_radius=1,
                            color=color,
                        )
                        if index == self.matchup_level
                        else None
                    ),
                )
                for index, color in enumerate(segment_colors)
            ],
        )

        return ft.Column(
            controls=cast(
                list[ft.Control],
                [
                    ft.Text(
                        "Direct Matchup" if self.strategy_fit else "Matchup Strength",
                        size=TEXT_SIZE_BODY,
                        color=TEXT_SECONDARY,
                    ),
                    ft.Row(
                        controls=segments,
                        spacing=4,
                    ),
                    ft.Text(
                        self.matchup_label,
                        size=21,
                        weight=ft.FontWeight.BOLD,
                        color=active_color,
                    ),
                    *(
                        []
                        if self.matchup_label == "Immune"
                        else [
                            ft.Text(
                                f"Ratio {self.matchup_ratio:.2f}",
                                size=TEXT_SIZE_DETAIL,
                                color=TEXT_MUTED,
                            ),
                        ]
                    ),
                ],
            ),
            spacing=8,
        )

    def _build_why_section(self) -> ft.Control:
        full_analysis_prompt = ft.Button(
            content=ft.Row(
                controls=cast(
                    list[ft.Control],
                    [
                        ft.Icon(
                            ft.Icons.ARROW_DOWNWARD_ROUNDED,
                            size=20,
                            color=PRIMARY_BLUE_LIGHT,
                        ),
                        ft.Icon(
                            ft.Icons.INFO_OUTLINE_ROUNDED,
                            size=18,
                            color=PRIMARY_BLUE_LIGHT,
                        ),
                        ft.Text(
                            "Compare the entire team in Full Analysis",
                            size=15,
                            weight=ft.FontWeight.W_500,
                            color=PRIMARY_BLUE_LIGHT,
                            expand=True,
                        ),
                    ],
                ),
                spacing=7,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            style=ft.ButtonStyle(
                padding=ft.Padding.symmetric(
                    horizontal=4,
                    vertical=6,
                ),
                bgcolor="#00000000",
                elevation=0,
                alignment=ft.Alignment.CENTER_LEFT,
            ),
            on_click=self.on_full_analysis_click,
        )

        return ft.Container(
            content=ft.Column(
                controls=cast(
                    list[ft.Control],
                    [
                        ft.Text(
                            "Why this Pokémon?",
                            size=19,
                            weight=ft.FontWeight.BOLD,
                            color=TEXT_PRIMARY,
                        ),
                        self._build_why_text(),
                        full_analysis_prompt,
                    ],
                ),
                spacing=9,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=16,
            bgcolor=PRIMARY_BLUE_SOFT,
            border=ft.Border.all(
                1,
                "#445F8BC4",
            ),
            border_radius=12,
        )

    def _build_why_text(self) -> ft.Control:
        spans: list[ft.TextSpan] = []
        for part in re.split(r"(\*\*.*?\*\*)", self.why_text, flags=re.DOTALL):
            if not part:
                continue
            if part.startswith("**") and part.endswith("**"):
                spans.append(ft.TextSpan(part[2:-2], style=ft.TextStyle(weight=ft.FontWeight.BOLD)))
            else:
                spans.append(ft.TextSpan(part))
        return ft.Text(spans=spans, size=15, color="#D7E8FF", no_wrap=False, overflow=ft.TextOverflow.VISIBLE)

    def _build_notes_section(self) -> ft.Control:
        note_controls = cast(
            list[ft.Control],
            [
                self._build_note(
                    icon=icon,
                    text=text,
                    category=category,
                )
                for icon, text, category in self.battle_notes
            ],
        )

        controls = cast(
            list[ft.Control],
            [
                ft.Text(
                    "Battle Notes",
                    size=19,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                *note_controls,
            ],
        )

        return ft.Column(
            controls=controls,
            spacing=9,
        )

    @staticmethod
    def _build_note(
        *,
        icon: str,
        text: str,
        category: str,
    ) -> ft.Control:
        category_styles = {
            "success": (
                "#173828",
                "#C9F7D7",
            ),
            "warning": (
                "#3B3017",
                "#FFE5A3",
            ),
            "info": (
                PRIMARY_BLUE_SOFT,
                "#D7E8FF",
            ),
        }

        background, foreground = category_styles.get(
            category,
            (
                SURFACE_RAISED,
                TEXT_SECONDARY,
            ),
        )

        return ft.Container(
            content=ft.Row(
                controls=cast(
                    list[ft.Control],
                    [
                        ft.Text(
                            icon,
                            size=18,
                        ),
                        ft.Text(
                            text,
                            size=15,
                            color=foreground,
                            expand=True,
                        ),
                    ],
                ),
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
            padding=12,
            bgcolor=background,
            border_radius=10,
        )