"""Shared texture tiles for both My Team views; tile clicks inspect, never mutate."""
from __future__ import annotations
import flet as ft
from ui.theme import BORDER_DEFAULT, PRIMARY_BLUE, SURFACE_RAISED, TEXT_MUTED, TEXT_PRIMARY, TEXT_SECONDARY
from engine.party_box_identity import saved_member_location


def box_tiles(records, *, image, label, selected, inspect):
    if not records:
        return ft.Text('No Pokémon are currently boxed.', color=TEXT_MUTED, italic=True)
    tiles = []
    for row in records:
        active = selected(row)
        tiles.append(ft.Container(
            content=ft.Column([
                image(row, 75),
                ft.Text(label(row), weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY,
                    text_align=ft.TextAlign.CENTER, size=13),
                ft.Text(f'Lv. {row.get("Level") or "—"}', color=TEXT_SECONDARY, size=12),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=3),
            padding=9, width=146, bgcolor=SURFACE_RAISED, border_radius=10,
            border=ft.Border.all(2 if active else 1, PRIMARY_BLUE if active else BORDER_DEFAULT),
            on_click=lambda e, member=row: inspect(member)))
    return ft.Row(tiles, wrap=True, spacing=8, run_spacing=8)
