"""Consistent Next Milestone presentation on both Pokémon Details cards."""
import flet as ft

from engine.next_milestone import next_milestone_text
from ui.theme import TEXT_SECONDARY


def next_milestone(pokemon, learnsets, evolution_levels, *, game):
    return ft.Text(
        next_milestone_text(pokemon, learnsets, evolution_levels, game=game),
        size=14,
        color=TEXT_SECONDARY,
        text_align=ft.TextAlign.CENTER,
    )
