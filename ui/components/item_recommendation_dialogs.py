"""Shared My Team held-item dialogs, extracted from the Gen VIII UI."""
from __future__ import annotations
from typing import cast
import flet as ft
from engine.item_recommendations import ItemRecommendation, recommend_held_items
from ui.rendering import get_item_sprite_src
from ui.theme import (BORDER_DEFAULT, PRIMARY_BLUE, PRIMARY_BLUE_SOFT, SUCCESS,
    SURFACE_RAISED, TEXT_MUTED, TEXT_PRIMARY, TEXT_SECONDARY, TEXT_SIZE_BODY, FONT_FAMILY_HEADER)

class ItemRecommendationDialogs:
    @staticmethod
    def _build_item_identity(
        item_name_value: object,
        *,
        sprite_size: int = 32,
        text_size: int = 18,
    ) -> ft.Control:
        """Build an item name with its bundled sprite when available."""

        item_name = str(
            item_name_value
            or "—"
        )

        controls = cast(
            list[ft.Control],
            [],
        )

        sprite_src = get_item_sprite_src(
            item_name_value
        )

        if sprite_src:
            controls.append(
                ft.Image(
                    src=sprite_src,
                    width=sprite_size,
                    height=sprite_size,
                    fit=ft.BoxFit.CONTAIN,
                    semantics_label=item_name,
                )
            )

        controls.append(
            ft.Text(
                item_name,
                size=text_size,
                weight=ft.FontWeight.BOLD,
                color=TEXT_PRIMARY,
                expand=True,
            )
        )

        return ft.Row(
            controls=controls,
            spacing=9,
            vertical_alignment=(
                ft.CrossAxisAlignment.CENTER
            ),
        )


    @staticmethod
    def _normalize_item_name(item_name: str) -> str:
        """Normalize held-item names for reliable comparisons."""

        return " ".join(item_name.strip().casefold().split())


    def _build_item_recommendation_content(
        self,
        pokemon_name: str,
        recommendations: list[ItemRecommendation],
        *,
        current_item_name: str,
        had_equipped_item: bool,
    ) -> ft.Control:
        """Build the scrollable recommendation-dialog content."""

        controls = cast(
            list[ft.Control],
            [
                ft.Text(
                    (
                        "These modeled items fit "
                        f"{pokemon_name}'s current build. "
                        "They are presented as options, not ranked "
                        "from best to worst."
                    ),
                    size=14,
                    color=TEXT_SECONDARY,
                ),
            ],
        )

        if not recommendations:
            empty_text = (
                "This Pokémon is already holding the modeled "
                "recommended item."
                if had_equipped_item
                else "No currently modeled held items match this build yet."
            )
            controls.append(
                ft.Container(
                    content=ft.Text(
                        empty_text,
                        size=15,
                        color=TEXT_SECONDARY,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    padding=24,
                    bgcolor=SURFACE_RAISED,
                    border_radius=12,
                    alignment=ft.Alignment.CENTER,
                )
            )
        else:
            controls.extend(
                self._build_item_recommendation_card(
                    recommendation,
                    current_item_name=current_item_name,
                )
                for recommendation in recommendations
            )

        return ft.Column(
            controls=controls,
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
        )


    def _modeled_item_record(self, item_name: str) -> dict | None:
        """Return one modeled held-item record by normalized name."""

        normalized_name = self._normalize_item_name(item_name)
        if not normalized_name:
            return None
        for item in self.items_data:
            if not isinstance(item, dict):
                continue
            modeled_name = str(item.get("Item") or "").strip()
            if self._normalize_item_name(modeled_name) == normalized_name:
                return item
        return None


    @staticmethod
    def _format_percent(value: float) -> str:
        rounded = round(value, 2)
        return (
            f"{int(rounded)}%"
            if float(rounded).is_integer()
            else f"{rounded:g}%"
        )


    @staticmethod
    def _item_effect_dimensions(item: dict) -> dict[str, dict[str, object]]:
        """Translate modeled item metadata into comparable effects."""

        effects: dict[str, dict[str, object]] = {}
        item_name = str(item.get("Item") or "").strip()
        effect_type = str(item.get("EffectType") or "").strip()
        stat = str(item.get("StatAffected") or "").strip()
        move_type = str(item.get("MoveTypeAffected") or "").strip()
        move_category = str(item.get("MoveCategoryAffected") or "").strip()
        condition = str(item.get("Condition") or "").strip()
        try:
            multiplier = float(item.get("Multiplier", 1) or 1)
        except (TypeError, ValueError):
            multiplier = 1.0

        if effect_type == "DamageMultiplier":
            amount = (multiplier - 1.0) * 100
            if move_type and move_type != "None":
                key = f"damage:type:{move_type.casefold()}"
                label = f"{move_type} attack damage"
            elif move_category and move_category != "None":
                key = f"damage:category:{move_category.casefold()}"
                label = f"{move_category} attack damage"
            elif condition == "SuperEffective":
                key = "damage:super_effective"
                label = "Super-effective attack damage"
            elif condition == "DamagingMove":
                key = "damage:all_damaging"
                label = "Damaging move damage"
            else:
                key = "damage:general"
                label = "Attack damage"
            effects[key] = {"label": label, "amount": amount, "beneficial": True}

        elif effect_type == "StatMultiplier":
            amount = (multiplier - 1.0) * 100
            stat_labels = {
                "ATK": "Attack", "DEF": "Defense",
                "SPA": "Special Attack", "SPD": "Special Defense",
                "SPE": "Speed", "DEF/SPD": "Defense and Special Defense",
            }
            label = stat_labels.get(stat, stat or "Stat")
            effects[f"stat:{stat.casefold()}"] = {
                "label": label, "amount": amount, "beneficial": True
            }

        elif effect_type == "Healing":
            amount = multiplier * 100
            if condition in {"EndOfTurn", "PoisonType"}:
                effects["healing:end_turn"] = {
                    "label": "End-of-turn HP recovery",
                    "amount": amount, "beneficial": True, "suffix": " max HP",
                }
            elif condition == "DamageDealt":
                effects["healing:damage_dealt"] = {
                    "label": "HP recovered from damage dealt",
                    "amount": amount, "beneficial": True,
                }

        elif effect_type == "Immunity" and move_type and move_type != "None":
            effects[f"immunity:{move_type.casefold()}"] = {
                "label": (
                    f"{move_type} immunity until the holder is hit"
                    if condition == "UntilHit"
                    else f"{move_type} immunity"
                ),
                "amount": None, "beneficial": True,
            }

        elif effect_type == "Tactical":
            if item_name == "Rocky Helmet":
                effects["tactical:contact_damage"] = {
                    "label": "Damages the opponent when contacted (1/6 max HP)",
                    "amount": None, "beneficial": True,
                }
            elif item_name == "Focus Sash":
                effects["tactical:focus_sash"] = {
                    "label": "Can survive an otherwise lethal hit at full HP",
                    "amount": None, "beneficial": True,
                }

        if item_name in {"Choice Band", "Choice Scarf", "Choice Specs"}:
            effects["drawback:move_lock"] = {
                "label": "Locked into the first selected move",
                "reverse_label": "Can freely change moves",
                "amount": None, "beneficial": False,
            }
        if item_name == "Assault Vest":
            effects["drawback:no_status_moves"] = {
                "label": "Cannot select status moves",
                "reverse_label": "Can use status moves",
                "amount": None, "beneficial": False,
            }
        if item_name == "Life Orb":
            effects["drawback:life_orb_recoil"] = {
                "label": "Loses 10% max HP after dealing damage",
                "reverse_label": "No Life Orb recoil",
                "amount": None, "beneficial": False,
            }
        return effects


    def _item_comparison_lines(
        self,
        current_item_name: str,
        recommended_item_name: str,
    ) -> list[tuple[str, str]]:
        """Return concise gains/losses when switching modeled items."""

        if not current_item_name:
            return []
        current_item = self._modeled_item_record(current_item_name)
        recommended_item = self._modeled_item_record(recommended_item_name)
        if current_item is None or recommended_item is None:
            return []
        current_effects = self._item_effect_dimensions(current_item)
        recommended_effects = self._item_effect_dimensions(recommended_item)
        lines: list[tuple[str, str]] = []
        all_keys = list(dict.fromkeys([*current_effects, *recommended_effects]))

        for key in all_keys:
            current = current_effects.get(key)
            recommended = recommended_effects.get(key)
            if current is not None and recommended is not None:
                ca, ra = current.get("amount"), recommended.get("amount")
                if isinstance(ca, (int, float)) and isinstance(ra, (int, float)):
                    delta = float(ra) - float(ca)
                    if abs(delta) < 0.005:
                        continue
                    beneficial = bool(recommended.get("beneficial", True))
                    improves = delta > 0 if beneficial else delta < 0
                    direction = "up" if improves else "down"
                    sign = "+" if delta > 0 else "−"
                    label = str(recommended.get("label") or current.get("label") or "Effect")
                    suffix = str(recommended.get("suffix") or current.get("suffix") or "")
                    lines.append((
                        direction,
                        f"{label} {sign}{self._format_percent(abs(delta))}{suffix}",
                    ))
                continue

            effect = recommended or current
            if effect is None:
                continue
            beneficial = bool(effect.get("beneficial", True))
            is_added = recommended is not None
            if beneficial:
                direction = "up" if is_added else "down"
                label = str(effect.get("label") or "Effect")
                amount = effect.get("amount")
                if isinstance(amount, (int, float)):
                    sign = "+" if is_added else "−"
                    suffix = str(effect.get("suffix") or "")
                    label = f"{label} {sign}{self._format_percent(abs(float(amount)))}{suffix}"
            else:
                direction = "down" if is_added else "up"
                label = str(
                    (effect.get("label") if is_added else effect.get("reverse_label"))
                    or effect.get("label") or "Effect"
                )
            lines.append((direction, label))
        return lines


    def _build_item_comparison(
        self,
        current_item_name: str,
        recommended_item_name: str,
    ) -> ft.Control | None:
        """Build the contextual tradeoff summary for a suggested item."""

        if not current_item_name:
            return None
        lines = self._item_comparison_lines(
            current_item_name, recommended_item_name
        )
        controls: list[ft.Control] = [
            ft.Text(
                f"Compared with {current_item_name}",
                size=14, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY,
            )
        ]
        if not lines:
            controls.append(ft.Text(
                "No modeled effect change.", size=13, color=TEXT_MUTED, italic=True
            ))
        else:
            for direction, line_text in lines:
                is_gain = direction == "up"
                controls.append(ft.Row(
                    controls=[
                        ft.Icon(
                            ft.Icons.ARROW_UPWARD_ROUNDED if is_gain
                            else ft.Icons.ARROW_DOWNWARD_ROUNDED,
                            size=17, color=SUCCESS if is_gain else "#F59E7A",
                        ),
                        ft.Text(line_text, size=13, color=TEXT_SECONDARY, expand=True),
                    ],
                    spacing=7, vertical_alignment=ft.CrossAxisAlignment.START,
                ))
        return ft.Container(
            content=ft.Column(controls=controls, spacing=6),
            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            bgcolor=SURFACE_RAISED,
            border=ft.Border.all(1, BORDER_DEFAULT),
            border_radius=10,
        )


    def _build_item_recommendation_card(
        self,
        recommendation: ItemRecommendation,
        *,
        current_item_name: str,
    ) -> ft.Control:
        """Build one unranked recommendation with actionable choices."""

        reason_controls = cast(
            list[ft.Control],
            [
                ft.Row(
                    controls=cast(
                        list[ft.Control],
                        [
                            ft.Icon(
                                ft.Icons.CHECK_CIRCLE_OUTLINE_ROUNDED,
                                size=17,
                                color=SUCCESS,
                            ),
                            ft.Text(
                                reason,
                                size=14,
                                color=TEXT_SECONDARY,
                                expand=True,
                            ),
                        ],
                    ),
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                )
                for reason in recommendation.reasons
            ],
        )

        comparison_control = self._build_item_comparison(
            current_item_name,
            recommendation.item,
        )

        catalog_item = self.journey_item_by_name.get(
            self._normalize_item_name(recommendation.item)
        )
        checklist_available = catalog_item is not None
        checklist_item_id = (
            str(catalog_item.get("id", "")).strip()
            if catalog_item is not None
            else ""
        )
        already_on_checklist = (
            bool(checklist_item_id)
            and self._journey_checklist_contains_item(checklist_item_id)
        )

        action_controls: list[ft.Control] = [
            ft.Button(
                content="Add to Pokémon",
                disabled=self._recommendation_target_record() is None,
                tooltip="Move this Pokémon to your active party first." if self._recommendation_target_record() is None else None,
                icon=ft.Icons.CATCHING_POKEMON_ROUNDED,
                bgcolor=PRIMARY_BLUE,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=(
                    lambda event, item_name=recommendation.item:
                    self._request_add_recommended_item_to_pokemon(
                        event,
                        item_name,
                    )
                ),
            ),
            ft.Button(
                content=(
                    "Already in Journey Checklist"
                    if already_on_checklist
                    else "Add to Journey Checklist"
                ),
                icon=(
                    ft.Icons.CHECK_CIRCLE_ROUNDED
                    if already_on_checklist
                    else ft.Icons.PLAYLIST_ADD_CHECK_ROUNDED
                ),
                disabled=(
                    not checklist_available or already_on_checklist
                ),
                tooltip=(
                    "This item is already in the Journey Checklist."
                    if already_on_checklist
                    else (
                        None
                        if checklist_available
                        else (
                            "This item is not yet available in the "
                            "Journey item catalog."
                        )
                    )
                ),
                on_click=(
                    (
                        lambda event, item_name=recommendation.item:
                        self._add_recommended_item_to_checklist(
                            event,
                            item_name,
                        )
                    )
                    if checklist_available and not already_on_checklist
                    else None
                ),
            ),
        ]

        return ft.Container(
            content=ft.Column(
                controls=cast(
                    list[ft.Control],
                    [
                        self._build_item_identity(
                            recommendation.item,
                            sprite_size=38,
                            text_size=19,
                        ),
                        ft.Text(
                            recommendation.description,
                            size=TEXT_SIZE_BODY,
                            color=TEXT_SECONDARY,
                        ),
                        ft.Text(
                            "Why this item?",
                            size=14,
                            weight=ft.FontWeight.BOLD,
                            color=TEXT_PRIMARY,
                        ),
                        *reason_controls,
                        *(
                            [comparison_control]
                            if comparison_control is not None
                            else []
                        ),
                        ft.Row(
                            controls=action_controls,
                            spacing=10,
                            run_spacing=10,
                            wrap=True,
                        ),
                        ft.Text(
                            (
                                "Adding an item to a Pokémon updates the Team Editor. "
                                "Remember to click Save Team to keep the change."
                            ),
                            size=12,
                            color=TEXT_MUTED,
                            italic=True,
                        ),
                    ],
                ),
                spacing=9,
            ),
            padding=16,
            bgcolor=PRIMARY_BLUE_SOFT,
            border=ft.Border.all(
                1,
                BORDER_DEFAULT,
            ),
            border_radius=12,
        )


    def _request_add_recommended_item_to_pokemon(
        self,
        event: ft.Event[ft.Button],
        item_name: str,
    ) -> None:
        """Add a recommendation, confirming replacement when necessary."""

        del event
        target = self._recommendation_target_record()
        if target is None:
            return

        current_item = str(target.get("Held Item") or "").strip()
        normalized_current = self._normalize_item_name(current_item)
        normalized_new = self._normalize_item_name(item_name)

        if normalized_current == normalized_new:
            return

        self._pending_recommended_item = item_name
        self.page.pop_dialog()

        if normalized_current not in {"", "none", "—", "-"}:
            pokemon_name = str(
                target.get("Pokemon") or "this Pokémon"
            )
            dialog = ft.AlertDialog()
            dialog.modal = True
            dialog.title = ft.Text(
                f"Replace {current_item}?",
                weight=ft.FontWeight.BOLD,
            )
            dialog.content = ft.Column(
                controls=[
                    ft.Text(
                        (
                            f"{pokemon_name} is currently holding {current_item}. "
                            f"Replace it with {item_name} in the Team Editor?"
                        ),
                        color=TEXT_SECONDARY,
                    ),
                    ft.Text(
                        (
                            "This updates the Team Editor only. "
                            "Remember to click Save Team to keep the change."
                        ),
                        size=12,
                        color=TEXT_MUTED,
                        italic=True,
                    ),
                ],
                spacing=10,
                tight=True,
            )
                
            dialog.actions = [
                ft.Button(
                    content="Cancel",
                    on_click=self._cancel_recommended_item_change,
                ),
                ft.Button(
                    content="Replace Item",
                    icon=ft.Icons.SWAP_HORIZ_ROUNDED,
                    bgcolor=PRIMARY_BLUE,
                    color=TEXT_PRIMARY,
                    icon_color=TEXT_PRIMARY,
                    on_click=self._confirm_recommended_item_change,
                ),
            ]
            dialog.actions_alignment = ft.MainAxisAlignment.END
            self.page.show_dialog(dialog)
            return

        self._apply_recommended_item_to_working_record(item_name)


    def _cancel_recommended_item_change(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        del event
        self._pending_recommended_item = None
        self.page.pop_dialog()
        self.page.update()


    def _confirm_recommended_item_change(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        del event
        item_name = self._pending_recommended_item
        self._pending_recommended_item = None
        self.page.pop_dialog()
        if item_name:
            self._apply_recommended_item_to_working_record(item_name)


    async def _dismiss_held_item_added_dialog(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Close the confirmation and return to the Team Editor to save."""

        del event

        self.page.pop_dialog()
        self.page.update()

        await self._scroll_to_team_editor(
            offset=350,
            delay=0.05,
        )


    def _close_item_recommendations(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Close the held-item recommendation dialog."""

        del event
        self._recommendation_target_source = None
        self._recommendation_target_index = None
        self._pending_recommended_item = None
        self.page.pop_dialog()
        self.page.update()


    def _open_item_recommendations(self, recommendation_record, items_data):
        recommendations = recommend_held_items(
            pokemon=recommendation_record,
            moves_data=self.moves_data,
            items_data=items_data,
            gen9=self.app_state.game in {"Scarlet", "Violet"},
        )

        current_item_name = str(
            recommendation_record.get("Held Item") or ""
        ).strip()
        equipped_item = self._normalize_item_name(
            current_item_name
        )
        if equipped_item in {"", "none", "—", "-"}:
            equipped_item = ""
            current_item_name = ""

        if equipped_item:
            recommendations = [
                recommendation
                for recommendation in recommendations
                if self._normalize_item_name(
                    recommendation.item
                ) != equipped_item
            ]

        pokemon_name = str(
            recommendation_record.get("Pokemon")
            or "this Pokémon"
        )

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(
                    "Suggested Held Items",
                    weight=ft.FontWeight.BOLD,
                    font_family=FONT_FAMILY_HEADER,
                    color=TEXT_PRIMARY,
                ),
                content=ft.Container(
                    content=self._build_item_recommendation_content(
                        pokemon_name,
                        recommendations,
                        current_item_name=current_item_name,
                        had_equipped_item=bool(equipped_item),
                    ),
                    width=620,
                    height=520,
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.Button(
                            content="Close",
                            on_click=self._close_item_recommendations,
                        ),
                    ],
                ),
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )


    def _show_held_item_added_dialog(self, item_name, pokemon_name):
        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Held Item Added",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Text(
            (
                f"{item_name} has been given to {pokemon_name} to hold. "
                'Please be sure to click "Save Team" to send the '
                "updated information to the Battle Compass."
            ),
            color=TEXT_SECONDARY,
        )
        dialog.actions = [
            ft.Button(
            content="Got It",
            on_click=self._dismiss_held_item_added_dialog,
        )
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END

        self.page.show_dialog(dialog)

