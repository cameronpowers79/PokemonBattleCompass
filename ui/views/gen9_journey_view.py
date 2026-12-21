"""Paldea's independently earned badges and their celebration dialog."""
import asyncio

import flet as ft

from engine.gen9_acquisition import SV_CATCH_THRESHOLD_BY_BADGES
from engine.paldea_progress import BADGES, GYMS, SQUADS, TITANS, gym_progress, titan_labels, traversal_unlocks
from ui.constants import ASSETS_DIR
from ui.theme import (
    BORDER_DEFAULT, CARD_RADIUS, CONTENT_MAX_WIDTH, DANGER, FONT_FAMILY_HEADER,
    PRIMARY_BLUE_LIGHT, SUCCESS, SURFACE, SURFACE_RAISED, TEXT_PRIMARY, TEXT_SECONDARY, WARNING,
)

BADGE_TYPES = {
    "cortondo": "bug", "artazon": "grass", "levincia": "electric", "cascarrafa": "water",
    "medali": "normal", "montenevera": "ghost", "alfornada": "psychic", "glaseado": "ice",
    "stony_cliff": "rock", "open_sky": "flying", "lurking_steel": "steel",
    "quaking_earth": "ground", "false_dragon": "dragon",
    "segin": "dark", "schedar": "fire", "navi": "poison", "ruchbah": "fairy", "caph": "fighting",
}


def badge_source(key):
    group = "gym" if key in GYMS else "titan" if key in TITANS else "star"
    src = f"badges/Gen 9/{group}-{BADGE_TYPES[key]}-badge.png"
    if key == "alfornada" and not (ASSETS_DIR / src).is_file():
        alternate = "badges/Gen 9/gym-pyschic-badge.png"
        if (ASSETS_DIR / alternate).is_file():
            return alternate
    return src


def badge_name(key):
    group = "Gym" if key in GYMS else "Titan" if key in TITANS else "Star"
    return f"{BADGE_TYPES[key].title()} {group} Badge"


def _celebrate(page, key, src, detail, finish):
    """Keep the animated controls local so an early Continue cannot affect a later badge."""
    size = 250
    badge = ft.Container(
        content=ft.Image(src=src, width=size, height=size, fit=ft.BoxFit.CONTAIN,
                         semantics_label=badge_name(key)),
        opacity=0.0, scale=0.72, animate_opacity=ft.Animation(260, ft.AnimationCurve.EASE_OUT),
        animate_scale=ft.Animation(360, ft.AnimationCurve.EASE_OUT_BACK),
    )
    shine = ft.Container(
        content=ft.Image(src=src, width=size, height=size, fit=ft.BoxFit.CONTAIN,
                         color=ft.Colors.WHITE, color_blend_mode=ft.BlendMode.SRC_IN),
        opacity=0.0, animate_opacity=ft.Animation(180, ft.AnimationCurve.EASE_IN_OUT),
    )
    sparkles = [
        ft.Container(content=ft.Icon(ft.Icons.AUTO_AWESOME_ROUNDED, size=width, color=ft.Colors.AMBER_200),
                     left=x, top=y, opacity=0.0, scale=0.55,
                     animate_opacity=ft.Animation(180, ft.AnimationCurve.EASE_IN_OUT),
                     animate_scale=ft.Animation(220, ft.AnimationCurve.EASE_OUT_BACK))
        for x, y, width in [(4, 40, 26), (210, 15, 22), (225, 177, 24), (14, 197, 20),
                            (82, 0, 16), (173, 221, 17)]
    ]
    dialog = ft.AlertDialog(modal=True)
    dialog.title = ft.Text("Congratulations!", text_align=ft.TextAlign.CENTER,
                           weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)
    dialog.content = ft.Column([
        ft.Stack([badge, shine, *sparkles], width=size, height=size, clip_behavior=ft.ClipBehavior.NONE),
        ft.Text(f"You earned the {badge_name(key)}!", size=20, weight=ft.FontWeight.BOLD,
                color=TEXT_PRIMARY, text_align=ft.TextAlign.CENTER),
        ft.Text(detail, size=15, color=TEXT_SECONDARY, text_align=ft.TextAlign.CENTER),
    ], width=370, tight=True, spacing=14, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
       scroll=ft.ScrollMode.AUTO)

    async def close(event):
        if dialog.open:
            page.pop_dialog()

    dialog.actions = [ft.Button(content="Continue", on_click=close)]
    dialog.actions_alignment = ft.MainAxisAlignment.CENTER
    dialog.on_dismiss = finish

    async def animate():
        await asyncio.sleep(0.08)
        if not dialog.open:
            return
        badge.opacity = badge.scale = 1.0
        for star in sparkles:
            star.opacity = star.scale = 1.0
        page.update()
        await asyncio.sleep(0.34)
        if not dialog.open:
            return
        shine.opacity = 0.38
        page.update()
        await asyncio.sleep(0.22)
        if dialog.open:
            shine.opacity = 0.0
            for star in sparkles:
                star.opacity = 0.0
                star.scale = 0.72
            page.update()

    page.show_dialog(dialog)
    page.run_task(animate)


