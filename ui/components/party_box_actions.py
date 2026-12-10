"""Shared Gen VIII/IX party and Box management dialogs.

Views supply working_team/working_box, artwork and refresh hooks. All changes
are draft-only; the existing view-specific Save Team remains the persistence boundary.
"""
from __future__ import annotations
from typing import cast
from engine.party_box_identity import reordered_party
import flet as ft
from ui.theme import (BORDER_DEFAULT, PRIMARY_BLUE, PRIMARY_BLUE_SOFT,
    SURFACE_RAISED, TEXT_MUTED, TEXT_PRIMARY, TEXT_SECONDARY)


class PartyBoxActions:
    def _after_box_retrieval(self):
        """Optional view hook for successful retrieval only."""
        pass

    def _team_action_button(self, action, on_click, *, disabled=False):
        """Canonical Gen VIII action styling, shared by both team editors."""
        label, icon, active, inactive = {
            'add': ('Add Pokémon', ft.Icons.ADD_ROUNDED, '#4DA56A', '#315F42'),
            'manage': ('Box / Release Pokémon', ft.Icons.ARCHIVE_OUTLINED, '#73508A', '#4B355A'),
            'save': ('Save Team', ft.Icons.SAVE_OUTLINED, PRIMARY_BLUE, '#355E99'),
            'discard': ('Discard Changes', ft.Icons.UNDO_ROUNDED, '#8B5A5A', '#553A3A'),
        }[action]
        colors = {ft.ControlState.DEFAULT: TEXT_PRIMARY, ft.ControlState.DISABLED: '#B8C1CF'}
        return ft.Button(content=label, icon=icon, on_click=on_click, disabled=disabled,
            style=ft.ButtonStyle(
                bgcolor={ft.ControlState.DEFAULT: active, ft.ControlState.DISABLED: inactive},
                color=colors, icon_color=colors.copy(),
                elevation={ft.ControlState.DEFAULT: 1, ft.ControlState.DISABLED: 0},
            ))

    def _reorder_party_button(self):
        return ft.Button(content="Reorder Party", icon=ft.Icons.SWAP_VERT_ROUNDED,
                         disabled=len(self.working_team) < 2, on_click=self._show_reorder_party_dialog)

    def _show_reorder_party_dialog(self, event=None):
        """Use the same reorder workflow in both games; cancel never edits the draft."""
        if len(self.working_team) < 2:
            return
        original = list(self.working_team)
        order = list(range(len(original)))
        host = ft.Container()

        def shift(position, direction):
            target = position + direction
            if 0 <= target < len(order):
                order[position], order[target] = order[target], order[position]
                render()
                self.page.update()

        def render():
            rows = []
            for position, original_index in enumerate(order):
                pokemon = original[original_index]
                name = pokemon.get('Nickname') or pokemon.get('Pokemon') or 'New Pokémon'
                rows.append(ft.Container(content=ft.Row([
                    self._party_management_artwork(pokemon),
                    ft.Column([ft.Text(f"{position+1}. {name}", weight=ft.FontWeight.BOLD,
                                      color=TEXT_PRIMARY),
                               ft.Text(f"Lv. {pokemon.get('Level') or '—'}", size=13, color=TEXT_MUTED)],
                              spacing=2, expand=True),
                    ft.IconButton(icon=ft.Icons.ARROW_UPWARD_ROUNDED, tooltip='Move up',
                                  disabled=position == 0, on_click=lambda e, i=position: shift(i, -1)),
                    ft.IconButton(icon=ft.Icons.ARROW_DOWNWARD_ROUNDED, tooltip='Move down',
                                  disabled=position == len(order)-1, on_click=lambda e, i=position: shift(i, 1)),
                ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    bgcolor=SURFACE_RAISED, padding=10, border_radius=10,
                    border=ft.Border.all(1, BORDER_DEFAULT)))
            host.content = ft.Column([
                ft.Text('Use the arrows to change your active party order. Click Apply Order, then Save Team to keep your changes.',
                        color=TEXT_SECONDARY, size=14), *rows], spacing=8, scroll=ft.ScrollMode.AUTO)

        def apply(event):
            self.page.pop_dialog()
            # Reject stale dialogs if an independent action replaced a draft record.
            if len(self.working_team) != len(original) or any(a is not b for a,b in zip(self.working_team, original)):
                return
            if order != list(range(len(original))):
                self.working_team[:] = reordered_party(original, order)
                self._refresh_after_box_action()
            self.page.update()

        render()
        self.page.show_dialog(ft.AlertDialog(modal=True,
            title=ft.Text('Reorder Party', weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            content=ft.Container(content=host, width=560, height=480),
            actions=[ft.Button(content='Cancel', on_click=lambda e: self.page.pop_dialog()),
                     ft.Button(content='Apply Order', icon=ft.Icons.CHECK_ROUNDED,
                               bgcolor=PRIMARY_BLUE, color=TEXT_PRIMARY, icon_color=TEXT_PRIMARY, on_click=apply)],
            actions_alignment=ft.MainAxisAlignment.END))

    def _show_party_management_dialog(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Open the active-party management dialog."""

        del event

        self.party_management_selected_index = None

        self.box_pokemon_button = ft.Button(
            content="Box Pokémon",
            icon=ft.Icons.ARCHIVE_OUTLINED,
            disabled=True,
            on_click=self._request_box_selected_pokemon,
        )

        self.release_pokemon_button = ft.Button(
            content="Release Pokémon",
            icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
            disabled=True,
            color="#FCA5A5",
            icon_color="#FCA5A5",
            on_click=self._request_release_selected_pokemon,
        )

        self.party_management_host.content = (
            self._build_party_management_content()
        )

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(
                    "Box / Release Pokémon",
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                content=ft.Container(
                    content=self.party_management_host,
                    width=560,
                    height=480,
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.Button(
                            content="Cancel",
                            on_click=self._close_party_management_dialog,
                        ),
                        self.box_pokemon_button,
                        self.release_pokemon_button,
                    ],
                ),
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )


    def _build_party_management_content(
        self,
    ) -> ft.Control:
        """Build the selectable active-party list."""

        controls = cast(
            list[ft.Control],
            [
                ft.Text(
                    (
                        "Choose a Pokémon from your active party. "
                        "Boxing or releasing it removes it from the "
                        "current team after confirmation."
                    ),
                    size=14,
                    color=TEXT_SECONDARY,
                ),
            ],
        )

        controls.extend(
            self._build_party_member_row(
                index,
                pokemon,
            )
            for index, pokemon in enumerate(
                self.working_team
            )
        )

        if len(self.working_team) <= 1:
            controls.append(
                ft.Container(
                    content=ft.Text(
                        (
                            "Your Journey must always contain at "
                            "least one Pokémon."
                        ),
                        size=14,
                        color="#FFE5A3",
                        text_align=ft.TextAlign.CENTER,
                    ),
                    padding=12,
                    bgcolor="#3B3017",
                    border_radius=10,
                    alignment=ft.Alignment.CENTER,
                )
            )

        return ft.Column(
            controls=controls,
            spacing=10,
            tight=True,
            scroll=ft.ScrollMode.AUTO,
        )


    def _build_party_member_row(
        self,
        index: int,
        pokemon: dict,
    ) -> ft.Control:
        """Build one selectable Pokémon row."""

        pokemon_name = str(
            pokemon.get("Pokemon")
            or f"Team Slot {index + 1}"
        )

        sprite = self._party_management_artwork(pokemon)

        is_selected = (
            index
            == self.party_management_selected_index
        )

        return ft.Container(
            content=ft.Row(
                controls=cast(
                    list[ft.Control],
                    [
                        sprite,
                        ft.Column(
                            controls=cast(
                                list[ft.Control],
                                [
                                    ft.Text(
                                        f"{index + 1}. {pokemon.get('Nickname') or pokemon_name}",
                                        size=17,
                                        weight=ft.FontWeight.BOLD,
                                        color=TEXT_PRIMARY,
                                    ),
                                    ft.Text(
                                        (
                                            f"Lv. "
                                            f"{pokemon.get('Level', '—')}"
                                        ),
                                        size=13,
                                        color=TEXT_MUTED,
                                    ),
                                ],
                            ),
                            spacing=2,
                            expand=True,
                        ),
                        ft.Icon(
                            (
                                ft.Icons.CHECK_CIRCLE_ROUNDED
                                if is_selected
                                else ft.Icons.CIRCLE_OUTLINED
                            ),
                            size=22,
                            color=(
                                PRIMARY_BLUE
                                if is_selected
                                else TEXT_MUTED
                            ),
                        ),
                    ],
                ),
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=12,
            bgcolor=(
                PRIMARY_BLUE_SOFT
                if is_selected
                else SURFACE_RAISED
            ),
            border=ft.Border.all(
                1,
                (
                    PRIMARY_BLUE
                    if is_selected
                    else BORDER_DEFAULT
                ),
            ),
            border_radius=12,
            on_click=(
                lambda event, selected_index=index:
                self._select_party_member(
                    event,
                    selected_index,
                )
            ),
        )


    def _select_party_member(
        self,
        event: ft.Event[ft.Container],
        selected_index: int,
    ) -> None:
        """Select one Pokémon for boxing or release."""

        del event

        self.party_management_selected_index = (
            selected_index
        )

        self.party_management_host.content = (
            self._build_party_management_content()
        )

        actions_enabled = (
            len(self.working_team) > 1
        )

        if self.box_pokemon_button is not None:
            self.box_pokemon_button.disabled = (
                not actions_enabled
            )

        if self.release_pokemon_button is not None:
            self.release_pokemon_button.disabled = (
                not actions_enabled
            )

        self.page.update()


    def _request_box_selected_pokemon(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Ask for confirmation before boxing the selected Pokémon."""

        del event
        self._show_remove_confirmation(
            action="box",
        )


    def _request_release_selected_pokemon(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Ask for confirmation before releasing the selected Pokémon."""

        del event
        self._show_remove_confirmation(
            action="release",
        )


    def _show_remove_confirmation(
        self,
        *,
        action: str,
    ) -> None:
        """Show a confirmation dialog for a party-removal action."""

        selected_index = (
            self.party_management_selected_index
        )

        if (
            selected_index is None
            or selected_index < 0
            or selected_index >= len(self.working_team)
            or len(self.working_team) <= 1
        ):
            return

        pokemon_name = str(
            self.working_team[
                selected_index
            ].get("Pokemon")
            or f"Team Slot {selected_index + 1}"
        )

        self.page.pop_dialog()

        self.pending_party_action = action

        if action == "box":
            title = f"Box {pokemon_name}?"
            message = (
                f"{pokemon_name} will move from your active party "
                "to My Box when you save the team."
            )
            confirm_label = "Box Pokémon"
            confirm_icon = ft.Icons.ARCHIVE_OUTLINED
            confirm_color = PRIMARY_BLUE
        else:
            title = f"Release {pokemon_name}?"
            message = (
                f"This removes {pokemon_name} from your Journey. "
                "This action cannot currently be undone after "
                "the team is saved."
            )
            confirm_label = "Release Pokémon"
            confirm_icon = ft.Icons.DELETE_OUTLINE_ROUNDED
            confirm_color = "#B94A55"

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(
                    title,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                content=ft.Text(
                    message,
                    size=15,
                    color=TEXT_SECONDARY,
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.Button(
                            content="Cancel",
                            on_click=self._cancel_remove_confirmation,
                        ),
                        ft.Button(
                            content=confirm_label,
                            icon=confirm_icon,
                            bgcolor=confirm_color,
                            color=TEXT_PRIMARY,
                            icon_color=TEXT_PRIMARY,
                            on_click=self._confirm_remove_pokemon,
                        ),
                    ],
                ),
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )


    def _confirm_remove_pokemon(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Remove the selected Pokémon from the working party."""

        del event

        selected_index = (
            self.party_management_selected_index
        )

        if (
            selected_index is None
            or selected_index < 0
            or selected_index >= len(self.working_team)
            or len(self.working_team) <= 1
        ):
            self.page.pop_dialog()
            self.page.update()
            return

        pokemon = self.working_team.pop(selected_index)
        if self.pending_party_action == "box":
            self.working_box.append(pokemon)

        self.pending_party_action = None
        self.party_management_selected_index = None
        self.page.pop_dialog()
        self._refresh_after_box_action()

    def _cancel_remove_confirmation(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Cancel a pending box or release action."""

        del event

        self.party_management_selected_index = None
        self.pending_party_action = None
        self.page.pop_dialog()
        self.page.update()


    def _close_party_management_dialog(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Close the party-management dialog."""

        del event

        self.party_management_selected_index = None
        self.pending_party_action = None
        self.page.pop_dialog()
        self.page.update()


    def _request_move_boxed_to_party(self, event=None) -> None:
        """Ask which boxed Pokémon should move to the active party."""

        if not self.working_box:
            return

        self.pending_box_index = None
        self.pending_swap_party_index = None

        controls: list[ft.Control] = [
            ft.Text(
                "Choose the boxed Pokémon you want to move to the active party.",
                color=TEXT_SECONDARY,
            )
        ]

        for index, pokemon in enumerate(self.working_box):
            pokemon_name = str(
                pokemon.get("Pokemon")
                or f"Box Slot {index + 1}"
            )
            controls.append(
                ft.Button(
                    content=(
                        f"{index + 1}. {pokemon.get('Nickname') or pokemon_name} · "
                        f"Lv. {pokemon.get('Level', '—')}"
                    ),
                    on_click=(
                        lambda event, box_index=index:
                        self._select_boxed_for_party(
                            event,
                            box_index,
                        )
                    ),
                )
            )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Move to Party",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Container(width=460, height=360, content=ft.Column(
            controls=controls, spacing=10, scroll=ft.ScrollMode.AUTO,
        ))
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=self._cancel_box_action,
            )
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)


    def _select_boxed_for_party(
        self,
        event: ft.Event[ft.Button],
        box_index: int,
    ) -> None:
        """Continue the move flow after a boxed Pokémon is chosen."""

        del event

        if box_index < 0 or box_index >= len(self.working_box):
            return

        self.pending_box_index = box_index
        self.page.pop_dialog()

        if len(self.working_team) < 6:
            self._show_open_slot_move_confirmation()
            return

        self._show_party_swap_selection()


    def _show_open_slot_move_confirmation(self) -> None:
        """Confirm moving a boxed Pokémon into an open party slot."""

        if self.pending_box_index is None:
            return

        pokemon_name = str(
            self.working_box[self.pending_box_index].get("Pokemon")
            or "this Pokémon"
        )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            f"Move {pokemon_name} to the party?",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Text(
            (
                f"{pokemon_name} will move from My Box to the active party "
                "when you save the team."
            ),
            color=TEXT_SECONDARY,
        )
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=self._cancel_box_action,
            ),
            ft.Button(
                content="Move to Party",
                icon=ft.Icons.SWAP_HORIZ_ROUNDED,
                bgcolor=PRIMARY_BLUE,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=self._confirm_move_to_open_slot,
            ),
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)


    def _confirm_move_to_open_slot(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Move the chosen boxed Pokémon into the working party."""

        del event

        if self.pending_box_index is None:
            self.page.pop_dialog()
            return

        if (
            self.pending_box_index < 0
            or self.pending_box_index >= len(self.working_box)
            or len(self.working_team) >= 6
        ):
            self._cancel_box_action()
            return

        pokemon = self.working_box.pop(self.pending_box_index)
        self.working_team.append(pokemon)

        self.pending_box_index = None
        self.pending_swap_party_index = None
        self.page.pop_dialog()
        self._refresh_after_box_action()
        self._after_box_retrieval()


    def _show_party_swap_selection(self) -> None:
        """Ask which party Pokémon should be boxed during a full-party swap."""

        if self.pending_box_index is None:
            return

        incoming_name = str(
            self.working_box[self.pending_box_index].get("Pokemon")
            or "this Pokémon"
        )

        controls: list[ft.Control] = [
            ft.Text(
                (
                    f"Your party is full. Choose the party Pokémon that should "
                    f"move to My Box so {incoming_name} can join."
                ),
                color=TEXT_SECONDARY,
            )
        ]

        for index, pokemon in enumerate(self.working_team):
            pokemon_name = str(
                pokemon.get("Pokemon")
                or f"Team Slot {index + 1}"
            )
            controls.append(
                ft.Button(
                    content=(
                        f"{index + 1}. {pokemon.get('Nickname') or pokemon_name} · "
                        f"Lv. {pokemon.get('Level', '—')}"
                    ),
                    on_click=(
                        lambda event, party_index=index:
                        self._select_party_swap_target(
                            event,
                            party_index,
                        )
                    ),
                )
            )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Choose a party Pokémon",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Container(width=460, height=360, content=ft.Column(
            controls=controls, spacing=10, scroll=ft.ScrollMode.AUTO,
        ))
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=self._cancel_box_action,
            )
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)


    def _select_party_swap_target(
        self,
        event: ft.Event[ft.Button],
        party_index: int,
    ) -> None:
        """Show a final confirmation for a Box/party swap."""

        del event

        if (
            self.pending_box_index is None
            or party_index < 0
            or party_index >= len(self.working_team)
        ):
            return

        self.pending_swap_party_index = party_index
        self.page.pop_dialog()

        incoming_name = str(
            self.working_box[self.pending_box_index].get("Pokemon")
            or "the boxed Pokémon"
        )
        outgoing_name = str(
            self.working_team[party_index].get("Pokemon")
            or "the party Pokémon"
        )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            f"Swap {incoming_name} and {outgoing_name}?",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Text(
            (
                f"{incoming_name} will join the active party and "
                f"{outgoing_name} will move to My Box when you save the team."
            ),
            color=TEXT_SECONDARY,
        )
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=self._cancel_box_action,
            ),
            ft.Button(
                content="Confirm Swap",
                icon=ft.Icons.SWAP_HORIZ_ROUNDED,
                bgcolor=PRIMARY_BLUE,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=self._confirm_box_party_swap,
            ),
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)


    def _confirm_box_party_swap(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Apply the confirmed Box/party swap to the working state."""

        del event

        if (
            self.pending_box_index is None
            or self.pending_swap_party_index is None
            or self.pending_box_index < 0
            or self.pending_box_index >= len(self.working_box)
            or self.pending_swap_party_index < 0
            or self.pending_swap_party_index >= len(self.working_team)
        ):
            self._cancel_box_action()
            return

        incoming = self.working_box[self.pending_box_index]
        outgoing = self.working_team[self.pending_swap_party_index]

        self.working_team[self.pending_swap_party_index] = incoming
        self.working_box[self.pending_box_index] = outgoing

        self.pending_box_index = None
        self.pending_swap_party_index = None
        self.page.pop_dialog()
        self._refresh_after_box_action()
        self._after_box_retrieval()


    def _request_release_boxed(self, event=None) -> None:
        """Ask which boxed Pokémon should be released."""

        if not self.working_box:
            return

        self.pending_box_index = None
        self.pending_swap_party_index = None

        controls: list[ft.Control] = [
            ft.Text(
                "Choose the boxed Pokémon you want to release.",
                color=TEXT_SECONDARY,
            )
        ]

        for index, pokemon in enumerate(self.working_box):
            pokemon_name = str(
                pokemon.get("Pokemon")
                or f"Box Slot {index + 1}"
            )
            controls.append(
                ft.Button(
                    content=(
                        f"{index + 1}. {pokemon.get('Nickname') or pokemon_name} · "
                        f"Lv. {pokemon.get('Level', '—')}"
                    ),
                    on_click=(
                        lambda event, box_index=index:
                        self._select_boxed_for_release(
                            event,
                            box_index,
                        )
                    ),
                )
            )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Release a Boxed Pokémon",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Container(width=460, height=360, content=ft.Column(
            controls=controls, spacing=10, scroll=ft.ScrollMode.AUTO,
        ))
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=self._cancel_box_action,
            )
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)


    def _select_boxed_for_release(
        self,
        event: ft.Event[ft.Button],
        box_index: int,
    ) -> None:
        """Confirm release after a boxed Pokémon is chosen."""

        del event

        if box_index < 0 or box_index >= len(self.working_box):
            return

        self.pending_box_index = box_index
        self.page.pop_dialog()

        pokemon_name = str(
            self.working_box[box_index].get("Pokemon")
            or "this Pokémon"
        )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            f"Release {pokemon_name}?",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Text(
            (
                f"This removes {pokemon_name} from the current Journey when "
                "you save the team. This cannot be undone after saving."
            ),
            color=TEXT_SECONDARY,
        )
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=self._cancel_box_action,
            ),
            ft.Button(
                content="Release",
                icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                bgcolor="#B94A55",
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=self._confirm_release_boxed,
            ),
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)


    def _confirm_release_boxed(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Remove the confirmed Pokémon from the working Box."""

        del event

        if (
            self.pending_box_index is None
            or self.pending_box_index < 0
            or self.pending_box_index >= len(self.working_box)
        ):
            self._cancel_box_action()
            return

        self.working_box.pop(self.pending_box_index)
        self.pending_box_index = None
        self.pending_swap_party_index = None
        self.page.pop_dialog()
        self._refresh_after_box_action()


    def _cancel_box_action(
        self,
        event: ft.Event[ft.Button] | None = None,
    ) -> None:
        """Cancel any pending Box move, swap, or release action."""

        del event
        self.pending_box_index = None
        self.pending_swap_party_index = None
        self.page.pop_dialog()
        self.page.update()

