"""Shared Gen VIII and IX move-override confirmation dialog."""
from __future__ import annotations
import flet as ft
from ui.theme import TEXT_PRIMARY, TEXT_SECONDARY, PRIMARY_BLUE

def show_unverified_move_dialog(page, unverified, on_keep):
    details = [
        ft.Text(
            f"• {pokemon_name}: {move_name}",
            color=TEXT_PRIMARY,
        )
        for _, pokemon_name, move_name in unverified
    ]

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text(
            "Move Could Not Be Verified",
            weight=ft.FontWeight.BOLD,
        ),
        content=ft.Column(
            controls=[
                ft.Text(
                    (
                        "Battle Compass was not able to verify that the "
                        "following Pokémon can learn these moves using its "
                        "supported learnset data:"
                    ),
                    color=TEXT_SECONDARY,
                ),
                *details,
                ft.Text(
                    (
                        "If your Pokémon definitely knows the move — for "
                        "example, through breeding or another supported "
                        "game mechanic — you can keep it."
                    ),
                    color=TEXT_SECONDARY,
                ),
            ],
            spacing=8,
            tight=True,
        ),
        actions=[
            ft.Button(
                content="Go Back",
                on_click=lambda: page.pop_dialog(),
            ),
            ft.Button(
                content="Keep Move",
                icon=ft.Icons.CHECK_ROUNDED,
                bgcolor=PRIMARY_BLUE,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=on_keep,
            ),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.show_dialog(dialog)