# Ten badge slots across the desktop card (4 Gyms, 3 Titans, 3 squads).
BADGE_SIZE = 90
BADGE_GAP = 6
GROUP_GAP = 8
GROUP_PADDING = 8
WIDE_TRACKER = 1040


def build_paldea_journey(page, app_state, actions, *, on_progress_changed=None):
    ride = "Koraidon" if app_state.game == "Scarlet" else "Miraidon"
    paths = (
        ("Victory Road", GYMS, PRIMARY_BLUE_LIGHT),
        ("Path of Legends", titan_labels(app_state.game), WARNING),
        ("Starfall Street", SQUADS, "#C5A3FF"),
    )
    images, buttons, undo, counts, bars = {}, {}, {}, {}, {}
    total = ft.Text(size=19, color=SUCCESS, weight=ft.FontWeight.BOLD)
    catching = ft.Text(size=13, color=TEXT_SECONDARY)
    travel = ft.Text(size=13, color=TEXT_SECONDARY)
    status = ft.Text(size=13, color=DANGER, visible=False)
    busy = False

    def refresh():
        badges = app_state.paldea_badges
        missing = app_state.earned_badges - gym_progress(badges)[0]
        total.value = f"{len(badges) + missing} / {len(BADGES)} badges"
        for title, entries, accent in paths:
            count = app_state.earned_badges if entries is GYMS else len(entries.keys() & badges)
            counts[title].value = f"{count} / {len(entries)}"
            bars[title].value = count / len(entries)
            for key in entries:
                earned = key in badges
                images[key].opacity = 1.0 if earned else 0.28
                buttons[key].visible = not earned
                undo[key].visible = earned
        level = SV_CATCH_THRESHOLD_BY_BADGES[app_state.earned_badges]
        catching.value = (f"Catch & obedience · Lv. {level}" if level < 100 else
                          "Catch & obedience · All levels")
        catching.tooltip = ("Pokémon caught at or below this level obey you. "
                            "Higher-level catches are still possible." if level < 100
                            else "All eight Gym badges earned.")
        if missing:
            catching.value += f"  Select {missing} previously earned Gym badge(s) to identify them."
        unlocked = traversal_unlocks(badges)
        names = [ability.replace("_", " ").title() for _, ability in TITANS.values() if ability in unlocked]
        travel.value = f"{ride} · " + (" / ".join(names) if names else "No Titan upgrades yet")

    async def finish(event):
        nonlocal busy
        refresh()
        if on_progress_changed is not None:
            on_progress_changed()
        busy = False
        page.update()

    async def toggle(event):
        nonlocal busy
        if busy:
            return
        key, earn = event.control.data
        if earn == (key in app_state.paldea_badges):
            return
        busy = True
        try:
            ok = await app_state.set_paldea_badge(key, earn)
        except Exception:
            ok = False
        status.visible = not ok
        status.value = "" if ok else "Couldn’t save badge progress. Please try again."
        if not ok or not earn:
            await finish(event)
            return
        if key in GYMS:
            level = SV_CATCH_THRESHOLD_BY_BADGES[app_state.earned_badges]
            detail = f"Catch & obedience · Lv. {level}" if level < 100 else "Catch & obedience · All levels"
        elif key in TITANS:
            detail = f"{ride} unlocked {TITANS[key][1].replace('_', ' ').title()}!"
        else:
            count = len(SQUADS.keys() & app_state.paldea_badges)
            detail = f"Starfall Street · {count} of 5 squads defeated"
        _celebrate(page, key, images[key].src, detail, finish)

    cards = []
    for title, entries, accent in paths:
        counts[title] = ft.Text(color=accent, size=14, weight=ft.FontWeight.BOLD)
        bars[title] = ft.ProgressBar(color=accent, bgcolor=BORDER_DEFAULT, height=3)
        tiles = []
        for key, label in entries.items():
            hint = f"{badge_name(key)} · {label}"
            caption = label.split(" · ")[1 if entries is SQUADS else 0]
            if key == "false_dragon":
                caption = "False Dragon"
            images[key] = ft.Image(src=badge_source(key), width=BADGE_SIZE, height=BADGE_SIZE,
                                   fit=ft.BoxFit.CONTAIN, semantics_label=hint,
                                   animate_opacity=ft.Animation(300, ft.AnimationCurve.EASE_OUT))
            buttons[key] = ft.Button(
                content=ft.Text("I've earned\nthis badge!", size=13, color=TEXT_PRIMARY,
                                text_align=ft.TextAlign.CENTER, weight=ft.FontWeight.BOLD),
                width=BADGE_SIZE, height=BADGE_SIZE, data=(key, True), tooltip=hint,
                style=ft.ButtonStyle(shape=ft.CircleBorder(), padding=0,
                                     bgcolor="#26000000", overlay_color="#25FFFFFF"),
                elevation=0, on_click=toggle,
            )
            undo[key] = ft.IconButton(
                icon=ft.Icons.UNDO_ROUNDED, tooltip=f"Undo · {hint}", data=(key, False),
                icon_size=16, icon_color=SUCCESS, bgcolor=SURFACE, padding=0,
                width=26, height=26, right=0, bottom=0, on_click=toggle,
            )
            face = ft.Stack([images[key], buttons[key], undo[key]],
                            width=BADGE_SIZE, height=BADGE_SIZE, alignment=ft.Alignment.CENTER)
            tiles.append(ft.Column([
                face, ft.Text(caption, size=12, color=TEXT_SECONDARY, tooltip=hint,
                              text_align=ft.TextAlign.CENTER),
            ], width=BADGE_SIZE, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=1))
        # A wrapped row keeps the badges together even when extra space is available.
        span: ft.ResponsiveNumber = {"xs": 10, "sm": 10, "lg": 4} if entries is GYMS else {"xs": 10, "sm": 5, "lg": 3}
        cards.append(ft.Container(content=ft.Column([
            ft.Row([ft.Text(title, size=17, font_family=FONT_FAMILY_HEADER,
                            color=TEXT_PRIMARY, expand=True), counts[title]]),
            bars[title],
            ft.Row(tiles, alignment=ft.MainAxisAlignment.CENTER, wrap=True,
                   spacing=BADGE_GAP, run_spacing=BADGE_GAP),
        ], spacing=5), col=span, padding=GROUP_PADDING, bgcolor=SURFACE_RAISED,
            border=ft.Border.all(1, BORDER_DEFAULT), border_radius=CARD_RADIUS))

    refresh()
    return ft.Container(
        width=CONTENT_MAX_WIDTH, padding=12, bgcolor=SURFACE, border_radius=CARD_RADIUS,
        border=ft.Border.all(1, BORDER_DEFAULT),
        content=ft.Column([
            ft.Row([ft.Text("My Journey", size=24, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    total], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
            ft.Row([catching, travel], alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                   wrap=True, spacing=12, run_spacing=3),
            status,
            ft.ResponsiveRow(cards, columns=10, breakpoints={"xs": 0, "sm": 640, "lg": WIDE_TRACKER},
                             spacing=GROUP_GAP, run_spacing=GROUP_GAP),
            ft.Divider(color=BORDER_DEFAULT, height=1), *actions,
        ], spacing=8),
    )
