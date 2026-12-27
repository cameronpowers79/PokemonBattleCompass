"""My Journey view with persistent badge and objective progression.

Badge, item, and planned-Pokémon changes save immediately. The graphical badge
tracker includes earned-badge celebrations. Map markers use unobstructed,
full-opacity sprites with larger Pokémon rendering and tap details.
"""

from __future__ import annotations

import asyncio
import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any, Awaitable, Callable

import flet as ft
import flet_datatable2 as fdt

from ui.theme import (
    BORDER_DEFAULT,
    CARD_PADDING,
    CARD_RADIUS,
    CONTENT_MAX_WIDTH,
    DANGER,
    PRIMARY_BLUE,
    SUCCESS,
    SURFACE,
    SURFACE_RAISED,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_SIZE_PAGE_TITLE,
    TEXT_SIZE_CARD_TITLE,
    TEXT_SIZE_BODY,
    TEXT_SIZE_BODY_LARGE,
    FONT_FAMILY_HEADER,
)

from ..rendering import get_sprite_src
from ..viewmodels.app_state import AppState
from engine.pokemon_identity import normalized_display_name, regional_choices, REGIONAL_FORMS
from engine.coverage_planning import planned_coverage
from engine.learnsets import supported_strategy_move_names
from ui.components.team_coverage_panel import team_coverage_panel


DATA_DIR = Path(__file__).resolve().parents[2] / "data"

BADGE_LAYERS = [
    ("Grass Badge", "badges/grass_badge.png"),
    ("Water Badge", "badges/water_badge.png"),
    ("Fire Badge", "badges/fire_badge.png"),
    ("Fighting Badge", "badges/fighting_badge.png"),
    ("Fairy Badge", "badges/fairy_badge.png"),
    ("Rock Badge", "badges/rock_badge.png"),
    ("Dark Badge", "badges/dark_badge.png"),
    ("Dragon Badge", "badges/dragon_badge.png"),
]

SHIELD_BADGE_REPLACEMENTS = {
    "Fighting Badge": ("Ghost Badge", "badges/ghost_badge_shield.png"),
    "Rock Badge": ("Ice Badge", "badges/ice_badge_shield.png"),
}

BADGE_IMAGE_SIZE = (781, 779)

BADGE_CROP_BOUNDS = {
    "Grass Badge": (300, 445, 661, 757),
    "Water Badge": (502, 65, 744, 327),
    "Fire Badge": (257, 191, 523, 618),
    "Fighting Badge": (57, 399, 346, 748),
    "Ghost Badge": (57, 399, 346, 748),
    "Fairy Badge": (514, 271, 761, 629),
    "Rock Badge": (286, 15, 581, 225),
    "Ice Badge": (286, 15, 581, 225),
    "Dark Badge": (184, 111, 397, 446),
    "Dragon Badge": (18, 37, 301, 559),
}

BADGE_FRAME_ASSET = "badges/badge_coin_frame.png"

TOP_JOURNEY_CARD_HEIGHT = 710

MAP_IMAGE_WIDTH = 1025
MAP_IMAGE_HEIGHT = 2490
MAP_RENDER_WIDTH = 520
MAP_RENDER_HEIGHT = MAP_RENDER_WIDTH * MAP_IMAGE_HEIGHT / MAP_IMAGE_WIDTH

# Initial calibration set. Coordinates are normalized against Galar_Map_Base.png.
# Additional locations can be added without changing marker rendering.
MAP_LOCATION_COORDINATES: dict[str, tuple[float, float]] = {
    "slumbering_weald": (0.282, 0.968),
    "postwick": (0.477, 0.969),
    "route_1": (0.477, 0.925),
    "wedgehurst": (0.477, 0.887),
    "route_2": (0.609, 0.873),
    "route_2_lake": (0.562, 0.846),
    "meetup_spot": (0.421, 0.801),
    "rolling_fields": (0.356, 0.779),
    "dappled_grove": (0.319, 0.794),
    "west_lake_axewell": (0.319, 0.745),
    "east_lake_axewell": (0.440, 0.716),
    "north_lake_miloch": (0.553, 0.706),
    "south_lake_miloch": (0.535, 0.733),
    "watchtower_ruins": (0.337, 0.716),
    "giants_seat": (0.572, 0.755),
    "axews_eye": (0.393, 0.745),
    "motostoke": (0.438, 0.642),
    "motostoke_outskirts": (0.542, 0.642),
    "route_3": (0.258, 0.625),
    "galar_mine": (0.151, 0.610),
    "route_4": (0.150, 0.588),
    "turffield": (0.205, 0.545),
    "route_5": (0.337, 0.559),
    "hulbury": (0.712, 0.559),
    "galar_mine_no_2": (0.675, 0.610),
    "motostoke_riverbank": (0.534, 0.657),
    "bridge_field": (0.525, 0.618),
    "stony_wilderness": (0.506, 0.559),
    "dusty_bowl": (0.468, 0.539),
    "giants_mirror": (0.515, 0.539),
    "giants_cap": (0.412, 0.539),
    "hammerlocke_hills": (0.506, 0.500),
    "lake_of_outrage": (0.375, 0.510),
    "hammerlocke": (0.455, 0.474),
    "route_6": (0.267, 0.468),
    "stow_on_side": (0.176, 0.440),
    "glimwood_tangle": (0.220, 0.370),
    "ballonlea": (0.180, 0.335),
    "route_7": (0.610, 0.475),
    "route_8": (0.650, 0.420),
    "circhester": (0.758, 0.372),
    "route_9": (0.820, 0.420),
    "route_9_circhester_bay": (0.790, 0.430),
    "route_9_tunnel": (0.690, 0.475),
    "spikemuth": (0.845, 0.475),
    "route_10": (0.480, 0.315),
    "wyndon": (0.448, 0.165),
}





MAP_LOCATION_LABELS: dict[str, str] = {
    "slumbering_weald": "Slumbering Weald",
    "postwick": "Postwick",
    "route_1": "Route 1",
    "wedgehurst": "Wedgehurst",
    "route_2": "Route 2",
    "route_2_lake": "Route 2 lakeside alcove",
    "meetup_spot": "Meetup Spot",
    "rolling_fields": "Rolling Fields",
    "dappled_grove": "Dappled Grove",
    "west_lake_axewell": "West Lake Axewell",
    "east_lake_axewell": "East Lake Axewell",
    "north_lake_miloch": "North Lake Miloch",
    "south_lake_miloch": "South Lake Miloch",
    "watchtower_ruins": "Watchtower Ruins",
    "giants_seat": "Giant's Seat",
    "axews_eye": "Axew's Eye",
    "motostoke": "Motostoke",
    "motostoke_outskirts": "Motostoke Outskirts",
    "route_3": "Route 3",
    "galar_mine": "Galar Mine",
    "route_4": "Route 4",
    "turffield": "Turffield",
    "route_5": "Route 5",
    "hulbury": "Hulbury",
    "galar_mine_no_2": "Galar Mine No. 2",
    "motostoke_riverbank": "Motostoke Riverbank",
    "bridge_field": "Bridge Field",
    "stony_wilderness": "Stony Wilderness",
    "dusty_bowl": "Dusty Bowl",
    "giants_mirror": "Giant's Mirror",
    "giants_cap": "Giant's Cap",
    "hammerlocke_hills": "Hammerlocke Hills",
    "lake_of_outrage": "Lake of Outrage",
    "hammerlocke": "Hammerlocke",
    "route_6": "Route 6",
    "stow_on_side": "Stow-on-Side",
    "glimwood_tangle": "Glimwood Tangle",
    "ballonlea": "Ballonlea",
    "route_7": "Route 7",
    "route_8": "Route 8",
    "circhester": "Circhester",
    "route_9": "Route 9",
    "route_9_circhester_bay": "Route 9 — Circhester Bay",
    "route_9_tunnel": "Route 9 Tunnel",
    "spikemuth": "Spikemuth",
    "route_10": "Route 10",
    "wyndon": "Wyndon",
}

ITEM_MARKER_ASSETS: dict[str, str] = {'absorb_bulb': 'raw/pokesprite/items/hold-item/absorb-bulb.png', 'air_balloon': 'raw/pokesprite/items/hold-item/air-balloon.png', 'amulet_coin': 'raw/pokesprite/items/hold-item/amulet-coin.png', 'assault_vest': 'raw/pokesprite/items/hold-item/assault-vest.png', 'berry_sweet': 'raw/pokesprite/items/evo-item/berry-sweet.png', 'big_root': 'raw/pokesprite/items/hold-item/big-root.png', 'binding_band': 'raw/pokesprite/items/hold-item/binding-band.png', 'black_belt': 'raw/pokesprite/items/hold-item/black-belt.png', 'black_glasses': 'raw/pokesprite/items/hold-item/black-glasses.png', 'black_sludge': 'raw/pokesprite/items/hold-item/black-sludge.png', 'blunder_policy': 'raw/pokesprite/items/hold-item/blunder-policy.png', 'bright_powder': 'raw/pokesprite/items/hold-item/bright-powder.png', 'cell_battery': 'raw/pokesprite/items/hold-item/cell-battery.png', 'charcoal': 'raw/pokesprite/items/hold-item/charcoal.png', 'chipped_pot': 'raw/pokesprite/items/evo-item/chipped-pot.png', 'choice_band': 'raw/pokesprite/items/hold-item/choice-band.png', 'choice_scarf': 'raw/pokesprite/items/hold-item/choice-scarf.png', 'choice_specs': 'raw/pokesprite/items/hold-item/choice-specs.png', 'cleanse_tag': 'raw/pokesprite/items/hold-item/cleanse-tag.png', 'clover_sweet': 'raw/pokesprite/items/evo-item/clover-sweet.png', 'cracked_pot': 'raw/pokesprite/items/evo-item/cracked-pot.png', 'damp_rock': 'raw/pokesprite/items/hold-item/damp-rock.png', 'dawn_stone': 'raw/pokesprite/items/evo-item/dawn-stone.png', 'destiny_knot': 'raw/pokesprite/items/hold-item/destiny-knot.png', 'dusk_stone': 'raw/pokesprite/items/evo-item/dusk-stone.png', 'eject_button': 'raw/pokesprite/items/hold-item/eject-button.png', 'eject_pack': 'raw/pokesprite/items/hold-item/eject-pack.png', 'electric_seed': 'raw/pokesprite/items/hold-item/electric-seed.png', 'everstone': 'raw/pokesprite/items/hold-item/everstone.png', 'eviolite': 'raw/pokesprite/items/hold-item/eviolite.png', 'expert_belt': 'raw/pokesprite/items/hold-item/expert-belt.png', 'fire_stone': 'raw/pokesprite/items/evo-item/fire-stone.png', 'flame_orb': 'raw/pokesprite/items/hold-item/flame-orb.png', 'float_stone': 'raw/pokesprite/items/hold-item/float-stone.png', 'flower_sweet': 'raw/pokesprite/items/evo-item/flower-sweet.png', 'focus_band': 'raw/pokesprite/items/hold-item/focus-band.png', 'focus_sash': 'raw/pokesprite/items/hold-item/focus-sash.png', 'full_incense': 'raw/pokesprite/items/incense/full.png', 'grip_claw': 'raw/pokesprite/items/hold-item/grip-claw.png', 'hard_stone': 'raw/pokesprite/items/hold-item/hard-stone.png', 'heat_rock': 'raw/pokesprite/items/hold-item/heat-rock.png', 'heavy_duty_boots': 'raw/pokesprite/items/hold-item/heavy-duty-boots.png', 'ice_stone': 'raw/pokesprite/items/evo-item/ice-stone.png', 'icy_rock': 'raw/pokesprite/items/hold-item/icy-rock.png', 'iron_ball': 'raw/pokesprite/items/hold-item/iron-ball.png', 'kings_rock': 'raw/pokesprite/items/hold-item/kings-rock.png', 'lagging_tail': 'raw/pokesprite/items/hold-item/lagging-tail.png', 'lax_incense': 'raw/pokesprite/items/incense/lax.png', 'leaf_stone': 'raw/pokesprite/items/evo-item/leaf-stone.png', 'leftovers': 'raw/pokesprite/items/hold-item/leftovers.png', 'life_orb': 'raw/pokesprite/items/hold-item/life-orb.png', 'light_ball': 'raw/pokesprite/items/hold-item/light-ball.png', 'light_clay': 'raw/pokesprite/items/hold-item/light-clay.png', 'love_sweet': 'raw/pokesprite/items/evo-item/love-sweet.png', 'luck_incense': 'raw/pokesprite/items/incense/luck.png', 'lucky_egg': 'raw/pokesprite/items/hold-item/lucky-egg.png', 'luminous_moss': 'raw/pokesprite/items/hold-item/luminous-moss.png', 'macho_brace': 'raw/pokesprite/items/ev-item/macho-brace.png', 'magnet': 'raw/pokesprite/items/hold-item/magnet.png', 'mental_herb': 'raw/pokesprite/items/hold-item/mental-herb.png', 'metal_coat': 'raw/pokesprite/items/hold-item/metal-coat.png', 'metronome': 'raw/pokesprite/items/hold-item/metronome.png', 'miracle_seed': 'raw/pokesprite/items/hold-item/miracle-seed.png', 'moon_stone': 'raw/pokesprite/items/evo-item/moon-stone.png', 'muscle_band': 'raw/pokesprite/items/hold-item/muscle-band.png', 'mystic_water': 'raw/pokesprite/items/hold-item/mystic-water.png', 'never_melt_ice': 'raw/pokesprite/items/hold-item/never-melt-ice.png', 'normal_gem': 'raw/pokesprite/items/gem/normal.png', 'odd_incense': 'raw/pokesprite/items/incense/odd.png', 'pixie_plate': 'raw/pokesprite/items/plate/pixie.png', 'poison_barb': 'raw/pokesprite/items/hold-item/poison-barb.png', 'power_anklet': 'raw/pokesprite/items/ev-item/power-anklet.png', 'power_band': 'raw/pokesprite/items/ev-item/power-band.png', 'power_belt': 'raw/pokesprite/items/ev-item/power-belt.png', 'power_bracer': 'raw/pokesprite/items/ev-item/power-bracer.png', 'power_lens': 'raw/pokesprite/items/ev-item/power-lens.png', 'power_weight': 'raw/pokesprite/items/ev-item/power-weight.png', 'prism_scale': 'raw/pokesprite/items/evo-item/prism-scale.png', 'protective_pads': 'raw/pokesprite/items/hold-item/protective-pads.png', 'protector': 'raw/pokesprite/items/evo-item/protector.png', 'pure_incense': 'raw/pokesprite/items/incense/pure.png', 'quick_claw': 'raw/pokesprite/items/hold-item/quick-claw.png', 'quick_powder': 'raw/pokesprite/items/hold-item/quick-powder.png', 'razor_claw': 'raw/pokesprite/items/evo-item/razor-claw.png', 'reaper_cloth': 'raw/pokesprite/items/evo-item/reaper-cloth.png', 'red_card': 'raw/pokesprite/items/hold-item/red-card.png', 'ring_target': 'raw/pokesprite/items/hold-item/ring-target.png', 'rock_incense': 'raw/pokesprite/items/incense/rock.png', 'rocky_helmet': 'raw/pokesprite/items/hold-item/rocky-helmet.png', 'room_service': 'raw/pokesprite/items/hold-item/room-service.png', 'rose_incense': 'raw/pokesprite/items/incense/rose.png', 'rusted_sword': 'raw/pokesprite/items/hold-item/rusted-sword.png', 'sachet': 'raw/pokesprite/items/evo-item/sachet.png', 'safety_goggles': 'raw/pokesprite/items/hold-item/safety-goggles.png', 'scope_lens': 'raw/pokesprite/items/hold-item/scope-lens.png', 'sea_incense': 'raw/pokesprite/items/incense/sea.png', 'sharp_beak': 'raw/pokesprite/items/hold-item/sharp-beak.png', 'shed_shell': 'raw/pokesprite/items/hold-item/shed-shell.png', 'shell_bell': 'raw/pokesprite/items/hold-item/shell-bell.png', 'shiny_stone': 'raw/pokesprite/items/evo-item/shiny-stone.png', 'silk_scarf': 'raw/pokesprite/items/hold-item/silk-scarf.png', 'silver_powder': 'raw/pokesprite/items/hold-item/silver-powder.png', 'smoke_ball': 'raw/pokesprite/items/hold-item/smoke-ball.png', 'smooth_rock': 'raw/pokesprite/items/hold-item/smooth-rock.png', 'soft_sand': 'raw/pokesprite/items/hold-item/soft-sand.png', 'soothe_bell': 'raw/pokesprite/items/other-item/soothe-bell.png', 'spell_tag': 'raw/pokesprite/items/hold-item/spell-tag.png', 'sticky_barb': 'raw/pokesprite/items/hold-item/sticky-barb.png', 'strawberry_sweet': 'raw/pokesprite/items/evo-item/strawberry-sweet.png', 'sun_stone': 'raw/pokesprite/items/evo-item/sun-stone.png', 'tart_apple': 'raw/pokesprite/items/evo-item/tart-apple.png', 'terrain_extender': 'raw/pokesprite/items/hold-item/terrain-extender.png', 'throat_spray': 'raw/pokesprite/items/hold-item/throat-spray.png', 'thunder_stone': 'raw/pokesprite/items/evo-item/thunder-stone.png', 'toxic_orb': 'raw/pokesprite/items/hold-item/toxic-orb.png', 'twisted_spoon': 'raw/pokesprite/items/hold-item/twisted-spoon.png', 'utility_umbrella': 'raw/pokesprite/items/hold-item/utility-umbrella.png', 'water_stone': 'raw/pokesprite/items/evo-item/water-stone.png', 'wave_incense': 'raw/pokesprite/items/incense/wave.png', 'weakness_policy': 'raw/pokesprite/items/hold-item/weakness-policy.png', 'whipped_dream': 'raw/pokesprite/items/evo-item/whipped-dream.png', 'white_herb': 'raw/pokesprite/items/hold-item/white-herb.png', 'wide_lens': 'raw/pokesprite/items/hold-item/wide-lens.png', 'wise_glasses': 'raw/pokesprite/items/hold-item/wise-glasses.png', 'zoom_lens': 'raw/pokesprite/items/hold-item/zoom-lens.png'}

class MyJourneyView:
    """Render My Journey fixture data with saved badge progression."""

    def __init__(
        self,
        page: ft.Page,
        *,
        app_state: AppState,
        on_go_to_my_team: Callable[[str], None] | None = None,
        on_scroll_to: (
            Callable[..., Awaitable[None]] | None
        ) = None,
        on_export_journey: Callable[..., Awaitable[None]] | None = None,
        on_load_journey: Callable[..., Awaitable[None]] | None = None,
        on_start_new_journey: Callable[[], None] | None = None,
    ) -> None:
        self.page = page
        self.app_state = app_state
        self.badge_layers = [
            SHIELD_BADGE_REPLACEMENTS.get(name, (name, asset))
            if app_state.game == "Shield" else (name, asset)
            for name, asset in BADGE_LAYERS
        ]
        self.on_go_to_my_team = on_go_to_my_team
        self.on_scroll_to = on_scroll_to
        self.on_export_journey = on_export_journey
        self.on_load_journey = on_load_journey
        self.on_start_new_journey = on_start_new_journey
        from engine.game_support import matches_game, resolve_game_record
        self.items = [resolve_game_record(row, app_state.game) for row in self._load_json(DATA_DIR / "journey_items.json")
                      if matches_game(row, app_state.game)]
        self.pokemon_catalog = self._load_json(
            DATA_DIR / "journey_pokemon.json"
        )
        from engine.game_support import matches_game, resolve_game_record
        if app_state.game in ("Scarlet", "Violet"):
            from engine.paldea_planning import sv_planner_catalog
            self.pokemon_catalog = sv_planner_catalog(app_state.game, self.pokemon_catalog)
        else:
            self.pokemon_catalog = [resolve_game_record(row, app_state.game) for row in self.pokemon_catalog
                                    if matches_game(row, app_state.game)]
        self.planned_pokemon_ids = self._load_planned_pokemon_ids()
        self.planned_pokemon_forms = self._load_planned_pokemon_forms()
        self.planned_moves = self._load_planned_moves()
        self.pokemon = self._planned_pokemon_records()
        self._move_planner_options = self._build_move_planner_options()
        self._move_plan_by_display = {
            str(option.get("display") or "").casefold(): option
            for option in self._move_planner_options
            if option.get("display")
        }
        self.earned_badges = app_state.earned_badges
        self.derived_item_requirements = (
            self._build_derived_item_requirements()
        )
        self.item_objectives = self._load_item_objectives()
        self.item_quantities = {
            item_id: int(record.get("quantity_obtained", 0))
            for item_id, record in self.item_objectives.items()
        }
        self.pokemon_obtained = {
            planned_id: app_state.is_pokemon_obtained(planned_id)
            for planned_id in self.planned_pokemon_ids
        }
        self._root: ft.Column | None = None
        self._top_journey_row: ft.ResponsiveRow | None = None
        self._checklist_table: fdt.DataTable2 | None = None
        self._team_planner_table: fdt.DataTable2 | None = None
        self._move_planner_table: fdt.DataTable2 | None = None
        self._move_planner_controls: dict[tuple[str, int], ft.AutoComplete] = {}
        self._caught_stage_selector: ft.Dropdown | None = None
        self._caught_planner_pokemon_id: str | None = None
        self._add_item_selector: ft.AutoComplete | None = None
        self._add_item_quantity: ft.TextField | None = None
        self._add_item_button: ft.Button | None = None
        self._add_item_validation_text: ft.Text | None = None
        self._add_item_name_to_id: dict[str, str] = {}
        self._move_type_by_name = self._load_move_type_lookup()
        self._add_pokemon_selector: ft.AutoComplete | None = None
        self._add_pokemon_button: ft.Button | None = None
        self._add_pokemon_validation_text: ft.Text | None = None
        self._add_pokemon_name_to_id: dict[str, str] = {}
        self._add_pokemon_name_to_form: dict[str, str] = {}

        # Section-local display filters. These affect only the rendered
        # Journey Checklist / Team Planner rows; saved objectives remain intact.
        journey_display_state = app_state.my_journey_data
        self._hide_obtained_items = bool(
            journey_display_state.get(
                "hide_obtained_items",
                False,
            )
        )
        self._hide_obtained_pokemon = bool(
            journey_display_state.get(
                "hide_obtained_pokemon",
                False,
            )
        )

        self._badge_celebration_badge: ft.Container | None = None
        self._badge_celebration_shine: ft.Container | None = None
        self._badge_celebration_sparkles: list[ft.Container] = []

        self._selected_map_objective_id: str | None = None
        self._map_stack: ft.Stack | None = None
        self._map_host: ft.Container | None = None
        self._map_image: ft.Image | None = None
        self._map_render_width = float(MAP_RENDER_WIDTH)
        self._map_render_height = float(MAP_RENDER_HEIGHT)
        self._map_marker_records: list[dict[str, Any]] = []
        self._map_marker_filter = "all"
        self._objective_row_containers: dict[str, list[ft.Container]] = {}
        self._objective_data_rows: dict[str, list[ft.DataRow]] = {}
        self._map_markers_by_objective: dict[str, list[ft.Container]] = {}
        self._map_marker_generation = 0
        self._map_marker_pulse_token = 0
        self._selected_marker_pulse_scale = 1.16
        self._selected_marker_y: float | None = None
        self._selected_marker_record: dict[str, Any] | None = None
        self._selected_marker_scroll_key: str | None = None
        self._selected_marker_anchor_key: str | None = None

    @staticmethod
    def _load_json(path: Path) -> list[dict[str, Any]]:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            raise ValueError(f"Expected a list in {path.name}.")
        return data

    def _load_move_type_lookup(self) -> dict[str, str]:
        """Load move types so TM/TR marker sprites do not depend on duplicate JSON fields."""

        path = DATA_DIR / "moves.json"
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return {}

        records: list[dict[str, Any]] = []
        if isinstance(raw, list):
            records = [row for row in raw if isinstance(row, dict)]
        elif isinstance(raw, dict):
            for key, value in raw.items():
                if isinstance(value, dict):
                    row = dict(value)
                    row.setdefault("name", key)
                    records.append(row)

        lookup: dict[str, str] = {}
        for row in records:
            name = str(
                row.get("name")
                or row.get("Name")
                or row.get("move")
                or row.get("Move")
                or ""
            ).strip()
            move_type = str(
                row.get("type")
                or row.get("Type")
                or row.get("move_type")
                or row.get("Move Type")
                or ""
            ).strip().lower()
            if name and move_type:
                lookup[name.casefold()] = move_type
        return lookup

    @staticmethod
    def _catalog_id(planned_id: str) -> str:
        """The reference/catalog species behind a unique planner-row ID."""
        return planned_id.split("~", 1)[0]

    def _next_planned_instance_id(self, catalog_id: str) -> str:
        """Allocate a stable, unused identity without changing existing rows."""
        occupied = set(self.planned_pokemon_ids)
        if catalog_id not in occupied:
            return catalog_id
        number = 2
        while f"{catalog_id}~{number}" in occupied:
            number += 1
        return f"{catalog_id}~{number}"

    def _load_planned_pokemon_ids(self) -> list[str]:
        """Load the saved planner roster; a new Journey starts empty."""

        journey_state = self.app_state.my_journey_data
        catalog_ids = [
            str(pokemon.get("id", "")).strip()
            for pokemon in self.pokemon_catalog
            if str(pokemon.get("id", "")).strip()
        ]
        catalog_id_set = set(catalog_ids)

        if journey_state.get("planner_initialized") is not True:
            return []

        raw_ids = journey_state.get("planned_pokemon_ids", [])
        if not isinstance(raw_ids, list):
            return []

        planned_ids: list[str] = []
        for raw_id in raw_ids:
            pokemon_id = str(raw_id).strip()
            if (
                pokemon_id
                and self._catalog_id(pokemon_id) in catalog_id_set
                and pokemon_id not in planned_ids
            ):
                planned_ids.append(pokemon_id)
        return planned_ids

    def _planned_pokemon_records(self) -> list[dict[str, Any]]:
        """Return catalog records in the player's saved planner order."""

        records_by_id = {
            str(pokemon.get("id", "")).strip(): pokemon
            for pokemon in self.pokemon_catalog
            if str(pokemon.get("id", "")).strip()
        }
        return [
            {**deepcopy(records_by_id[self._catalog_id(planned_id)]),
             "id": planned_id,
             "catalog_id": self._catalog_id(planned_id)}
            for planned_id in self.planned_pokemon_ids
            if self._catalog_id(planned_id) in records_by_id
        ]

    def _load_planned_pokemon_forms(self) -> dict[str, dict[str, str]]:
        """Read optional form/gender planning preferences (legacy saves: empty)."""
        raw = self.app_state.my_journey_data.get("planned_pokemon_forms", {})
        valid_ids = set(self.planned_pokemon_ids)
        if not isinstance(raw, dict):
            return {}
        return {
            pokemon_id: {key: value for key, value in settings.items()
                         if key in {"form", "gender", "ability"} and isinstance(value, str)}
            for pokemon_id, settings in raw.items()
            if pokemon_id in valid_ids and isinstance(settings, dict)
        }

    @staticmethod
    def _planned_form_options(pokemon_name: str) -> list[tuple[str, str]]:
        """Return (display label, stored field) choices, when relevant."""
        if pokemon_name in {"Indeedee", "Meowstic"}:
            return [("Male", "gender"), ("Female", "gender")]
        if pokemon_name == "Toxtricity":
            return [("Amped", "form"), ("Low Key", "form")]
        regional = regional_choices(pokemon_name)
        if len(regional) > 1:
            return [(option, "form") for option in regional]
        return []

    def _planned_stage_name(
        self, pokemon: dict[str, Any], stage_name: str,
    ) -> str:
        """Preserve an imported region through the entire planned line."""
        pokemon_id = str(pokemon.get("id") or "")
        selected = self.planned_pokemon_forms.get(pokemon_id, {}).get("form", "")
        regions = ("Kantonian", "Alolan", "Unovan", "Hoennian", "Johtonian")
        if not selected.startswith(tuple(origin + " " for origin in regions)):
            return normalized_display_name(stage_name)
        origin = selected.split(" ", 1)[0]
        final_name = str(pokemon.get("pokemon") or "")
        if stage_name.casefold() == final_name.casefold():
            return selected
        current = str(stage_name).strip()
        if current.casefold().startswith(tuple(
            prefix + " " for prefix in (
                "galarian", "kantonian", "alolan", "unovan", "hoennian",
                "johtonian",
            )
        )):
            return f"{origin} {current.split(' ', 1)[1]}"
        return normalized_display_name(current)

    def _planned_marker_name(self, pokemon: dict[str, Any]) -> str:
        """Use the intended regional form for the acquisition sprite."""
        marker = str(
            pokemon.get("marker_pokemon") or pokemon.get("acquire_as")
            or pokemon.get("pokemon") or ""
        )
        return self._planned_stage_name(pokemon, marker)

    def _planned_form_is_imported_exception(
        self, pokemon: dict[str, Any],
    ) -> bool:
        selected = self.planned_pokemon_forms.get(
            str(pokemon.get("id") or ""), {}
        ).get("form", "")
        return selected.startswith((
            "Kantonian ", "Alolan ", "Unovan ", "Hoennian ",
            "Johtonian ",
        ))

    def _build_planned_form_control(self, pokemon: dict[str, Any]) -> ft.Control:
        pokemon_id = str(pokemon.get("id") or "")
        pokemon_name = str(pokemon.get("pokemon") or "")
        choices = self._planned_form_options(pokemon_name)
        if not choices:
            return ft.Container()
        field = choices[0][1]
        saved = self.planned_pokemon_forms.get(pokemon_id, {}).get(field)
        # Display a regional native form as the unqualified default without
        # claiming gender or Toxtricity's Nature-derived form is known.
        value = saved if saved in {choice[0] for choice in choices} else (
            pokemon_name if field == "form" and pokemon_name != "Toxtricity"
            else None
        )
        return ft.Dropdown(
            label="Gender" if field == "gender" else "Form",
            value=value,
            width=150,
            dense=True,
            text_size=11,
            options=[ft.DropdownOption(key=choice, text=choice)
                     for choice, _ in choices],
            on_select=lambda event, pid=pokemon_id, target=field: (
                self.page.run_task(
                    self._save_planned_form_choice,
                    pid, target, str(event.control.value or "")
                )
            ),
        )

    async def _save_planned_form_choice(
        self, pokemon_id: str, field: str, value: str,
    ) -> None:
        previous = deepcopy(self.planned_pokemon_forms)
        updated = deepcopy(previous)
        settings = dict(updated.get(pokemon_id, {}))
        settings[field] = value
        updated[pokemon_id] = settings
        if not await self.app_state.save_planned_pokemon_forms(updated):
            self._show_save_error("Pokémon form preference could not be saved.")
            self.planned_pokemon_forms = previous
        else:
            self.planned_pokemon_forms = updated
        self._refresh()

    def _load_planned_moves(
        self,
    ) -> dict[str, list[dict[str, str | None] | None]]:
        """Load saved Move Planner slots without requiring active roster membership."""

        raw = self.app_state.my_journey_data.get("planned_moves", {})
        if not isinstance(raw, dict):
            return {}

        valid_source_ids = {
            str(item.get("id", "")).strip()
            for item in self.items
            if str(item.get("category", "")).strip().lower() in {"tm", "tr"}
            and str(item.get("id", "")).strip()
        }

        planned: dict[str, list[dict[str, str | None] | None]] = {}
        for raw_pokemon_id, raw_slots in raw.items():
            pokemon_id = str(raw_pokemon_id or "").strip()
            if not pokemon_id or not isinstance(raw_slots, list):
                continue

            slots: list[dict[str, str | None] | None] = []
            for raw_slot in raw_slots[:4]:
                if not isinstance(raw_slot, dict):
                    slots.append(None)
                    continue

                move_name = str(raw_slot.get("move_name") or "").strip()
                if not move_name:
                    slots.append(None)
                    continue

                source_item_id = str(
                    raw_slot.get("source_item_id") or ""
                ).strip()
                if source_item_id not in valid_source_ids:
                    source_item_id = ""

                slots.append({
                    "move_name": move_name,
                    "source_item_id": source_item_id or None,
                })

            while len(slots) < 4:
                slots.append(None)

            planned[pokemon_id] = slots

        return planned

    @staticmethod
    def _move_source_parts(
        item: dict[str, Any],
    ) -> tuple[str, str, str] | None:
        """Return TM/TR kind, number, and move name from a Journey item."""

        if str(item.get("category", "")).strip().lower() not in {"tm", "tr"}:
            return None

        item_name = str(item.get("name") or "").strip()
        match = re.match(r"^(TM|TR)\s*(\d+)\s+(.+)$", item_name, re.IGNORECASE)
        if match is None:
            return None

        return (
            match.group(1).upper(),
            match.group(2),
            match.group(3).strip(),
        )

    def _build_move_planner_options(self) -> list[dict[str, str | None]]:
        """Build plain-move and optional TM/TR autocomplete choices."""

        source_options: dict[str, list[dict[str, str | None]]] = {}
        move_names: dict[str, str] = {}

        for move in self.app_state.moves_data:
            if not isinstance(move, dict):
                continue
            move_name = str(
                move.get("Move")
                or move.get("move")
                or move.get("Name")
                or move.get("name")
                or ""
            ).strip()
            if move_name:
                move_names.setdefault(move_name.casefold(), move_name)

        for item in self.items:
            parts = self._move_source_parts(item)
            if parts is None:
                continue

            kind, number, move_name = parts
            source_item_id = str(item.get("id") or "").strip()
            if not source_item_id:
                continue

            canonical_name = move_names.setdefault(
                move_name.casefold(),
                move_name,
            )
            display = f"{kind} {number} {canonical_name}"
            source_options.setdefault(canonical_name.casefold(), []).append({
                "display": display,
                "move_name": canonical_name,
                "source_item_id": source_item_id,
            })

        options: list[dict[str, str | None]] = []
        for folded_name in sorted(move_names, key=lambda value: move_names[value].casefold()):
            move_name = move_names[folded_name]
            options.append({
                "display": move_name,
                "move_name": move_name,
                "source_item_id": None,
            })
            options.extend(
                sorted(
                    source_options.get(folded_name, []),
                    key=lambda option: str(option["display"]).casefold(),
                )
            )

        return options

    def _move_plan_display_value(
        self,
        slot: dict[str, str | None] | None,
    ) -> str:
        """Return the persisted Move Planner choice as player-facing text."""

        if not isinstance(slot, dict):
            return ""

        move_name = str(slot.get("move_name") or "").strip()
        source_item_id = str(slot.get("source_item_id") or "").strip()
        if not source_item_id:
            return move_name

        item = next(
            (
                candidate
                for candidate in self.items
                if str(candidate.get("id", "")).strip() == source_item_id
            ),
            None,
        )
        if item is None:
            return move_name

        parts = self._move_source_parts(item)
        if parts is None:
            return move_name

        kind, number, _ = parts
        return f"{kind} {number} {move_name}"

    def _legal_moves_for_planned_pokemon(self, pokemon_id: str) -> set[str]:
        """Filter suggestions to supported base-game moves when the form resolves."""
        record = next((row for row in self.pokemon if str(row.get('id') or '') == pokemon_id),None)
        if record is None:
            return set()
        prefs = self.planned_pokemon_forms.get(pokemon_id,{})
        candidate = {'Pokemon':str(record.get('pokemon') or ''),
                     'Gender':prefs.get('gender',''), 'Form':prefs.get('form','')}
        names = supported_strategy_move_names(candidate,
            self.app_state.reference_data.get('learnsets_swsh',{}),
            self.app_state.moves_data)
        return set(names)

    def _move_planner_suggestions(
        self,
        query: str,
        *,
        pokemon_id: str = '',
        limit: int = 30,
    ) -> list[ft.AutoCompleteSuggestion]:
        """Return a small filtered suggestion set for one move cell."""

        folded_query = query.strip().casefold()
        if not folded_query:
            return []

        legal = self._legal_moves_for_planned_pokemon(pokemon_id) if pokemon_id else set()
        matches: list[ft.AutoCompleteSuggestion] = []
        for option in self._move_planner_options:
            if legal and option['move_name'] not in legal:
                continue
            display = str(option["display"])
            move_name = str(option["move_name"])
            if (
                folded_query not in display.casefold()
                and folded_query not in move_name.casefold()
            ):
                continue

            matches.append(
                ft.AutoCompleteSuggestion(
                    key=f"{move_name} {display}",
                    value=display,
                )
            )
            if len(matches) >= limit:
                break

        return matches

    def _reload_planner_dependencies(self) -> None:
        """Rebuild planner records, ownership state, and linked requirements."""

        self.pokemon = self._planned_pokemon_records()

        # Ownership may have changed while the user was on My Team. Always
        # resolve acquired state from current AppState when the planner roster
        # changes instead of reusing the view's older cached values.
        self.pokemon_obtained = {
            planned_id: self.app_state.is_pokemon_obtained(planned_id)
            for planned_id in self.planned_pokemon_ids
        }

        self.derived_item_requirements = (
            self._build_derived_item_requirements()
        )
        self.item_objectives = self._load_item_objectives()
        self.item_quantities = {
            item_id: int(record.get("quantity_obtained", 0))
            for item_id, record in self.item_objectives.items()
        }

    def _build_derived_item_requirements(self) -> dict[str, int]:
        """Aggregate Team Planner evolution items and Move Planner TM/TRs."""

        requirements: dict[str, int] = {}

        for pokemon in self.pokemon:
            for requirement in pokemon.get("required_items", []):
                if not isinstance(requirement, dict):
                    continue

                item_id = str(
                    requirement.get("item_id", "")
                ).strip()
                quantity = requirement.get("quantity", 0)

                if (
                    not item_id
                    or not isinstance(quantity, int)
                    or isinstance(quantity, bool)
                    or quantity <= 0
                ):
                    continue

                requirements[item_id] = (
                    requirements.get(item_id, 0) + quantity
                )

        # Move plans are retained when a Pokémon leaves Team Planner, but only
        # active Team Planner rows contribute acquisition requirements.
        #
        # Sword TMs are reusable, so any number of planned users requires only
        # one copy. TRs are consumable and therefore count once per planned use.
        for pokemon_id in self.planned_pokemon_ids:
            for slot in self.planned_moves.get(pokemon_id, []):
                if not isinstance(slot, dict):
                    continue

                source_item_id = str(
                    slot.get("source_item_id") or ""
                ).strip()
                if not source_item_id:
                    continue

                source_category = next(
                    (
                        str(
                            item.get("category") or ""
                        ).strip().lower()
                        for item in self.items
                        if str(
                            item.get("id") or ""
                        ).strip() == source_item_id
                    ),
                    "",
                )

                if source_category == "tm":
                    requirements[source_item_id] = max(
                        requirements.get(source_item_id, 0),
                        1,
                    )
                elif source_category == "tr":
                    requirements[source_item_id] = (
                        requirements.get(source_item_id, 0) + 1
                    )

        return requirements

    def _load_item_objectives(self) -> dict[str, dict[str, int]]:
        """Load persisted checklist rows; a new Journey starts empty."""

        journey_state = self.app_state.my_journey_data
        stored_records = journey_state.get("item_objectives", [])

        stored_by_id: dict[str, dict[str, Any]] = {
            str(record.get("id")): record
            for record in stored_records
            if isinstance(record, dict) and record.get("id")
        }

        objectives: dict[str, dict[str, int]] = {}

        for item_id, record in stored_by_id.items():
            obtained = record.get("quantity_obtained", 0)
            manual = record.get("manual_quantity_required", 0)
            objectives[item_id] = {
                "quantity_obtained": (
                    obtained
                    if isinstance(obtained, int)
                    and not isinstance(obtained, bool)
                    and obtained >= 0
                    else 0
                ),
                "manual_quantity_required": (
                    manual
                    if isinstance(manual, int)
                    and not isinstance(manual, bool)
                    and manual >= 0
                    else 0
                ),
            }

        # Team-planner requirements always keep their linked item present.
        for item_id in self.derived_item_requirements:
            objectives.setdefault(
                item_id,
                {
                    "quantity_obtained": 0,
                    "manual_quantity_required": 0,
                },
            )

        return objectives

    def _required_item_quantity(self, item_id: str) -> int:
        record = self.item_objectives.get(item_id, {})
        manual = int(record.get("manual_quantity_required", 0))
        derived = self.derived_item_requirements.get(item_id, 0)
        return manual + derived

    def _checklist_items(self) -> list[dict[str, Any]]:
        return [
            item
            for item in self.items
            if self._required_item_quantity(
                str(item.get("id", ""))
            ) > 0
        ]

    def _serialized_item_objectives(self) -> list[dict]:
        records: list[dict] = []
        for item_id, record in self.item_objectives.items():
            required = self._required_item_quantity(item_id)
            if required <= 0:
                continue
            obtained = min(
                int(record.get("quantity_obtained", 0)),
                required,
            )
            records.append({
                "id": item_id,
                "quantity_obtained": obtained,
                "manual_quantity_required": int(
                    record.get("manual_quantity_required", 0)
                ),
            })
        return records

    def build(self) -> ft.Control:
        self._root = ft.Column(
            controls=self._build_page_controls(),
            spacing=24,
            width=CONTENT_MAX_WIDTH,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
        return self._root

    def _build_page_controls(self) -> list[ft.Control]:
        self._objective_row_containers = {}
        self._objective_data_rows = {}

        self._top_journey_row = ft.ResponsiveRow(
            controls=[
                self._build_current_objectives_card(),
                self._build_badge_tracker_card(),
            ],
            columns=12,
            spacing=20,
            run_spacing=20,
        )

        return [
            self._build_page_intro(),
            self._build_journey_actions(),
            self._top_journey_row,
            ft.ResponsiveRow(
                controls=[
                    self._build_journey_checklist_card(),
                    self._build_map_card(),
                ],
                columns=12,
                spacing=20,
                run_spacing=20,
            ),
            ft.ResponsiveRow(
                controls=[self._build_team_planner_card()],
                columns=12,
                spacing=20,
                run_spacing=20,
            ),
            ft.ResponsiveRow(
                controls=[self._build_move_planner_card()],
                columns=12,
                spacing=20,
                run_spacing=20,
            ),
            self._build_team_coverage_card(),
        ]

    def _build_team_coverage_card(self) -> ft.Control:
        """Show committed Team Planner moves, never hypothetical coverage."""
        # Known equipped or boxed Abilities can establish a real immunity.
        # Don't guess Hidden Abilities for Pokémon not yet acquired.
        known = [*self.app_state.team_data, *self.app_state.box_data]
        records = []
        for planned in self.pokemon:
            record = dict(planned)
            planned_ability = str(self.planned_pokemon_forms.get(str(record.get("id") or ""), {}).get("ability") or "")
            if planned_ability:
                record["Ability"] = planned_ability
            else:
                for owned in known:
                    if (str(owned.get('Pokemon') or '').casefold()
                            == str(record.get('pokemon') or '').casefold()
                            and owned.get('Ability')):
                        record['Ability'] = owned['Ability']
                        break
            records.append(record)
        coverage = planned_coverage(
            records, self.planned_moves,
            self.app_state.reference_data['type_chart'],
            self.app_state.moves_data, self.planned_pokemon_forms,
            gen9=self.app_state.game in ("Scarlet", "Violet"),
        )
        return team_coverage_panel(self.page, coverage,
            heading='Planned Team Coverage · My Journey', gen9=self.app_state.game in ('Scarlet', 'Violet'))

    def _refresh(self) -> None:
        if self._root is None:
            return
        self._root.controls = self._build_page_controls()
        self.page.update()

    def _refresh_after_item_progress_change(self) -> None:
        """Refresh item-dependent UI without replacing the Checklist table."""

        if self._root is None:
            return

        # Current Objectives can change when an item becomes obtained or is
        # marked available again. Replace only that card, not the page tree.
        if self._top_journey_row is not None:
            self._objective_row_containers = {}
            self._top_journey_row.controls[0] = (
                self._build_current_objectives_card()
            )

        # Rebuild fresh row controls, but transplant them into the *mounted*
        # DataTable2. Keeping that table instance alive preserves its internal
        # horizontal scroll position while status/action cells update normally.
        mounted_table = self._checklist_table
        if mounted_table is not None:
            for objective_id in list(self._objective_data_rows):
                if objective_id.startswith("item:"):
                    self._objective_data_rows.pop(objective_id, None)

            self._build_journey_checklist_card()
            rebuilt_table = self._checklist_table
            if rebuilt_table is not None:
                mounted_table.rows = rebuilt_table.rows
            self._checklist_table = mounted_table

        # Obtained state also changes which markers are visible/status-colored.
        self._refresh_visible_map_markers()
        self.page.update()

    def refresh_from_app_state(self) -> None:
        """Reload saved Journey progress after party or Box changes."""

        self.earned_badges = self.app_state.earned_badges
        self.planned_pokemon_ids = self._load_planned_pokemon_ids()
        self.planned_pokemon_forms = self._load_planned_pokemon_forms()
        self.planned_moves = self._load_planned_moves()
        self._reload_planner_dependencies()
        self.pokemon_obtained = {
            planned_id: self.app_state.is_pokemon_obtained(planned_id)
            for planned_id in self.planned_pokemon_ids
        }
        self._refresh()

    async def _earn_next_badge(self) -> None:
        """Persist the next badge and show its celebration dialog."""

        if self.earned_badges >= len(self.badge_layers):
            return

        earned_badge_index = self.earned_badges
        next_badge_count = earned_badge_index + 1

        save_succeeded = await self.app_state.save_earned_badges(
            next_badge_count
        )

        if not save_succeeded:
            self.page.show_dialog(
                ft.SnackBar(
                    content=ft.Text(
                        "Badge progress could not be saved."
                    )
                )
            )
            return

        self.earned_badges = next_badge_count
        self._refresh()
        self._show_badge_celebration(earned_badge_index)

    def _build_centered_badge_image(
    self,
    badge_name: str,
    badge_asset: str,
    viewport_size: int,
    tint: str | None = None,
) -> ft.Control:
        """Crop a badge layer to its visible badge and center it."""

        source_width, source_height = BADGE_IMAGE_SIZE
        left, top, right, bottom = BADGE_CROP_BOUNDS[badge_name]

        crop_width = right - left
        crop_height = bottom - top

        padding = 24
        available_size = viewport_size - padding * 2

        scale = min(
            available_size / crop_width,
            available_size / crop_height,
        )

        rendered_width = source_width * scale
        rendered_height = source_height * scale

        visible_width = crop_width * scale
        visible_height = crop_height * scale

        image_left = (
            viewport_size / 2
            - visible_width / 2
            - left * scale
        )
        image_top = (
            viewport_size / 2
            - visible_height / 2
            - top * scale
        )

        badge_image = ft.Image(
            src=badge_asset,
            width=rendered_width,
            height=rendered_height,
            fit=ft.BoxFit.FILL,
            left=image_left,
            top=image_top,
            semantics_label=badge_name,
        )

        if tint is not None:
            badge_image.color = tint
            badge_image.color_blend_mode = ft.BlendMode.SRC_IN

        return ft.Stack(
            controls=[badge_image],
            width=viewport_size,
            height=viewport_size,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        )

    def _show_badge_celebration(
        self,
        badge_index: int,
    ) -> None:
        """Celebrate a newly earned isolated badge."""

        if badge_index < 0 or badge_index >= len(self.badge_layers):
            return

        badge_name, badge_asset = self.badge_layers[badge_index]
        celebration_size = 260

        centered_badge = self._build_centered_badge_image(
            badge_name,
            badge_asset,
            celebration_size,
        )

        centered_badge_glow = self._build_centered_badge_image(
            badge_name,
            badge_asset,
            celebration_size,
            tint=ft.Colors.WHITE,
        )

        self._badge_celebration_badge = ft.Container(
            content=centered_badge,
            width=celebration_size,
            height=celebration_size,
            alignment=ft.Alignment.CENTER,
            opacity=0.0,
            scale=0.72,
            animate_opacity=ft.Animation(
                260,
                ft.AnimationCurve.EASE_OUT,
            ),
            animate_scale=ft.Animation(
                360,
                ft.AnimationCurve.EASE_OUT_BACK,
            ),
        )

        self._badge_celebration_shine = ft.Container(
            content=centered_badge_glow,
            width=celebration_size,
            height=celebration_size,
            alignment=ft.Alignment.CENTER,
            opacity=0.0,
            scale=1.0,
            animate_opacity=ft.Animation(
                180,
                ft.AnimationCurve.EASE_IN_OUT,
            ),
            animate_scale=ft.Animation(
                240,
                ft.AnimationCurve.EASE_OUT,
            ),
        )

        sparkle_positions = [
            (22, 42, 17),
            (194, 34, 14),
            (212, 174, 16),
            (34, 190, 14),
            (121, 14, 12),
            (122, 222, 13),
        ]

        self._badge_celebration_sparkles = []

        stack_controls: list[ft.Control] = [
            self._badge_celebration_badge,
            self._badge_celebration_shine,
        ]

        for left, top, size in sparkle_positions:
            sparkle = ft.Container(
                content=ft.Icon(
                    ft.Icons.AUTO_AWESOME_ROUNDED,
                    size=size,
                    color=ft.Colors.AMBER_200,
                ),
                left=left,
                top=top,
                opacity=0.0,
                scale=0.55,
                animate_opacity=ft.Animation(
                    180,
                    ft.AnimationCurve.EASE_IN_OUT,
                ),
                animate_scale=ft.Animation(
                    220,
                    ft.AnimationCurve.EASE_OUT_BACK,
                ),
            )
            self._badge_celebration_sparkles.append(sparkle)
            stack_controls.append(sparkle)

        dialog = ft.AlertDialog()
        dialog.modal = False
        dialog.title = ft.Text(
            "Congratulations!",
            weight=ft.FontWeight.BOLD,
            color=TEXT_PRIMARY,
            text_align=ft.TextAlign.CENTER,
        )
        dialog.content = ft.Column(
            controls=[
                ft.Container(
                    content=ft.Stack(
                        controls=stack_controls,
                        width=celebration_size,
                        height=celebration_size,
                        clip_behavior=ft.ClipBehavior.NONE,
                    ),
                    width=celebration_size,
                    height=celebration_size,
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Text(
                    f"You earned the {badge_name}!",
                    size=20,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(
                    (
                        "Any Journey objectives unlocked by this badge "
                        "are now available."
                    ),
                    size=14,
                    color=TEXT_SECONDARY,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            spacing=12,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
        dialog.actions = [
            ft.Button(
                content="Continue",
                on_click=self._dismiss_badge_celebration,
            )
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.CENTER
        dialog.on_dismiss = self._clear_badge_celebration_state

        self.page.show_dialog(dialog)
        self.page.run_task(self._animate_badge_celebration)

    async def _animate_badge_celebration(self) -> None:
        """Run the isolated badge pop, sparkle burst, and gleam."""

        await asyncio.sleep(0.08)

        if self._badge_celebration_badge is None:
            return

        self._badge_celebration_badge.opacity = 1.0
        self._badge_celebration_badge.scale = 1.0

        for sparkle in self._badge_celebration_sparkles:
            sparkle.opacity = 1.0
            sparkle.scale = 1.0

        self.page.update()

        await asyncio.sleep(0.34)

        if self._badge_celebration_shine is not None:
            self._badge_celebration_shine.opacity = 0.38
            self._badge_celebration_shine.scale = 1.045
            self.page.update()

        await asyncio.sleep(0.22)

        if self._badge_celebration_shine is not None:
            self._badge_celebration_shine.opacity = 0.0
            self._badge_celebration_shine.scale = 1.0

        for sparkle in self._badge_celebration_sparkles:
            sparkle.opacity = 0.0
            sparkle.scale = 0.72

        self.page.update()

        await asyncio.sleep(0.28)

        if self._badge_celebration_shine is not None:
            self._badge_celebration_shine.opacity = 0.28
            self._badge_celebration_shine.scale = 1.025
            self.page.update()

            await asyncio.sleep(0.18)

            self._badge_celebration_shine.opacity = 0.0
            self._badge_celebration_shine.scale = 1.0
            self.page.update()

    def _dismiss_badge_celebration(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Dismiss the badge celebration dialog."""

        del event
        self.page.pop_dialog()
        self._reset_badge_celebration_state()
        self.page.update()

    def _clear_badge_celebration_state(self) -> None:
        """Clear animation references after blur-dismissal."""

        self._reset_badge_celebration_state()

    def _reset_badge_celebration_state(self) -> None:
        """Release transient celebration controls."""

        self._badge_celebration_badge = None
        self._badge_celebration_shine = None
        self._badge_celebration_sparkles = []

    async def _set_item_quantity(
        self,
        item_id: str,
        quantity: int,
    ) -> None:
        required = self._required_item_quantity(item_id)
        if required <= 0:
            return

        bounded_quantity = max(0, min(quantity, required))
        previous_state = deepcopy(self.item_objectives)
        record = self.item_objectives.setdefault(
            item_id,
            {
                "quantity_obtained": 0,
                "manual_quantity_required": 0,
            },
        )
        previous = int(record.get("quantity_obtained", 0))
        if bounded_quantity == previous:
            return

        record["quantity_obtained"] = bounded_quantity
        save_succeeded = await self.app_state.save_item_checklist(
            self._serialized_item_objectives()
        )
        if not save_succeeded:
            self.item_objectives = previous_state
            self._show_save_error("Item progress could not be saved.")
            return

        self.item_quantities[item_id] = bounded_quantity
        self._refresh_after_item_progress_change()

    async def _add_item_objective(
        self,
        item_id: str,
        quantity: int,
    ) -> None:
        """Add or increment a manual checklist objective."""

        if quantity <= 0:
            return

        previous_state = deepcopy(self.item_objectives)
        record = self.item_objectives.setdefault(
            item_id,
            {
                "quantity_obtained": 0,
                "manual_quantity_required": 0,
            },
        )
        record["manual_quantity_required"] = (
            int(record.get("manual_quantity_required", 0))
            + quantity
        )

        save_succeeded = await self.app_state.save_item_checklist(
            self._serialized_item_objectives()
        )
        if not save_succeeded:
            self.item_objectives = previous_state
            self._show_save_error(
                "The checklist objective could not be added."
            )
            return

        self.item_quantities[item_id] = int(
            record.get("quantity_obtained", 0)
        )
        self._refresh()

    async def _remove_manual_item_objective(
        self,
        item_id: str,
    ) -> None:
        """Remove the manual portion while retaining team-required quantity."""

        record = self.item_objectives.get(item_id)
        if record is None:
            return

        manual = int(record.get("manual_quantity_required", 0))
        if manual <= 0:
            return

        previous_state = deepcopy(self.item_objectives)
        record["manual_quantity_required"] = 0

        required = self._required_item_quantity(item_id)
        record["quantity_obtained"] = min(
            int(record.get("quantity_obtained", 0)),
            required,
        )

        if required <= 0:
            self.item_objectives.pop(item_id, None)

        save_succeeded = await self.app_state.save_item_checklist(
            self._serialized_item_objectives()
        )
        if not save_succeeded:
            self.item_objectives = previous_state
            self._show_save_error(
                "The checklist objective could not be removed."
            )
            return

        self.item_quantities = {
            objective_id: int(
                objective.get("quantity_obtained", 0)
            )
            for objective_id, objective in self.item_objectives.items()
        }
        self._refresh()

    def _show_save_error(self, message: str) -> None:
        """Show a concise error when Journey progress cannot be saved."""

        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message),
            )
        )

    def _request_item_completion(
        self,
        item: dict[str, Any],
        quantity: int,
    ) -> None:
        """Confirm completion before removing an item's map marker."""

        item_id = str(item.get("id", "")).strip()
        if not item_id:
            return

        required = self._required_item_quantity(item_id)
        current = min(
            self.item_quantities.get(item_id, 0),
            required,
        )

        # Only completion needs confirmation. Decrementing or clearing an
        # obtained item restores its marker and remains immediate.
        if quantity < required or current >= required:
            self.page.run_task(
                self._set_item_quantity,
                item_id,
                quantity,
            )
            return

        objective_name = self._item_display_name(item)

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            f"You got the {objective_name}!",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Text(
            (
                "Its marker will be removed from the map, but the objective "
                "will remain in your Journey Checklist."
            ),
            color=TEXT_SECONDARY,
        )
        dialog.actions = [
            ft.Button(
                content="Not Yet",
                on_click=lambda: self.page.pop_dialog(),
            ),
            ft.Button(
                content="Mark as Obtained",
                icon=ft.Icons.CHECK_ROUNDED,
                bgcolor=PRIMARY_BLUE,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=lambda: self._confirm_item_completion(
                    item_id,
                    quantity,
                ),
            ),
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)

    def _confirm_item_completion(
        self,
        item_id: str,
        quantity: int,
    ) -> None:
        """Close the confirmation and persist completed item progress."""

        self.page.pop_dialog()
        self.page.run_task(
            self._set_item_quantity,
            item_id,
            quantity,
        )

    def _item_checkbox_handler(
        self,
        checkbox: ft.Checkbox,
        item_id: str,
        required: int,
    ) -> None:
        """Persist a single-quantity item's checked or unchecked state."""

        quantity = required if checkbox.value is True else 0
        item = next(
            (
                candidate
                for candidate in self.items
                if str(candidate.get("id", "")) == item_id
            ),
            None,
        )
        if item is None:
            return

        self._request_item_completion(
            item,
            quantity,
        )

    @staticmethod
    def _pokemon_family_stages(
        pokemon: dict[str, Any],
    ) -> list[str]:
        """Return catchable/evolution stages in acquisition order."""

        typed_stages = pokemon.get("types", {})
        if isinstance(typed_stages, dict) and typed_stages:
            stages_from_types = [
                str(stage_name).strip()
                for stage_name in typed_stages
                if str(stage_name).strip()
            ]
            if stages_from_types:
                return stages_from_types

        stages: list[str] = []

        acquire_as = str(pokemon.get("acquire_as") or "").strip()
        if acquire_as:
            stages.append(acquire_as)

        for step in pokemon.get("evolution_steps", []):
            if not isinstance(step, dict):
                continue
            from_name = str(step.get("from") or "").strip()
            to_name = str(step.get("to") or "").strip()
            if from_name and from_name not in stages:
                stages.append(from_name)
            if to_name and to_name not in stages:
                stages.append(to_name)

        final_name = str(pokemon.get("pokemon") or "").strip()
        if final_name and final_name not in stages:
            stages.append(final_name)

        return stages or ["Pokémon"]

    def _show_pokemon_acquired_prompt(
        self,
        pokemon: dict[str, Any],
    ) -> None:
        """Choose the caught evolution stage, then open a prefilled editor row."""

        stages = [self._planned_stage_name(pokemon, stage)
                  for stage in self._pokemon_family_stages(pokemon)]
        self._caught_planner_pokemon_id = str(pokemon.get("id") or "")
        default_stage = stages[0]

        self._caught_stage_selector = ft.Dropdown(
            label="Which Pokémon did you catch?",
            value=default_stage,
            options=[
                ft.DropdownOption(key=stage, text=stage)
                for stage in stages
            ],
            width=320,
        )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Congratulations!",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Column(
            controls=[
                ft.Text(
                    (
                        "Choose the evolution stage you caught. My Team will "
                        "open with that Pokémon's name already entered so you "
                        "can add the rest of its information."
                    ),
                    color=TEXT_SECONDARY,
                ),
                self._caught_stage_selector,
                ft.Text(
                    (
                        "Saving the Pokémon to either your active party or "
                        "My Box will mark this Journey objective as acquired. "
                        "Its marker will then be removed from the map, but the "
                        "objective will remain in your Team Planner."
                    ),
                    color=TEXT_MUTED,
                    size=12,
                ),
            ],
            spacing=14,
            tight=True,
        )

        actions: list[ft.Control] = [
            ft.Button(
                content="Not Yet",
                on_click=self._close_pokemon_acquired_prompt,
            )
        ]
        if self.on_go_to_my_team is not None:
            actions.append(
                ft.Button(
                    content="Add in My Team",
                    icon=ft.Icons.GROUP_ROUNDED,
                    bgcolor=PRIMARY_BLUE,
                    color=TEXT_PRIMARY,
                    icon_color=TEXT_PRIMARY,
                    on_click=self._go_to_my_team_from_prompt,
                )
            )
        dialog.actions = actions
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)

    def _close_pokemon_acquired_prompt(
        self,
        event: ft.Event[ft.Button] | None = None,
    ) -> None:
        del event
        self._caught_stage_selector = None
        self._caught_planner_pokemon_id = None
        self.page.pop_dialog()
        self.page.update()

    @staticmethod
    def _my_team_pokemon_name(
        pokemon_name: object,
    ) -> str:
        """Convert a Journey display/form name to My Team's canonical name."""

        name = str(pokemon_name or "").strip()

        return normalized_display_name(name)

    def _go_to_my_team_from_prompt(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        del event

        selected_stage = ""
        if self._caught_stage_selector is not None:
            selected_stage = str(
                self._caught_stage_selector.value or ""
            ).strip()

        if not selected_stage:
            return

        preference = self.planned_pokemon_forms.get(
            self._caught_planner_pokemon_id or "", {}
        )
        self._caught_stage_selector = None
        self._caught_planner_pokemon_id = None
        self.page.pop_dialog()

        if self.on_go_to_my_team is not None:
            preferred_form = preference.get("form", "")
            # Only replace the final species, not a pre-evolution stage.
            if preferred_form and preferred_form.startswith((
                "Kantonian ", "Alolan ", "Unovan ", "Hoennian ",
                "Johtonian ",
            )) and preferred_form.split(" ", 1)[1].casefold() == selected_stage.casefold():
                selected_stage = preferred_form
            self.on_go_to_my_team(
                self._my_team_pokemon_name(selected_stage)
            )

    @staticmethod
    def _build_page_intro() -> ft.Control:
        return ft.Column(
            controls=[
                ft.Text(
                    "My Journey",
                    size=TEXT_SIZE_PAGE_TITLE,
                    weight=ft.FontWeight.BOLD,
                    font_family=FONT_FAMILY_HEADER,
                    color=TEXT_PRIMARY,
                ),
                ft.Text(
                    "Plan what matters before the next battle: track progress, "
                    "review active objectives, and prepare future team additions.",
                    size=TEXT_SIZE_BODY_LARGE,
                    color=TEXT_SECONDARY,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            spacing=6,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _build_journey_actions(self) -> ft.Control:
        """Distinctly colored operational actions, separate from navigation."""
        def action(label: str, icon: str, callback, color: str):
            return ft.Button(
                content=label, icon=icon, on_click=callback,
                disabled=callback is None,
                bgcolor=color, color="#FFFFFF", icon_color="#FFFFFF",
                style=ft.ButtonStyle(
                    padding=ft.Padding.symmetric(horizontal=22, vertical=15),
                ),
            )

        return ft.Row(
            controls=[
                action("Export Journey", ft.Icons.DOWNLOAD_OUTLINED,
                       self.on_export_journey, "#73508A"),
                action("Load Journey", ft.Icons.UPLOAD_FILE_OUTLINED,
                       self.on_load_journey, PRIMARY_BLUE),
                action("Start New Journey", ft.Icons.EXPLORE_OUTLINED,
                       (lambda event: self.on_start_new_journey())
                       if self.on_start_new_journey is not None else None,
                       "#4DA56A"),
            ],
            wrap=True, spacing=12, run_spacing=12,
            alignment=ft.MainAxisAlignment.CENTER,
        )

    def _item_status(self, item: dict[str, Any]) -> str:
        item_id = str(item.get("id", ""))
        required = self._required_item_quantity(item_id)
        obtained = self.item_quantities.get(item_id, 0)
        if obtained >= required:
            return "obtained"

        sources = item.get("sources", [])
        if any(
            int(source.get("required_badge", 0)) <= self.earned_badges
            for source in sources
        ):
            return "available"
        return "unavailable"

    @staticmethod
    def _pokemon_acquisitions(
        pokemon: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Return primary and alternate acquisition sources."""

        acquisitions: list[dict[str, Any]] = []

        primary = pokemon.get("primary_acquisition")
        if isinstance(primary, dict):
            acquisitions.append(primary)

        alternates = pokemon.get("alternate_acquisitions", [])
        if isinstance(alternates, list):
            acquisitions.extend(
                acquisition
                for acquisition in alternates
                if isinstance(acquisition, dict)
            )

        return acquisitions

    @staticmethod
    def _pokemon_acquisition_required_badge(
        pokemon: dict[str, Any],
        acquisition: dict[str, Any],
    ) -> int:
        """Resolve one acquisition source's badge requirement."""

        source_badge = acquisition.get("required_badge")
        if (
            isinstance(source_badge, int)
            and not isinstance(source_badge, bool)
        ):
            return source_badge

        return int(pokemon.get("required_badge", 0))

    def _pokemon_status(self, pokemon: dict[str, Any]) -> str:
        pokemon_id = str(pokemon.get("id", ""))
        if self.pokemon_obtained.get(pokemon_id, False):
            return "obtained"

        acquisitions = self._pokemon_acquisitions(pokemon)
        required_badges = [
            self._pokemon_acquisition_required_badge(
                pokemon,
                acquisition,
            )
            for acquisition in acquisitions
        ]
        required_badge = (
            min(required_badges)
            if required_badges
            else int(pokemon.get("required_badge", 0))
        )

        return (
            "available"
            if required_badge <= self.earned_badges
            else "unavailable"
        )

    @staticmethod
    def _status_icon(status: str, tooltip: str | None = None) -> ft.Icon:
        if status == "obtained":
            return ft.Icon(
                ft.Icons.CHECK_CIRCLE_ROUNDED,
                color=PRIMARY_BLUE,
                size=22,
                tooltip=tooltip or "Obtained",
            )
        if status == "available":
            return ft.Icon(
                ft.Icons.ERROR_ROUNDED,
                color=SUCCESS,
                size=22,
                tooltip=tooltip or "Available",
            )
        return ft.Icon(
            ft.Icons.BLOCK_ROUNDED,
            color=DANGER,
            size=22,
            tooltip=tooltip or "Unavailable",
        )

    def _current_objective_ids(self) -> list[str]:
        """Return the prioritized objective IDs shown in Current Objectives."""

        objective_ids: list[str] = []

        # 1. Currently catchable Pokémon.
        for pokemon in self.pokemon:
            if self._pokemon_status(pokemon) not in {"available", "unverified"}:
                continue

            objective_ids.append(
                f"pokemon:{pokemon.get('id', '')}"
            )

        available_items = [
            item
            for item in self._checklist_items()
            if self._item_status(item) in {"available", "unverified"}
        ]

        prioritized_item_groups = [
            [
                item
                for item in available_items
                if str(item.get("category", "")) == "evolution_item"
            ],
            [
                item
                for item in available_items
                if str(item.get("category", "")) == "held_item"
            ],
            [
                item
                for item in available_items
                if str(item.get("category", ""))
                not in {"evolution_item", "held_item"}
            ],
        ]

        for item_group in prioritized_item_groups:
            for item in item_group:
                objective_ids.append(
                    f"item:{item.get('id', '')}"
                )

        return objective_ids[:6]

    def _build_current_objectives_card(self) -> ft.Control:
        """Build the six highest-priority objectives available right now."""

        objectives: list[ft.Control] = []
        current_objective_ids = set(self._current_objective_ids())

        # 1. Currently catchable Pokémon.
        for pokemon in self.pokemon:
            objective_id = f"pokemon:{pokemon.get('id', '')}"
            if objective_id not in current_objective_ids:
                continue

            objectives.append(
                self._build_objective_row(
                    objective_id=objective_id,
                    status=self._pokemon_status(pokemon),
                    title=str(pokemon.get("pokemon", "Unknown Pokémon")),
                    detail=self._pokemon_acquisition_text(pokemon),
                    sprite_asset=self._normalized_pokemon_sprite_asset(
                        (
                            pokemon.get("marker_pokemon")
                            or pokemon.get("acquire_as")
                            or pokemon.get("pokemon")
                        ),
                        pokemon.get("marker_asset"),
                    ),
                    sprite_size=52,
                    sprite_box_size=56,
                    action=self._build_pokemon_obtained_action(
                        pokemon,
                        "available",
                    ),
                )
            )

        available_items = [
            item
            for item in self._checklist_items()
            if self._item_status(item) in {"available", "unverified"}
        ]

        # 2. Evolution items required by planned Pokémon.
        prioritized_item_groups = [
            [
                item
                for item in available_items
                if str(item.get("category", "")) == "evolution_item"
            ],
            # 3. Currently attainable held items.
            [
                item
                for item in available_items
                if str(item.get("category", "")) == "held_item"
            ],
            # 4. Any other currently attainable checklist items.
            [
                item
                for item in available_items
                if str(item.get("category", ""))
                not in {"evolution_item", "held_item"}
            ],
        ]

        for item_group in prioritized_item_groups:
            for item in item_group:
                objective_id = f"item:{item.get('id', '')}"
                if objective_id not in current_objective_ids:
                    continue

                objectives.append(
                    self._build_objective_row(
                        objective_id=objective_id,
                        status=self._item_status(item),
                        title=self._item_display_name(item),
                        detail=self._current_item_source_text(item),
                        sprite_asset=self._marker_asset_for_record(
                            {
                                "marker_asset": item.get("marker_asset"),
                                "item_id": item.get("id"),
                                "category": item.get("category"),
                                "move_type": item.get("move_type"),
                                "title": self._item_display_name(item),
                            }
                        ),
                        action=self._build_item_progress_control(
                            item,
                            compact=True,
                        ),
                    )
                )

        if not objectives:
            objectives.append(
                ft.Text(
                    "No objectives are currently available.",
                    size=14,
                    color=TEXT_MUTED,
                    italic=True,
                )
            )

        return self._build_card(
            title="Current Objectives",
            icon=ft.Icons.FACT_CHECK_OUTLINED,
            subtitle=(
                "Highest-priority goals available at your current Badge count. "
                "Tap once to select; tap again to move to its map marker."
            ),
            body=ft.Column(
                controls=objectives,
                spacing=10,
            ),
            col={"xs": 12, "lg": 6},
            height=TOP_JOURNEY_CARD_HEIGHT,
        )

    def _select_objective_for_map(
        self,
        objective_id: str,
    ) -> None:
        """Select an objective, or focus its map marker on a second tap."""

        if not objective_id:
            return

        # A second tap on the already-selected objective is an explicit request
        # to navigate to its map marker. Selection itself never moves the page.
        if objective_id == self._selected_map_objective_id:
            self.page.run_task(self._focus_selected_map_objective)
            return

        previous_objective_id = self._selected_map_objective_id
        self._selected_map_objective_id = objective_id
        self._map_marker_pulse_token += 1
        self._selected_marker_pulse_scale = 1.20
        previous_id = previous_objective_id or ""

        # Marker controls may be replaced by a filter change, a page refresh, or
        # a responsive map-size event. Rebuild from selection state instead of
        # mutating references that may already have been frozen by Flet.
        self._refresh_visible_map_markers()

        for row_container in self._objective_row_containers.get(
            previous_id,
            [],
        ):
            row_container.bgcolor = self._selected_row_color(False)
            row_container.border = self._selected_row_border(False)

        for row_container in self._objective_row_containers.get(
            objective_id,
            [],
        ):
            row_container.bgcolor = self._selected_row_color(True)
            row_container.border = self._selected_row_border(True)

        for data_row in self._objective_data_rows.get(previous_id, []):
            data_row.color = None

        for data_row in self._objective_data_rows.get(objective_id, []):
            data_row.color = ft.Colors.with_opacity(0.16, PRIMARY_BLUE)

        self.page.update()

        # First tap gives immediate visual confirmation without navigating away.
        self.page.run_task(self._pulse_selected_markers)

    async def _focus_selected_map_objective(self) -> None:
        """Scroll to the selected marker, then animate it for re-orientation."""

        await self._scroll_to_selected_marker()
        await asyncio.sleep(0.16)
        await self._pulse_selected_markers()

    async def _pulse_selected_markers(self) -> None:
        """Bounce selected markers by rebuilding from transient scale state.

        Marker controls are never mutated after mounting. Each animation frame
        changes a view-state value and rebuilds the live marker layer, so map
        filtering and responsive size changes cannot leave this task holding
        frozen controls. A token cancels an older pulse when another objective
        is selected.
        """

        objective_id = self._selected_map_objective_id
        if not objective_id:
            return

        pulse_token = self._map_marker_pulse_token
        frames = [
            (0.76, 0.24),
            (1.58, 0.52),
            (0.96, 0.24),
            (1.42, 0.42),
            (1.08, 0.22),
            (1.26, 0.30),
            (1.20, 0.0),
        ]

        for scale, delay in frames:
            if (
                pulse_token != self._map_marker_pulse_token
                or objective_id != self._selected_map_objective_id
            ):
                return

            self._selected_marker_pulse_scale = scale
            self._refresh_visible_map_markers()

            if delay > 0:
                await asyncio.sleep(delay)

    async def _scroll_to_selected_marker(self) -> None:
        """Center the selected objective's marker in one scroll animation."""

        scroll_key = self._selected_marker_anchor_key
        if not self._selected_map_objective_id or not scroll_key:
            return

        if self.on_scroll_to is not None:
            await self.on_scroll_to(
                scroll_key=scroll_key,
                duration=420,
                curve=ft.AnimationCurve.EASE_OUT_CUBIC,
            )
            return

        await self.page.scroll_to(
            scroll_key=scroll_key,
            duration=420,
            curve=ft.AnimationCurve.EASE_OUT_CUBIC,
        )

    @staticmethod
    def _map_location_ids(
        acquisition: dict[str, Any],
    ) -> list[str]:
        """Return canonical map-location IDs from Journey data."""

        raw_locations = acquisition.get("map_locations", [])
        if not isinstance(raw_locations, list):
            return []

        return [
            str(location_id).strip()
            for location_id in raw_locations
            if str(location_id).strip()
        ]

    @staticmethod
    def _source_marker_status(
        objective_status: str,
        required_badge: int,
        earned_badges: int,
    ) -> str:
        """Resolve marker state for one specific acquisition source."""

        if objective_status == "obtained":
            return "obtained"
        if required_badge <= earned_badges:
            return "available"
        return "unavailable"

    @staticmethod
    def _normalized_pokemon_sprite_asset(
        pokemon_name: object,
        fallback_asset: object = None,
    ) -> str | None:
        """Return a tightly cropped runtime sprite for a Pokémon."""

        name = str(pokemon_name or "").strip()
        if name:
            normalized_asset = get_sprite_src(
                name,
                use_texture=False,
                normalized=True,
            )
            if normalized_asset:
                return normalized_asset

        fallback = str(fallback_asset or "").strip()
        return fallback or None

    def _marker_asset_for_record(
        self,
        record: dict[str, Any],
    ) -> str | None:
        """Resolve a sprite from the catalog ID, or derive TM/TR type at runtime."""

        explicit_asset = str(record.get("marker_asset") or "").strip()

        if str(record.get("kind") or "").strip().lower() == "pokemon":
            return self._normalized_pokemon_sprite_asset(
                record.get("marker_pokemon") or record.get("title"),
                explicit_asset,
            )

        if explicit_asset:
            return explicit_asset

        item_id = str(record.get("item_id") or "").strip()
        if item_id in ITEM_MARKER_ASSETS:
            return ITEM_MARKER_ASSETS[item_id]

        category = str(record.get("category", "")).strip().lower()
        if category not in {"tm", "tr"}:
            return None

        move_type = str(record.get("move_type") or "").strip().lower()
        if not move_type:
            title = str(record.get("title") or "").strip()

            move_name = re.sub(
                r"^(?:TM|TR)\d{2}\s+",
                "",
                title,
            ).strip()

            move_name = re.sub(
                r"\s+×\d+$",
                "",
                move_name,
            ).strip()

            move_type = self._move_type_by_name.get(
                move_name.casefold(),
                "",
            )

        if move_type:
            return f"raw/pokesprite/items/{category}/{move_type}.png"
        return None

    @staticmethod
    def _record_objective_ids(
        record: dict[str, Any],
    ) -> list[str]:
        """Return every objective represented by one map marker."""

        raw_ids = record.get("objective_ids")
        if isinstance(raw_ids, list):
            objective_ids = [
                str(objective_id).strip()
                for objective_id in raw_ids
                if str(objective_id).strip()
            ]
            if objective_ids:
                return objective_ids

        objective_id = str(record.get("objective_id", "")).strip()
        return [objective_id] if objective_id else []

    def _record_matches_selected_objective(
        self,
        record: dict[str, Any],
    ) -> bool:
        """Return whether a marker represents the selected objective."""

        selected_id = self._selected_map_objective_id
        return bool(
            selected_id
            and selected_id in self._record_objective_ids(record)
        )

    @staticmethod
    def _watt_price_from_source(source: dict[str, Any]) -> str:
        """Extract a display-ready Watt price from a trader source."""

        detail = str(source.get("location_detail", ""))
        match = re.search(
            r"(?:costs?|for)\s+([\d,]+)\s*W\b",
            detail,
            flags=re.IGNORECASE,
        )
        return f"{match.group(1)} W" if match else "Price varies"

    def _show_map_marker_details(
        self,
        record: dict[str, Any],
    ) -> None:
        """Show marker details in a tap-friendly dialog."""

        self._selected_marker_record = record

        dialog = ft.AlertDialog()
        dialog.modal = False
        dialog.title = ft.Text(
            str(record.get("title", "Journey objective")),
            weight=ft.FontWeight.BOLD,
            color=TEXT_PRIMARY,
        )
        dialog_controls: list[ft.Control] = [
            ft.Text(
                str(record.get("location", "Location unavailable")),
                size=15,
                weight=ft.FontWeight.W_600,
                color=TEXT_SECONDARY,
            ),
            ft.Text(
                str(record.get("detail", "")),
                size=13,
                color=TEXT_MUTED,
            ),
        ]

        watts_trader_items = record.get("watts_trader_items")
        if isinstance(watts_trader_items, list) and watts_trader_items:
            dialog_controls.append(ft.Divider(height=10))
            dialog_controls.append(
                ft.Text(
                    "Journey Checklist TRs",
                    size=13,
                    weight=ft.FontWeight.W_600,
                    color=TEXT_SECONDARY,
                )
            )
            for trader_item in watts_trader_items:
                if not isinstance(trader_item, dict):
                    continue
                dialog_controls.append(
                    ft.Text(
                        (
                            f"{str(trader_item.get('title', 'TR'))}"
                            f" — {str(trader_item.get('price', 'Price varies'))}"
                        ),
                        size=13,
                        color=TEXT_PRIMARY,
                    )
                )
        else:
            status = str(record.get("status", "")).strip().lower()
            required_badge = record.get("required_badge", 0)

            if (
                status == "unavailable"
                and isinstance(required_badge, int)
                and not isinstance(required_badge, bool)
                and required_badge > self.earned_badges
            ):
                badge_word = (
                    "Gym Badge"
                    if required_badge == 1
                    else "Gym Badges"
                )
                status_text = (
                    f"Status: Unavailable — "
                    f"{required_badge} {badge_word} required"
                )
            else:
                status_text = f"Status: {status.title()}"

            dialog_controls.append(
                ft.Text(
                    status_text,
                    size=13,
                    color=TEXT_SECONDARY,
                )
            )

        if record.get("map_display_mode") == "representative":
            dialog_controls.append(
                ft.Text(
                    "Representative location; additional sources are available.",
                    size=12,
                    color=TEXT_MUTED,
                    italic=True,
                )
            )

        dialog.content = ft.Column(
            controls=dialog_controls,
            spacing=8,
            tight=True,
        )
        dialog.actions = [
            ft.Button(
                content="Close",
                on_click=lambda: self.page.pop_dialog(),
            )
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)

    def _marker_records(self) -> list[dict[str, Any]]:
        """Build markers directly from canonical map_locations IDs."""

        records: list[dict[str, Any]] = []
        watts_trader_items: list[dict[str, str]] = []

        for item in self._checklist_items():
            item_id = str(item.get("id", "")).strip()
            if not item_id:
                continue

            objective_id = f"item:{item_id}"
            objective_status = self._item_status(item)
            if objective_status == "obtained":
                continue

            title = self._item_display_name(item)
            category = str(item.get("category", "item"))
            seen_locations: set[str] = set()

            for source in item.get("sources", []):
                if not isinstance(source, dict):
                    continue

                required_badge = int(source.get("required_badge", 0))
                marker_status = self._source_marker_status(
                    objective_status,
                    required_badge,
                    self.earned_badges,
                )
                source_method = str(source.get("method", ""))

                if (
                    category.lower() == "tr"
                    and source_method == "watt_trader"
                ):
                    watts_trader_items.append({
                        "objective_id": objective_id,
                        "title": title,
                        "price": self._watt_price_from_source(source),
                        "status": marker_status,
                    })
                    continue

                map_location_ids = self._map_location_ids(source)

                raw_display_locations = source.get(
                    "map_display_locations",
                    [],
                )
                if isinstance(raw_display_locations, list):
                    display_locations = [
                        str(location_id).strip()
                        for location_id in raw_display_locations
                        if str(location_id).strip()
                    ]
                    if display_locations:
                        map_location_ids = display_locations

                map_display_mode = str(
                    source.get("map_display_mode") or "all"
                ).strip()

                for location_id in map_location_ids:
                    if location_id in seen_locations:
                        continue

                    coordinates = MAP_LOCATION_COORDINATES.get(location_id)
                    if coordinates is None:
                        continue

                    seen_locations.add(location_id)
                    x, y = coordinates
                    records.append({
                        "objective_id": objective_id,
                        "title": title,
                        "location_id": location_id,
                        "location": MAP_LOCATION_LABELS.get(
                            location_id,
                            location_id.replace("_", " ").title(),
                        ),
                        "detail": str(source.get("location_detail", "")),
                        "source_method": source_method,
                        "map_display_mode": map_display_mode,
                        "status": marker_status,
                        "required_badge": required_badge,
                        "kind": "item",
                        "item_id": item_id,
                        "category": category,
                        "move_type": str(item.get("move_type") or ""),
                        "marker_asset": str(item.get("marker_asset") or ""),
                        "x": x,
                        "y": y,
                    })

        if watts_trader_items:
            coordinates = MAP_LOCATION_COORDINATES.get("meetup_spot")
            if coordinates is not None:
                x, y = coordinates
                represented_ids = [
                    item["objective_id"]
                    for item in watts_trader_items
                ]
                statuses = {
                    item["status"]
                    for item in watts_trader_items
                }
                shared_status = (
                    "available"
                    if "available" in statuses
                    else "unavailable"
                    if "unavailable" in statuses
                    else "obtained"
                )
                records.append({
                    "objective_id": "group:watts_traders",
                    "objective_ids": represented_ids,
                    "title": "Watts Traders",
                    "location_id": "meetup_spot",
                    "location": "Meetup Spot",
                    "detail": (
                        "Available from Watts Traders, located at the "
                        "Meetup Spot, Dappled Grove, East Lake Axewell, "
                        "Giant's Seat, Bridge Field, Giant's Cap, and "
                        "Hammerlocke Hills."
                    ),
                    "source_method": "watt_trader_group",
                    "map_display_mode": "representative",
                    "status": shared_status,
                    "required_badge": 0,
                    "kind": "item",
                    "category": "tr",
                    "marker_asset": "",
                    "watts_trader_items": watts_trader_items,
                    "x": x,
                    "y": y,
                })

        for pokemon in self.pokemon:
            pokemon_id = str(pokemon.get("id", "")).strip()
            if not pokemon_id:
                continue

            acquisitions = self._pokemon_acquisitions(pokemon)
            if not acquisitions:
                continue

            objective_id = f"pokemon:{pokemon_id}"
            objective_status = self._pokemon_status(pokemon)
            if objective_status == "obtained":
                continue

            title = str(pokemon.get("pokemon", "Unknown Pokémon"))

            for acquisition in acquisitions:
                required_badge = (
                    self._pokemon_acquisition_required_badge(
                        pokemon,
                        acquisition,
                    )
                )
                marker_status = self._source_marker_status(
                    objective_status,
                    required_badge,
                    self.earned_badges,
                )

                for location_id in self._map_location_ids(acquisition):
                    coordinates = MAP_LOCATION_COORDINATES.get(location_id)
                    if coordinates is None:
                        continue

                    x, y = coordinates
                    records.append({
                        "objective_id": objective_id,
                        "title": title,
                        "location_id": location_id,
                        "location": MAP_LOCATION_LABELS.get(
                            location_id,
                            location_id.replace("_", " ").title(),
                        ),
                        "detail": str(
                            acquisition.get("availability_note", "")
                        ),
                        "status": marker_status,
                        "required_badge": required_badge,
                        "kind": "pokemon",
                        "category": "pokemon",
                        "source_method": str(
                            acquisition.get("method", "")
                        ),
                        "minimum_star_level": acquisition.get(
                            "minimum_star_level"
                        ),
                        "marker_pokemon": str(
                            pokemon.get("marker_pokemon")
                            or pokemon.get("acquire_as")
                            or pokemon.get("pokemon")
                            or ""
                        ),
                        "marker_asset": str(
                            pokemon.get("marker_asset") or ""
                        ),
                        "x": x,
                        "y": y,
                    })

        return records

    @staticmethod
    def _map_marker_shadow(selected: bool) -> ft.BoxShadow:
        """Return the persistent visual treatment for a map marker."""

        return ft.BoxShadow(
            blur_radius=20 if selected else 7,
            spread_radius=4 if selected else 0,
            color=ft.Colors.with_opacity(
                0.72 if selected else 0.30,
                PRIMARY_BLUE if selected else ft.Colors.BLACK,
            ),
        )

    @staticmethod
    def _marker_scroll_key(
        record: dict[str, Any],
        marker_index: int,
    ) -> str:
        """Return a stable, unique scroll key for one rendered map marker."""

        objective_part = "-".join(
            MyJourneyView._record_objective_ids(record)
        ) or "objective"
        location_part = str(
            record.get("location_id", "location")
        ).strip() or "location"

        return (
            f"journey-marker-{objective_part}-"
            f"{location_part}-{marker_index}"
        )

    @staticmethod
    def _marker_collision_offset_y(
        record: dict[str, Any],
    ) -> float:
        """Return the marker's vertical collision fan-out adjustment."""

        collision_index = int(record.get("collision_index", 0))
        collision_count = int(record.get("collision_count", 1))
        if collision_count <= 1:
            return 0.0

        collision_offsets = [
            (-23.0, -17.0),
            (23.0, 17.0),
            (23.0, -17.0),
            (-23.0, 17.0),
            (0.0, -26.0),
            (0.0, 26.0),
        ]
        return collision_offsets[
            collision_index % len(collision_offsets)
        ][1]

    def _marker_center_anchor(
        self,
        record: dict[str, Any],
        marker_index: int,
    ) -> ft.Container:
        """Build an invisible scroll target that centers one map marker."""

        viewport_height = float(self.page.height or 760)
        marker_center_y = (
            float(record["y"]) * self._map_render_height
            + self._marker_collision_offset_y(record)
        )
        anchor_top = max(
            0.0,
            marker_center_y - viewport_height / 2,
        )
        anchor_key = (
            f"{self._marker_scroll_key(record, marker_index)}-center"
        )

        return ft.Container(
            key=ft.ScrollKey(anchor_key),
            width=1,
            height=1,
            left=0,
            top=anchor_top,
            opacity=0.0,
        )

    def _build_map_marker(
        self,
        record: dict[str, Any],
        marker_index: int,
    ) -> ft.Container:
        """Render one persistent sprite-based map marker."""

        objective_id = str(record["objective_id"])
        status = str(record["status"])
        selected = self._record_matches_selected_objective(record)

        if status == "obtained":
            status_icon = ft.Icons.CHECK_ROUNDED
            marker_color = PRIMARY_BLUE
        elif status == "available":
            status_icon = ft.Icons.PRIORITY_HIGH_ROUNDED
            marker_color = SUCCESS
        else:
            status_icon = ft.Icons.BLOCK_ROUNDED
            marker_color = DANGER

        marker_asset = self._marker_asset_for_record(record)

        # Normalized Pokémon sprites have transparent padding cropped away,
        # so they no longer need oversized marker boxes to look substantial.
        if record["kind"] == "pokemon":
            marker_size = 60
            sprite_size = 56
        else:
            marker_size = 48
            sprite_size = 42

        collision_index = int(record.get("collision_index", 0))
        collision_count = int(record.get("collision_count", 1))
        collision_x = 0.0
        collision_y = 0.0

        if collision_count > 1:
            collision_offsets = [
                (-23.0, -17.0),
                (23.0, 17.0),
                (23.0, -17.0),
                (-23.0, 17.0),
                (0.0, -29.0),
                (0.0, 29.0),
            ]
            collision_x, collision_y = collision_offsets[
                collision_index % len(collision_offsets)
            ]

        if record.get("source_method") == "watt_trader_group":
            main_visual: ft.Control = ft.Icon(
                ft.Icons.BOLT_ROUNDED,
                size=28,
                color="#FFD54F",
            )
        elif marker_asset is not None:
            main_visual = ft.Image(
                src=marker_asset,
                width=sprite_size,
                height=sprite_size,
                fit=ft.BoxFit.CONTAIN,
                error_content=ft.Icon(
                    ft.Icons.LOCATION_ON_ROUNDED,
                    size=22,
                    color="#07120B",
                ),
            )
        else:
            main_visual = ft.Icon(
                ft.Icons.LOCATION_ON_ROUNDED,
                size=22,
                color="#07120B",
            )

        marker = ft.Container(
            key=ft.ScrollKey(
                self._marker_scroll_key(record, marker_index)
            ),
            content=ft.Stack(
                controls=[
                    ft.Container(
                        content=main_visual,
                        width=marker_size,
                        height=marker_size,
                        alignment=ft.Alignment.CENTER,
                        shadow=ft.BoxShadow(
                            blur_radius=7,
                            spread_radius=0,
                            color=ft.Colors.with_opacity(
                                0.30,
                                ft.Colors.BLACK,
                            ),
                        ),
                    ),
                    ft.Container(
                        content=ft.Icon(
                            status_icon,
                            size=11,
                            color=ft.Colors.WHITE,
                        ),
                        width=18,
                        height=18,
                        bgcolor=marker_color,
                        border=ft.Border.all(1.5, ft.Colors.WHITE),
                        border_radius=10,
                        right=0,
                        bottom=0,
                        alignment=ft.Alignment.CENTER,
                    ),
                ],
                width=marker_size + 5,
                height=marker_size + 5,
                clip_behavior=ft.ClipBehavior.NONE,
            ),
            width=marker_size + 5,
            height=marker_size + 5,
            left=(
                float(record["x"]) * self._map_render_width
                - marker_size / 2
                + collision_x
            ),
            top=(
                float(record["y"]) * self._map_render_height
                - marker_size / 2
                + collision_y
            ),
            opacity=1.0,
            scale=(
                self._selected_marker_pulse_scale
                if selected
                else 1.0
            ),
            shadow=self._map_marker_shadow(selected),
            animate_scale=ft.Animation(
                300,
                ft.AnimationCurve.EASE_OUT_BACK,
            ),
            on_click=lambda: self._handle_map_marker_click(record),
        )

        for represented_objective_id in self._record_objective_ids(record):
            self._map_markers_by_objective.setdefault(
                represented_objective_id,
                [],
            ).append(marker)

        return marker

    def _handle_map_marker_click(
        self,
        record: dict[str, Any],
    ) -> None:
        """Select a marker and open its mobile-friendly details."""

        represented_ids = self._record_objective_ids(record)
        selected_id = self._selected_map_objective_id
        if selected_id not in represented_ids and represented_ids:
            self._select_objective_for_map(represented_ids[0])
        self._show_map_marker_details(record)

    def _build_badge_tracker_card(self) -> ft.Control:
        """Build the layered Sword badge coin."""

        base_coin_size = 390.0

        # Normalized visual centers of the manually traced badge polygons.
        badge_button_centers = [
            (0.631, 0.808),  # Grass
            (0.783, 0.279),  # Water
            (0.535, 0.534),  # Fire
            (0.268, 0.740),  # Fighting
            (0.834, 0.548),  # Fairy
            (0.541, 0.137),  # Rock
            (0.379, 0.367),  # Dark
            (0.177, 0.367),  # Dragon
        ]

        frame_image = ft.Image(
            src=BADGE_FRAME_ASSET,
            width=base_coin_size,
            height=base_coin_size,
            fit=ft.BoxFit.CONTAIN,
            semantics_label="Galar badge coin frame",
        )
        coin_layers: list[ft.Control] = [frame_image]
        badge_images: list[ft.Image] = []

        for index, (badge_name, badge_asset) in enumerate(self.badge_layers):
            earned = index < self.earned_badges
            next_badge = (
                index == self.earned_badges
                and self.earned_badges < len(self.badge_layers)
            )

            if earned:
                opacity = 1.0
            elif next_badge:
                opacity = 0.28
            else:
                opacity = 0.0

            badge_image = ft.Image(
                src=badge_asset,
                width=base_coin_size,
                height=base_coin_size,
                fit=ft.BoxFit.CONTAIN,
                opacity=opacity,
                semantics_label=(
                    badge_name
                    if earned or next_badge
                    else "Hidden future badge"
                ),
            )
            badge_images.append(badge_image)
            coin_layers.append(badge_image)

        badge_button: ft.Container | None = None
        button_icon: ft.Icon | None = None
        button_text: ft.Text | None = None
        center_x = 0.5
        center_y = 0.5

        if self.earned_badges < len(self.badge_layers):
            center_x, center_y = badge_button_centers[self.earned_badges]
            button_icon = ft.Icon(
                ft.Icons.MILITARY_TECH_ROUNDED,
                size=18,
                color="#07120B",
            )
            button_text = ft.Text(
                "Got it!",
                size=12,
                weight=ft.FontWeight.BOLD,
                color="#07120B",
                text_align=ft.TextAlign.CENTER,
            )
            badge_button = ft.Container(
                content=ft.Row(
                    controls=[button_icon, button_text],
                    spacing=7,
                    tight=True,
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                width=112,
                height=55,
                bgcolor=ft.Colors.with_opacity(0.68, SUCCESS),
                border_radius=27.5,
                alignment=ft.Alignment.CENTER,
                ink=True,
                on_click=lambda: self.page.run_task(
                    self._earn_next_badge
                ),
            )
            badge_button.left = center_x * base_coin_size - 56
            badge_button.top = center_y * base_coin_size - 27.5
            coin_layers.append(badge_button)

        coin_stack = ft.Stack(
            controls=coin_layers,
            width=base_coin_size,
            height=base_coin_size,
            clip_behavior=ft.ClipBehavior.NONE,
        )

        coin_host: ft.Container

        def handle_coin_size_change(event: Any) -> None:
            available_width = float(event.width or 0)
            if available_width <= 0:
                return

            rendered_size = min(base_coin_size, available_width)
            scale = rendered_size / base_coin_size

            frame_image.width = rendered_size
            frame_image.height = rendered_size
            for badge_image in badge_images:
                badge_image.width = rendered_size
                badge_image.height = rendered_size

            coin_stack.width = rendered_size
            coin_stack.height = rendered_size
            coin_host.height = rendered_size

            if badge_button is not None:
                button_width = 112 * scale
                button_height = 55 * scale
                badge_button.width = button_width
                badge_button.height = button_height
                badge_button.border_radius = button_height / 2
                badge_button.left = (
                    center_x * rendered_size - button_width / 2
                )
                badge_button.top = (
                    center_y * rendered_size - button_height / 2
                )

                if button_icon is not None:
                    button_icon.size = max(14, 18 * scale)
                if button_text is not None:
                    button_text.size = max(10, 12 * scale)

            coin_host.update()

        coin_host = ft.Container(
            content=coin_stack,
            width=float("inf"),
            height=base_coin_size,
            alignment=ft.Alignment.TOP_CENTER,
            clip_behavior=ft.ClipBehavior.NONE,
            on_size_change=handle_coin_size_change,
        )

        controls: list[ft.Control] = [coin_host]

        if self.earned_badges < len(self.badge_layers):
            next_badge_name = self.badge_layers[self.earned_badges][0]
            controls.append(
                ft.Text(
                    f"Next: {next_badge_name}",
                    size=14,
                    weight=ft.FontWeight.W_600,
                    color=TEXT_SECONDARY,
                    text_align=ft.TextAlign.CENTER,
                )
            )
        else:
            controls.append(
                ft.Text(
                    "All 8 badges earned",
                    size=14,
                    weight=ft.FontWeight.BOLD,
                    color=SUCCESS,
                    text_align=ft.TextAlign.CENTER,
                )
            )

        controls.append(
            ft.Text(
                f"{self.earned_badges} of 8 badges earned",
                size=13,
                color=TEXT_SECONDARY,
                text_align=ft.TextAlign.CENTER,
            )
        )

        return self._build_card(
            title="Badge Tracker",
            icon=ft.Icons.MILITARY_TECH_OUTLINED,
            subtitle=(
                "Earn badges in order. Select the button on the "
                "ghosted badge when it has been earned."
            ),
            body=ft.Column(
                controls=controls,
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            col={"xs": 12, "lg": 6},
            height=TOP_JOURNEY_CARD_HEIGHT,
        )


    async def _toggle_hide_obtained_items(
        self,
        event: ft.Event[ft.Checkbox],
    ) -> None:
        """Show or hide completed Journey Checklist item rows."""

        self._hide_obtained_items = bool(event.control.value)
        self._refresh()
        await self.app_state.save_journey_filter_preferences(
            hide_obtained_items=self._hide_obtained_items,
            hide_obtained_pokemon=self._hide_obtained_pokemon,
        )

    async def _toggle_hide_obtained_pokemon(
        self,
        event: ft.Event[ft.Checkbox],
    ) -> None:
        """Show or hide acquired Team Planner Pokémon rows."""

        self._hide_obtained_pokemon = bool(event.control.value)

        mounted_table = self._team_planner_table
        if mounted_table is not None:
            for objective_id in list(self._objective_data_rows):
                if objective_id.startswith("pokemon:"):
                    self._objective_data_rows.pop(objective_id, None)

            self._build_team_planner_card()
            rebuilt_table = self._team_planner_table

            if rebuilt_table is not None:
                mounted_table.rows = rebuilt_table.rows

            self._team_planner_table = mounted_table
            mounted_table.update()

        await self.app_state.save_journey_filter_preferences(
            hide_obtained_items=self._hide_obtained_items,
            hide_obtained_pokemon=self._hide_obtained_pokemon,
        )

    def _build_journey_checklist_card(self) -> ft.Control:
        rows: list[ft.DataRow] = []
        for item in self._checklist_items():
            item_id = str(item.get("id", ""))
            status = self._item_status(item)

            if self._hide_obtained_items and status == "obtained":
                continue

            manual_quantity = int(
                self.item_objectives.get(item_id, {}).get(
                    "manual_quantity_required",
                    0,
                )
            )
            derived_quantity = self.derived_item_requirements.get(
                item_id,
                0,
            )

            if manual_quantity > 0:
                remove_control: ft.Control = ft.IconButton(
                    icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                    icon_color=DANGER,
                    tooltip="Remove from Journey Checklist",
                    on_click=(
                        lambda event, objective_id=item_id:
                        self._request_remove_item_objective(
                            event,
                            objective_id,
                        )
                    ),
                )
            else:
                remove_control = ft.IconButton(
                    icon=ft.Icons.LINK_ROUNDED,
                    disabled=True,
                    tooltip=(
                        "Required by the Team Planner"
                        if derived_quantity > 0
                        else "Cannot remove"
                    ),
                )

            objective_id = f"item:{item_id}"
            rows.append(
                self._register_objective_data_row(
                    objective_id,
                    ft.DataRow(
                        cells=[
                            ft.DataCell(
                                ft.Container(
                                    content=ft.Text(
                                        self._item_display_name(item),
                                        color=TEXT_PRIMARY,
                                        weight=ft.FontWeight.W_600,
                                    ),
                                    padding=ft.Padding.only(right=7),
                                    border=ft.Border.only(
                                        right=ft.BorderSide(
                                            1,
                                            BORDER_DEFAULT,
                                        )
                                    ),
                                )
                            ),
                            ft.DataCell(
                                self._status_icon(
                                    status,
                                    self._item_status_tooltip(item, status),
                                )
                            ),
                            ft.DataCell(
                                ft.Text(
                                    self._item_location_text(item),
                                    color=TEXT_SECONDARY,
                                    size=13,
                                )
                            ),
                            ft.DataCell(
                                self._build_item_obtained_action(
                                    item,
                                    status,
                                )
                            ),
                            ft.DataCell(remove_control),
                        ],
                        color=(
                            ft.Colors.with_opacity(0.16, PRIMARY_BLUE)
                            if objective_id == self._selected_map_objective_id
                            else None
                        ),
                        on_select_change=(
                            lambda event, objective_id=objective_id:
                            self._select_objective_for_map(objective_id)
                        ),
                    ),
                )
            )

        checklist_widths = [150, 88, 240, 190, 92]
        table = fdt.DataTable2(
            columns=[
                fdt.DataColumn2(
                    label=ft.Text(
                        "Item",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    fixed_width=checklist_widths[0],
                ),
                fdt.DataColumn2(
                    label=ft.Text(
                        "Status",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    fixed_width=checklist_widths[1],
                ),
                fdt.DataColumn2(
                    label=ft.Text(
                        "Primary Location",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    size=fdt.DataColumnSize.L,
                ),
                fdt.DataColumn2(
                    label=ft.Text(
                        "Mark as obtained",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    fixed_width=checklist_widths[3],
                ),
                fdt.DataColumn2(
                    label=ft.Text(
                        "Remove",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    fixed_width=checklist_widths[4],
                ),
            ],
            rows=rows,
            fixed_left_columns=1,
            fixed_top_rows=1,
            fixed_columns_color=SURFACE,
            fixed_corner_color=SURFACE_RAISED,
            min_width=sum(checklist_widths),
            border=ft.Border.all(1, BORDER_DEFAULT),
            border_radius=12,
            heading_row_color=SURFACE_RAISED,
            column_spacing=12,
            horizontal_margin=8,
            data_row_height=72,
            heading_row_height=52,
            show_checkbox_column=False,
        )
        self._checklist_table = table

        toolbar = ft.ResponsiveRow(
            controls=[
                ft.Container(
                    content=ft.Checkbox(
                        label="Hide Obtained Items",
                        value=self._hide_obtained_items,
                        on_change=self._toggle_hide_obtained_items,
                    ),
                    col={"xs": 12, "sm": 6},
                    alignment=ft.Alignment.CENTER_LEFT,
                ),
                ft.Container(
                    content=ft.Button(
                        content="Add Objective",
                        icon=ft.Icons.ADD_ROUNDED,
                        bgcolor=SUCCESS,
                        color="#07120B",
                        icon_color="#07120B",
                        on_click=self._show_add_item_dialog,
                    ),
                    col={"xs": 12, "sm": 6},
                    alignment=ft.Alignment.CENTER_LEFT,
                ),
            ],
            columns=12,
            spacing=8,
            run_spacing=8,
        )

        body_controls: list[ft.Control] = [
            toolbar,
            ft.Text(
                "Tap once to select; tap again to move to its map marker. "
                "Swipe left or right to view more columns.",
                size=12,
                color=TEXT_MUTED,
                italic=True,
            ),
            table,
        ]

        return self._build_card(
            title="Journey Checklist",
            icon=ft.Icons.CHECKLIST_ROUNDED,
            subtitle=(
                ("Add items and TMs to your Journey and track " if self.app_state.game in ("Scarlet", "Violet") else "Add items, TMs, and TRs to your Journey and track ") +
                "their completion."
            ),
            body=ft.Column(
                controls=body_controls,
                spacing=12,
            ),
            col={"xs": 12, "lg": 6},
        )

    def _show_add_item_dialog(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        del event

        available_items = [
            item for item in self.items
            if str(item.get("id", "")).strip()
        ]
        if not available_items:
            return

        self._add_item_name_to_id = {
            str(item.get("name", "")).strip().casefold():
            str(item.get("id", "")).strip()
            for item in available_items
            if str(item.get("name", "")).strip()
        }
        suggestions = [
            ft.AutoCompleteSuggestion(
                key=str(item.get("name", "Unknown item")),
                value=str(item.get("name", "Unknown item")),
            )
            for item in available_items
        ]

        self._add_item_selector = ft.AutoComplete(
            value="",
            suggestions=suggestions,
            suggestions_max_height=280,
            width=420,
            on_change=self._handle_add_item_search_change,
            on_select=self._handle_add_item_search_select,
        )
        self._add_item_quantity = ft.TextField(
            label="Quantity",
            value="1",
            keyboard_type=ft.KeyboardType.NUMBER,
            width=120,
        )
        self._add_item_validation_text = ft.Text(
            "Choose an exact match from the suggestions.",
            color=TEXT_MUTED,
            size=12,
        )
        self._add_item_button = ft.Button(
            content="Add Objective",
            icon=ft.Icons.ADD_ROUNDED,
            bgcolor=SUCCESS,
            color="#07120B",
            icon_color="#07120B",
            disabled=True,
            on_click=self._confirm_add_item_objective,
        )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Add Journey Objective",
            weight=ft.FontWeight.BOLD,
            font_family=FONT_FAMILY_HEADER,
        )
        dialog.content = ft.Column(
            controls=[
                ft.Text(
                    "Search the current Sword item catalog. Start typing an item, TM, or TR name, then choose an exact suggestion. Adding an item already on the checklist increases its required quantity.",
                    color=TEXT_SECONDARY,
                ),
                ft.Text(
                    "Start typing an item, TM, or TR name here",
                    color=TEXT_PRIMARY,
                    size=13,
                    weight=ft.FontWeight.W_600,
                ),
                self._add_item_selector,
                self._add_item_validation_text,
                self._add_item_quantity,
                ft.Row(
                    controls=[
                        ft.Button(
                            content="Cancel",
                            on_click=self._close_add_item_dialog,
                        ),
                        self._add_item_button,
                    ],
                    spacing=12,
                    wrap=True,
                    alignment=ft.MainAxisAlignment.END,
                ),
            ],
            spacing=10,
            tight=True,
            scroll=ft.ScrollMode.AUTO,
            height=390,
        )
        dialog.actions = []
        self.page.show_dialog(dialog)

    def _selected_add_item_id(self) -> str:
        if self._add_item_selector is None:
            return ""
        entered_name = str(self._add_item_selector.value or "").strip().casefold()
        return self._add_item_name_to_id.get(entered_name, "")

    def _sync_add_item_validation(self) -> None:
        item_id = self._selected_add_item_id()
        has_input = bool(
            self._add_item_selector
            and str(self._add_item_selector.value or "").strip()
        )
        if self._add_item_button is not None:
            self._add_item_button.disabled = not bool(item_id)
        if self._add_item_validation_text is not None:
            if item_id:
                self._add_item_validation_text.value = "Ready to add to the Journey Checklist."
                self._add_item_validation_text.color = SUCCESS
            elif has_input:
                self._add_item_validation_text.value = "Choose an exact item name from the suggestions."
                self._add_item_validation_text.color = TEXT_MUTED
            else:
                self._add_item_validation_text.value = "Choose an exact match from the suggestions."
                self._add_item_validation_text.color = TEXT_MUTED
        if self._add_item_button is not None:
            self._add_item_button.update()
        if self._add_item_validation_text is not None:
            self._add_item_validation_text.update()

    def _handle_add_item_search_change(self, event: ft.Event[ft.AutoComplete]) -> None:
        del event
        self._sync_add_item_validation()

    def _handle_add_item_search_select(self, event: ft.AutoCompleteSelectEvent) -> None:
        del event
        self._sync_add_item_validation()

    def _clear_add_item_dialog_state(self) -> None:
        self._add_item_selector = None
        self._add_item_quantity = None
        self._add_item_button = None
        self._add_item_validation_text = None
        self._add_item_name_to_id = {}

    def _close_add_item_dialog(
        self,
        event: ft.Event[ft.Button] | None = None,
    ) -> None:
        del event
        self._clear_add_item_dialog_state()
        self.page.pop_dialog()
        self.page.update()

    def _confirm_add_item_objective(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        del event
        item_id = self._selected_add_item_id()
        quantity_text = str(
            self._add_item_quantity.value if self._add_item_quantity else "1"
        ).strip()
        try:
            quantity = int(quantity_text)
        except ValueError:
            quantity = 0

        if not item_id or quantity <= 0:
            self.page.show_dialog(ft.SnackBar(content=ft.Text(
                "Choose an exact objective and enter a quantity greater than zero."
            )))
            return

        self._clear_add_item_dialog_state()
        self.page.pop_dialog()
        self.page.run_task(self._add_item_objective, item_id, quantity)

    def _request_remove_item_objective(
        self,
        event: ft.Event[ft.IconButton],
        item_id: str,
    ) -> None:
        del event

        item = next(
            (
                entry
                for entry in self.items
                if str(entry.get("id", "")) == item_id
            ),
            None,
        )
        if item is None:
            return

        item_name = str(item.get("name", "this objective"))
        derived = self.derived_item_requirements.get(item_id, 0)

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            f"Remove {item_name}?",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Text(
            (
                "This removes the manually added checklist objective."
                + (
                    f" The Team Planner still requires {derived}, so "
                    "that linked quantity will remain."
                    if derived > 0
                    else ""
                )
            ),
            color=TEXT_SECONDARY,
        )
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=lambda: self.page.pop_dialog(),
            ),
            ft.Button(
                content="Remove",
                icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                bgcolor=DANGER,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=(
                    lambda event, objective_id=item_id:
                    self._confirm_remove_item_objective(
                        event,
                        objective_id,
                    )
                ),
            ),
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)

    def _confirm_remove_item_objective(
        self,
        event: ft.Event[ft.Button],
        item_id: str,
    ) -> None:
        del event
        self.page.pop_dialog()
        self.page.run_task(
            self._remove_manual_item_objective,
            item_id,
        )

    def _prepare_map_marker_records(self) -> list[dict[str, Any]]:
        """Build visible marker records and assign collision fan-out metadata."""

        marker_records = self._marker_records()

        if self._map_marker_filter == "items":
            marker_records = [
                record
                for record in marker_records
                if record.get("kind") == "item"
            ]
        elif self._map_marker_filter == "pokemon":
            marker_records = [
                record
                for record in marker_records
                if record.get("kind") == "pokemon"
            ]
        elif self._map_marker_filter == "available":
            marker_records = [
                record
                for record in marker_records
                if record.get("status") == "available"
            ]
        elif self._map_marker_filter == "unavailable":
            marker_records = [
                record
                for record in marker_records
                if record.get("status") == "unavailable"
            ]
        elif self._map_marker_filter == "current":
            current_objective_ids = set(
                self._current_objective_ids()
            )
            marker_records = [
                record
                for record in marker_records
                if any(
                    objective_id in current_objective_ids
                    for objective_id in self._record_objective_ids(record)
                )
            ]
        elif self._map_marker_filter == "highlighted":
            marker_records = [
                record
                for record in marker_records
                if self._record_matches_selected_objective(record)
            ]

        location_groups: dict[str, list[dict[str, Any]]] = {}
        for record in marker_records:
            location_id = str(record.get("location_id", ""))
            location_groups.setdefault(location_id, []).append(record)

        for grouped_records in location_groups.values():
            collision_count = len(grouped_records)
            for collision_index, record in enumerate(grouped_records):
                record["collision_index"] = collision_index
                record["collision_count"] = collision_count

        return marker_records

    def _build_responsive_map_stack(self) -> ft.Stack:
        """Build the map and markers against one shared measured canvas."""

        self._map_marker_generation += 1
        self._map_markers_by_objective = {}
        self._selected_marker_y = None
        self._selected_marker_scroll_key = None
        self._selected_marker_anchor_key = None

        marker_controls: list[ft.Control] = []
        for marker_index, record in enumerate(self._map_marker_records):
            marker_controls.append(
                self._build_map_marker(record, marker_index)
            )

            if (
                self._record_matches_selected_objective(record)
                and self._selected_marker_scroll_key is None
            ):
                self._selected_marker_y = float(record["y"])
                self._selected_marker_scroll_key = (
                    self._marker_scroll_key(record, marker_index)
                )
                self._selected_marker_anchor_key = (
                    f"{self._selected_marker_scroll_key}-center"
                )
                marker_controls.append(
                    self._marker_center_anchor(record, marker_index)
                )

        self._map_image = ft.Image(
            src="Galar_Map_Base.png",
            width=self._map_render_width,
            height=self._map_render_height,
            fit=ft.BoxFit.FILL,
            semantics_label="Base-game map of the Galar region",
        )

        self._map_stack = ft.Stack(
            controls=[
                self._map_image,
                *marker_controls,
            ],
            width=self._map_render_width,
            height=self._map_render_height,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        )
        return self._map_stack

    def _handle_map_size_change(
        self,
        event: ft.LayoutSizeChangeEvent[ft.LayoutControl],
    ) -> None:
        """Keep the marker canvas synchronized with the rendered map width."""

        measured_width = min(float(event.width), float(MAP_RENDER_WIDTH))
        if measured_width <= 0:
            return

        measured_height = (
            measured_width * MAP_IMAGE_HEIGHT / MAP_IMAGE_WIDTH
        )

        if (
            abs(measured_width - self._map_render_width) < 0.5
            and abs(measured_height - self._map_render_height) < 0.5
        ):
            return

        self._map_render_width = measured_width
        self._map_render_height = measured_height

        if self._map_host is None:
            return

        self._map_host.height = measured_height
        self._map_host.content = self._build_responsive_map_stack()
        self._map_host.update()

    def _refresh_visible_map_markers(self) -> None:
        """Rebuild only marker controls while preserving the rendered map."""

        if self._map_stack is None or self._map_image is None:
            return

        self._map_marker_records = self._prepare_map_marker_records()
        self._map_marker_generation += 1
        self._map_markers_by_objective = {}
        self._selected_marker_y = None
        self._selected_marker_scroll_key = None
        self._selected_marker_anchor_key = None

        marker_controls: list[ft.Control] = []
        for marker_index, record in enumerate(self._map_marker_records):
            marker_controls.append(
                self._build_map_marker(record, marker_index)
            )
            if (
                self._record_matches_selected_objective(record)
                and self._selected_marker_scroll_key is None
            ):
                self._selected_marker_y = float(record["y"])
                self._selected_marker_scroll_key = (
                    self._marker_scroll_key(record, marker_index)
                )
                self._selected_marker_anchor_key = (
                    f"{self._selected_marker_scroll_key}-center"
                )
                marker_controls.append(
                    self._marker_center_anchor(record, marker_index)
                )

        self._map_stack.controls = [
            self._map_image,
            *marker_controls,
        ]
        self._map_stack.update()

    def _handle_map_marker_filter(
        self,
        event: ft.Event[ft.Dropdown],
    ) -> None:
        """Apply the selected map-marker visibility filter."""

        selected_filter = str(event.control.value or "all")
        if selected_filter not in {
            "all",
            "items",
            "pokemon",
            "available",
            "unavailable",
            "current",
            "highlighted",
        }:
            selected_filter = "all"

        if selected_filter == self._map_marker_filter:
            return

        self._map_marker_filter = selected_filter
        self._refresh_visible_map_markers()
        self.page.update()

    def _build_map_card(self) -> ft.Control:
        """Build the responsive Galar map and persistent objective markers."""

        self._map_marker_records = self._prepare_map_marker_records()

        # Start at the desktop cap. The host's measured-size event immediately
        # recalculates the canvas when the card is narrower.
        self._map_render_width = float(MAP_RENDER_WIDTH)
        self._map_render_height = float(MAP_RENDER_HEIGHT)

        self._map_host = ft.Container(
            key=ft.ScrollKey("journey-map-anchor"),
            content=self._build_responsive_map_stack(),
            width=MAP_RENDER_WIDTH,
            height=MAP_RENDER_HEIGHT,
            border=ft.Border.all(1, BORDER_DEFAULT),
            border_radius=12,
            alignment=ft.Alignment.TOP_CENTER,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            size_change_interval=80,
            on_size_change=self._handle_map_size_change,
        )

        mapped_count = len(self._map_marker_records)
        subtitle = (
            f"{mapped_count} objective marker"
            f"{'' if mapped_count == 1 else 's'} shown. "
            "Select a row or marker to focus it."
        )

        marker_filter = ft.Dropdown(
            label="Show markers",
            value=self._map_marker_filter,
            options=[
                ft.DropdownOption(
                    key="all",
                    text="Everything",
                ),
                ft.DropdownOption(
                    key="items",
                    text="Items",
                ),
                ft.DropdownOption(
                    key="pokemon",
                    text="Pokémon",
                ),
                ft.DropdownOption(
                    key="available",
                    text="All Available Objectives",
                ),
                ft.DropdownOption(
                    key="unavailable",
                    text="All Unavailable Objectives",
                ),
                ft.DropdownOption(
                    key="current",
                    text="Current Objectives Only",
                ),
                ft.DropdownOption(
                    key="highlighted",
                    text="Highlighted Marker Only",
                ),
            ],
            width=280,
            on_select=self._handle_map_marker_filter,
        )

        return self._build_card(
            title="Galar Map",
            icon=ft.Icons.MAP_OUTLINED,
            subtitle=subtitle,
            body=ft.Column(
                controls=[
                    ft.Container(
                        content=marker_filter,
                        alignment=ft.Alignment.CENTER_LEFT,
                    ),
                    self._map_host,
                ],
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            col={"xs": 12, "lg": 6},
        )

    def _show_add_pokemon_dialog(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        """Search the unplanned catalog and add one exact Pokémon match."""

        del event
        # Multiple individuals of the same species are legal in Sword.
        available_pokemon = list(self.pokemon_catalog)
        if not available_pokemon:
            self.page.show_dialog(
                ft.SnackBar(
                    content=ft.Text(
                        "Every Pokémon in the current Journey catalog "
                        "is already in the Team Planner."
                    )
                )
            )
            return

        self._add_pokemon_name_to_id = {}
        self._add_pokemon_name_to_form = {}
        self._add_pokemon_name_to_gender = {}

        suggestions: list[ft.AutoCompleteSuggestion] = []
        for pokemon in available_pokemon:
            pokemon_name = str(
                pokemon.get("pokemon", "Unknown Pokémon")
            ).strip()
            acquire_as = str(pokemon.get("acquire_as") or "").strip()

            search_key_parts = [pokemon_name]
            if (
                acquire_as
                and acquire_as.casefold() != pokemon_name.casefold()
            ):
                search_key_parts.append(acquire_as)

            choices = [pokemon_name]
            if self.app_state.game in ("Scarlet", "Violet") and pokemon["id"].startswith("squawkabilly-"):
                choices = [f"Squawkabilly ({pokemon['id'].split('-', 1)[1].title()})"]
            elif pokemon_name == "Toxtricity":
                choices = ["Toxtricity (Amped)", "Toxtricity (Low Key)"]
            elif pokemon_name in {"Indeedee", "Meowstic"}:
                choices = [f"{pokemon_name} (Male)",
                           f"{pokemon_name} (Female)"]
            elif self.app_state.game not in ("Scarlet", "Violet"):
                choices = regional_choices(pokemon_name)
            for choice in choices:
                choice_key = choice.casefold()
                if self.app_state.game in ("Scarlet", "Violet") and choice_key in self._add_pokemon_name_to_id:
                    continue
                self._add_pokemon_name_to_id[choice_key] = str(pokemon["id"])
                if pokemon_name in {"Indeedee", "Meowstic"}:
                    self._add_pokemon_name_to_gender[choice_key] = (
                        choice[len(pokemon_name) + 2:-1]
                    )
                elif choice != pokemon_name and not pokemon["id"].startswith("squawkabilly-"):
                    self._add_pokemon_name_to_form[choice_key] = (
                        choice[len("Toxtricity ("):-1]
                        if choice.startswith("Toxtricity (") else choice
                    )
                suggestions.append(
                    ft.AutoCompleteSuggestion(
                        key=" ".join(search_key_parts + [choice]),
                        value=choice,
                    )
                )

        self._add_pokemon_validation_text = ft.Text(
            "Choose an exact match from the suggestions.",
            color=TEXT_MUTED,
            size=12,
        )

        self._add_pokemon_selector = ft.AutoComplete(
            value="",
            suggestions=suggestions,
            suggestions_max_height=260,
            width=380,
            on_change=self._handle_add_pokemon_search_change,
            on_select=self._handle_add_pokemon_search_select,
        )

        self._add_pokemon_button = ft.Button(
            content="Add Pokémon",
            icon=ft.Icons.ADD_ROUNDED,
            bgcolor=SUCCESS,
            color="#07120B",
            icon_color="#07120B",
            disabled=True,
            on_click=self._confirm_add_pokemon,
        )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            "Add Pokémon to Team Planner",
            weight=ft.FontWeight.BOLD,
            font_family=FONT_FAMILY_HEADER,
        )
        dialog.content = ft.Column(
            controls=[
                ft.Text(
                    (
                        f"Search the current {self.app_state.game} Journey catalog. Its "
                        "objective, map marker, and linked evolution items "
                        "will be added automatically."
                    ),
                    color=TEXT_SECONDARY,
                ),
                ft.Text(
                    "Start typing a Pokémon name here",
                    color=TEXT_PRIMARY,
                    size=13,
                    weight=ft.FontWeight.W_600,
                ),
                self._add_pokemon_selector,
                self._add_pokemon_validation_text,
                ft.Row(
                    controls=[
                        ft.Button(
                            content="Cancel",
                            on_click=self._close_add_pokemon_dialog,
                        ),
                        self._add_pokemon_button,
                    ],
                    spacing=12,
                    wrap=True,
                    alignment=ft.MainAxisAlignment.END,
                ),
            ],
            spacing=10,
            tight=True,
            scroll=ft.ScrollMode.AUTO,
            height=330,
        )
        dialog.actions = []
        self.page.show_dialog(dialog)

    def _selected_add_pokemon_id(self) -> str:
        """Resolve the current text only when it exactly matches a name."""

        if self._add_pokemon_selector is None:
            return ""

        entered_name = str(
            self._add_pokemon_selector.value or ""
        ).strip().casefold()
        return self._add_pokemon_name_to_id.get(entered_name, "")

    def _sync_add_pokemon_validation(self) -> None:
        """Enable Add only for an exact, currently unplanned catalog match."""

        pokemon_id = self._selected_add_pokemon_id()
        has_input = bool(
            self._add_pokemon_selector
            and str(self._add_pokemon_selector.value or "").strip()
        )

        if self._add_pokemon_button is not None:
            self._add_pokemon_button.disabled = not bool(pokemon_id)

        if self._add_pokemon_validation_text is not None:
            if pokemon_id:
                self._add_pokemon_validation_text.value = (
                    "Ready to add to the Team Planner."
                )
                self._add_pokemon_validation_text.color = SUCCESS
            elif has_input:
                self._add_pokemon_validation_text.value = (
                    "Choose an exact Pokémon name from the suggestions."
                )
                self._add_pokemon_validation_text.color = TEXT_MUTED
            else:
                self._add_pokemon_validation_text.value = (
                    "Choose an exact match from the suggestions."
                )
                self._add_pokemon_validation_text.color = TEXT_MUTED

        if self._add_pokemon_button is not None:
            self._add_pokemon_button.update()
        if self._add_pokemon_validation_text is not None:
            self._add_pokemon_validation_text.update()

    def _handle_add_pokemon_search_change(
        self,
        event: ft.Event[ft.AutoComplete],
    ) -> None:
        """Validate lightweight text input without refreshing My Journey."""

        del event
        self._sync_add_pokemon_validation()

    def _handle_add_pokemon_search_select(
        self,
        event: ft.AutoCompleteSelectEvent,
    ) -> None:
        """Validate a selected autocomplete suggestion immediately."""

        del event
        self._sync_add_pokemon_validation()

    def _clear_add_pokemon_dialog_state(self) -> None:
        """Release transient autocomplete dialog controls."""

        self._add_pokemon_selector = None
        self._add_pokemon_button = None
        self._add_pokemon_validation_text = None
        self._add_pokemon_name_to_id = {}
        self._add_pokemon_name_to_form = {}
        self._add_pokemon_name_to_gender = {}

    def _close_add_pokemon_dialog(
        self,
        event: ft.Event[ft.Button] | None = None,
    ) -> None:
        del event
        self._clear_add_pokemon_dialog_state()
        self.page.pop_dialog()
        self.page.update()

    def _confirm_add_pokemon(
        self,
        event: ft.Event[ft.Button],
    ) -> None:
        del event
        pokemon_id = self._selected_add_pokemon_id()
        if not pokemon_id:
            self._sync_add_pokemon_validation()
            return

        key = str(self._add_pokemon_selector.value or "").strip().casefold() if self._add_pokemon_selector is not None else ""
        planned_form = self._add_pokemon_name_to_form.get(key)
        planned_gender = self._add_pokemon_name_to_gender.get(key)
        self._clear_add_pokemon_dialog_state()
        self.page.pop_dialog()
        self.page.run_task(
            self._add_planned_pokemon, pokemon_id, planned_form, planned_gender
        )

    async def _add_planned_pokemon(
        self, pokemon_id: str, selected_form: str | None = None,
        selected_gender: str | None = None,
    ) -> None:
        """Persist one new Team Planner Pokémon."""

        instance_id = self._next_planned_instance_id(pokemon_id)
        updated_ids = [*self.planned_pokemon_ids, instance_id]
        save_succeeded = await self.app_state.save_planned_pokemon_ids(
            updated_ids
        )
        if not save_succeeded:
            self._show_save_error(
                "The Pokémon could not be added to the Team Planner."
            )
            return

        self.planned_pokemon_ids = updated_ids
        if selected_form or selected_gender:
            updated = deepcopy(self.planned_pokemon_forms)
            updated[instance_id] = {
                **({"form": selected_form} if selected_form else {}),
                **({"gender": selected_gender} if selected_gender else {}),
            }
            if await self.app_state.save_planned_pokemon_forms(updated):
                self.planned_pokemon_forms = updated
            else:
                self._show_save_error("Form preference could not be saved. Select it in Team Planner.")
        self._reload_planner_dependencies()
        self._refresh()

    def _request_remove_planned_pokemon(
        self,
        event: ft.Event[ft.IconButton],
        pokemon_id: str,
    ) -> None:
        """Always confirm removal and explain linked-item changes."""

        del event
        pokemon = next(
            (
                record
                for record in self.pokemon
                if str(record.get("id", "")) == pokemon_id
            ),
            None,
        )
        if pokemon is None:
            return

        pokemon_name = str(
            pokemon.get("pokemon", "this Pokémon")
        )
        impact_lines = [
            "This will remove its Current Objective and map marker.",
            "Strategy projections and related Journey Checklist item requirements may change.",
            (
                "Your acquired Pokémon data in My Team or My Box "
                "will not be deleted."
            ),
        ]

        planned_move_slots = self.planned_moves.get(pokemon_id, [])
        if any(slot is not None for slot in planned_move_slots):
            impact_lines.append(
                (
                    "Its saved Move Planner moves will be deleted. Re-adding "
                    "this Pokémon will start with an empty move plan."
                )
            )

        removal_requirements: dict[str, int] = {}
        for requirement in pokemon.get("required_items", []):
            if not isinstance(requirement, dict):
                continue
            item_id = str(requirement.get("item_id", "")).strip()
            quantity = requirement.get("quantity", 0)
            if (
                not item_id
                or not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity <= 0
            ):
                continue
            removal_requirements[item_id] = (
                removal_requirements.get(item_id, 0) + quantity
            )

        for slot in planned_move_slots:
            if not isinstance(slot, dict):
                continue

            source_item_id = str(
                slot.get("source_item_id") or ""
            ).strip()
            if not source_item_id:
                continue

            source_category = next(
                (
                    str(item.get("category") or "").strip().lower()
                    for item in self.items
                    if str(item.get("id") or "").strip()
                    == source_item_id
                ),
                "",
            )

            if source_category == "tr":
                removal_requirements[source_item_id] = (
                    removal_requirements.get(source_item_id, 0) + 1
                )
                continue

            if source_category != "tm":
                continue

            # A reusable TM requirement disappears only if the Pokémon being
            # removed was its last active Move Planner user.
            used_by_other_pokemon = any(
                str(other_slot.get("source_item_id") or "").strip()
                == source_item_id
                for other_pokemon_id in self.planned_pokemon_ids
                if other_pokemon_id != pokemon_id
                for other_slot in self.planned_moves.get(
                    other_pokemon_id,
                    [],
                )
                if isinstance(other_slot, dict)
            )

            if not used_by_other_pokemon:
                removal_requirements[source_item_id] = max(
                    removal_requirements.get(source_item_id, 0),
                    1,
                )

        for item_id, quantity in removal_requirements.items():
            current_required = self._required_item_quantity(item_id)
            new_required = max(0, current_required - quantity)
            item_name = next(
                (
                    str(item.get("name", item_id))
                    for item in self.items
                    if str(item.get("id", "")) == item_id
                ),
                item_id.replace("_", " ").title(),
            )
            impact_lines.append(
                (
                    f"The {item_name} requirement will change "
                    f"from {current_required} to {new_required}."
                )
            )

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            f"Remove {pokemon_name} from the Team Planner?",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Column(
            controls=[
                ft.Text(line, color=TEXT_SECONDARY)
                for line in impact_lines
            ],
            spacing=8,
            tight=True,
        )
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=lambda: self.page.pop_dialog(),
            ),
            ft.Button(
                content="Remove",
                icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                bgcolor=DANGER,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=(
                    lambda event, objective_id=pokemon_id:
                    self._confirm_remove_planned_pokemon(
                        event,
                        objective_id,
                    )
                ),
            ),
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)

    def _confirm_remove_planned_pokemon(
        self,
        event: ft.Event[ft.Button],
        pokemon_id: str,
    ) -> None:
        del event
        self.page.pop_dialog()
        self.page.run_task(
            self._remove_planned_pokemon,
            pokemon_id,
        )

    async def _remove_planned_pokemon(self, pokemon_id: str) -> None:
        """Clear one planner entry and its moves atomically; never change owned Pokémon."""
        if pokemon_id not in self.planned_pokemon_ids:
            return
        saved = await self.app_state.remove_planned_pokemon_completely(pokemon_id)
        if not saved:
            self._show_save_error("The Pokémon could not be removed from Team Planner.")
            return
        self.planned_pokemon_ids = list(self.app_state.my_journey_data["planned_pokemon_ids"])
        self.planned_moves = deepcopy(self.app_state.my_journey_data["planned_moves"])
        self.planned_pokemon_forms = deepcopy(self.app_state.my_journey_data["planned_pokemon_forms"])
        if self._selected_map_objective_id == f"pokemon:{pokemon_id}":
            self._selected_map_objective_id = None
            self._selected_marker_y = None
            self._selected_marker_scroll_key = None
            self._selected_marker_anchor_key = None
        self._reload_planner_dependencies()
        self._refresh()

    def _build_team_planner_card(self) -> ft.Control:
        rows: list[ft.DataRow] = []

        for pokemon in self.pokemon:
            pokemon_id = str(pokemon.get("id", ""))
            status = self._pokemon_status(pokemon)

            if self._hide_obtained_pokemon and status == "obtained":
                continue

            imported_form = self._planned_form_is_imported_exception(pokemon)
            marker_name = self._planned_marker_name(pokemon)
            planned_gender = self.planned_pokemon_forms.get(
                pokemon_id, {}
            ).get("gender")
            if planned_gender and marker_name == str(pokemon.get("pokemon") or ""):
                marker_asset = get_sprite_src(
                    marker_name, gender=planned_gender,
                    use_texture=False, normalized=True,
                )
            else:
                marker_asset = self._normalized_pokemon_sprite_asset(
                    marker_name,
                    None if imported_form else pokemon.get("marker_asset"),
                )

            pokemon_identity_controls: list[ft.Control] = []

            if marker_asset:
                pokemon_identity_controls.append(
                    ft.Image(
                        src=marker_asset,
                        width=52,
                        height=52,
                        fit=ft.BoxFit.CONTAIN,
                        semantics_label=(
                            f"{pokemon.get('acquire_as') or pokemon.get('pokemon')}"
                            " sprite"
                        ),
                    )
                )

            pokemon_identity_controls.extend(
                [
                    ft.Text(
                        (self.planned_pokemon_forms.get(pokemon_id, {}).get("form")
                         if imported_form else None)
                        or str(pokemon.get("pokemon", "Unknown")),
                        color=TEXT_PRIMARY,
                        weight=ft.FontWeight.BOLD,
                        size=15,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    self._build_planned_form_control(pokemon),
                    ft.Text(
                        ("Imported form — check acquisition separately"
                         if imported_form else self._pokemon_acquisition_text(pokemon)),
                        color=TEXT_SECONDARY,
                        size=12,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        str(pokemon.get("evolution_summary", "")),
                        color=TEXT_MUTED,
                        size=11,
                        italic=True,
                        text_align=ft.TextAlign.CENTER,
                    ),
                ]
            )

            pokemon_cell = ft.Container(
                content=ft.Column(
                    controls=[
                        self._status_icon(status),
                        *pokemon_identity_controls,
                    ],
                    spacing=3,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                width=166,
                height=236,
                padding=ft.Padding.only(right=7),
                alignment=ft.Alignment.CENTER,
                border=ft.Border.only(
                    right=ft.BorderSide(1, BORDER_DEFAULT)
                ),
            )

            objective_id = f"pokemon:{pokemon_id}"
            rows.append(
                self._register_objective_data_row(
                    objective_id,
                    ft.DataRow(
                        cells=[
                            ft.DataCell(pokemon_cell),
                            ft.DataCell(
                                ft.Text(
                                    ("Not listed for this imported form"
                                     if imported_form
                                     else self._pokemon_location_text(pokemon)),
                                    color=TEXT_SECONDARY,
                                    size=13,
                                )
                            ),
                            ft.DataCell(
                                self._pokemon_encounter_options_control(
                                    pokemon
                                )
                            ),
                            ft.DataCell(
                                self._pokemon_more_locations_control(
                                    pokemon
                                )
                            ),
                            ft.DataCell(
                                self._build_pokemon_obtained_action(
                                    pokemon,
                                    status,
                                )
                            ),
                            ft.DataCell(
                                ft.IconButton(
                                    icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                                    icon_color=DANGER,
                                    tooltip="Remove from Team Planner",
                                    on_click=(
                                        lambda event,
                                        objective_id=pokemon_id:
                                        self._request_remove_planned_pokemon(
                                            event,
                                            objective_id,
                                        )
                                    ),
                                )
                            ),
                        ],
                        color=(
                            ft.Colors.with_opacity(
                                0.16,
                                PRIMARY_BLUE,
                            )
                            if (
                                objective_id
                                == self._selected_map_objective_id
                            )
                            else None
                        ),
                        on_select_change=(
                            lambda event, objective_id=objective_id:
                            self._select_objective_for_map(objective_id)
                        ),
                    ),
                )
            )

        planner_widths = [190, 220, 210, 180, 175, 92]
        table = fdt.DataTable2(
            columns=[
                fdt.DataColumn2(
                    label=ft.Text(
                        "Pokémon",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    fixed_width=planner_widths[0],
                ),
                fdt.DataColumn2(
                    label=ft.Text(
                        "Location",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    size=fdt.DataColumnSize.L,
                ),
                fdt.DataColumn2(
                    label=ft.Text(
                        "Encounter Options",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    size=fdt.DataColumnSize.L,
                ),
                fdt.DataColumn2(
                    label=ft.Text(
                        "More Locations",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    size=fdt.DataColumnSize.M,
                ),
                fdt.DataColumn2(
                    label=ft.Text(
                        "Mark as acquired",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    size=fdt.DataColumnSize.M,
                ),
                fdt.DataColumn2(
                    label=ft.Text(
                        "Remove",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    size=fdt.DataColumnSize.S,
                ),
            ],
            rows=rows,
            fixed_left_columns=1,
            fixed_top_rows=1,
            fixed_columns_color=SURFACE,
            fixed_corner_color=SURFACE_RAISED,
            min_width=sum(planner_widths),
            border=ft.Border.all(1, BORDER_DEFAULT),
            border_radius=12,
            heading_row_color=SURFACE_RAISED,
            column_spacing=12,
            horizontal_margin=8,
            data_row_height=248,
            heading_row_height=52,
            show_checkbox_column=False,
        )

        self._team_planner_table = table

        toolbar = ft.ResponsiveRow(
            controls=[
                ft.Container(
                    content=ft.Checkbox(
                        label="Hide Obtained Pokémon",
                        value=self._hide_obtained_pokemon,
                        on_change=self._toggle_hide_obtained_pokemon,
                    ),
                    col={"xs": 12, "sm": 6},
                    alignment=ft.Alignment.CENTER_LEFT,
                ),
                ft.Container(
                    content=ft.Button(
                        content="Add Pokémon",
                        icon=ft.Icons.ADD_ROUNDED,
                        bgcolor=SUCCESS,
                        color="#07120B",
                        icon_color="#07120B",
                        on_click=self._show_add_pokemon_dialog,
                    ),
                    col={"xs": 12, "sm": 6},
                    alignment=ft.Alignment.CENTER_LEFT,
                ),
            ],
            columns=12,
            spacing=8,
            run_spacing=8,
        )

        return self._build_card(
            title="Team Planner",
            icon=ft.Icons.GROUP_ADD_OUTLINED,
            subtitle=(
                "Planned final team members with acquisition, encounter, "
                "and evolution guidance."
            ),
            body=ft.Column(
                controls=[
                    toolbar,
                    ft.Text(
                        "Tap once to select; tap again to move to its map marker. "
                "Swipe left or right to view more columns.",
                        size=12,
                        color=TEXT_MUTED,
                        italic=True,
                    ),
                    table,
                ],
                spacing=12,
            ),
            col={"xs": 12},
        )

    def _restore_move_planner_control(
        self,
        pokemon_id: str,
        slot_index: int,
        control: ft.AutoComplete,
    ) -> None:
        """Restore one editor to its currently persisted Move Planner value."""

        slots = self.planned_moves.get(pokemon_id, [])
        slot = slots[slot_index] if slot_index < len(slots) else None
        display = self._move_plan_display_value(slot)
        control.value = display
        control.suggestions = self._move_planner_suggestions(display,pokemon_id=pokemon_id)
        control.update()

    def _handle_move_planner_change(
        self,
        event: ft.Event[ft.AutoComplete],
        pokemon_id: str,
        slot_index: int,
        control: ft.AutoComplete,
    ) -> None:
        """Filter move suggestions; clearing a cell clears its saved slot."""

        del event
        entered = str(control.value or "").strip()
        control.suggestions = self._move_planner_suggestions(entered,pokemon_id=pokemon_id)
        control.update()

        if entered:
            return

        existing_slots = self.planned_moves.get(pokemon_id, [])
        existing = (
            existing_slots[slot_index]
            if slot_index < len(existing_slots)
            else None
        )
        if existing is not None:
            self.page.run_task(
                self._save_move_plan_slot,
                pokemon_id,
                slot_index,
                None,
            )

    def _duplicate_move_slot(
        self,
        pokemon_id: str,
        slot_index: int,
        move_name: str,
    ) -> int | None:
        """Return another slot already planning the same move, if any."""

        folded_move = move_name.strip().casefold()
        if not folded_move:
            return None

        for index, slot in enumerate(self.planned_moves.get(pokemon_id, [])):
            if index == slot_index or not isinstance(slot, dict):
                continue
            existing_name = str(slot.get("move_name") or "").strip().casefold()
            if existing_name == folded_move:
                return index

        return None

    def _show_duplicate_move_prompt(
        self,
        pokemon_id: str,
        slot_index: int,
        duplicate_index: int,
        selected_slot: dict[str, str | None],
        control: ft.AutoComplete,
    ) -> None:
        """Offer to move a duplicate planned move instead of saving it twice."""

        pokemon = next(
            (
                record
                for record in self.pokemon
                if str(record.get("id", "")).strip() == pokemon_id
            ),
            None,
        )
        pokemon_name = str(
            (pokemon or {}).get("pokemon") or "This Pokémon"
        )
        move_name = str(selected_slot.get("move_name") or "This move")

        dialog = ft.AlertDialog()
        dialog.modal = True
        dialog.title = ft.Text(
            f"{move_name} is already planned",
            weight=ft.FontWeight.BOLD,
        )
        dialog.content = ft.Text(
            (
                f"{pokemon_name} already has {move_name} in Move "
                f"{duplicate_index + 1}. A Pokémon can't know the same move "
                f"twice. Move it to Move {slot_index + 1} instead?"
            ),
            color=TEXT_SECONDARY,
        )
        dialog.actions = [
            ft.Button(
                content="Cancel",
                on_click=lambda: self._cancel_duplicate_move_prompt(
                    pokemon_id,
                    slot_index,
                    control,
                ),
            ),
            ft.Button(
                content="Move Here",
                icon=ft.Icons.SWAP_HORIZ_ROUNDED,
                bgcolor=PRIMARY_BLUE,
                color=TEXT_PRIMARY,
                icon_color=TEXT_PRIMARY,
                on_click=lambda: self._confirm_duplicate_move_relocation(
                    pokemon_id,
                    slot_index,
                    duplicate_index,
                    selected_slot,
                ),
            ),
        ]
        dialog.actions_alignment = ft.MainAxisAlignment.END
        self.page.show_dialog(dialog)

    def _cancel_duplicate_move_prompt(
        self,
        pokemon_id: str,
        slot_index: int,
        control: ft.AutoComplete,
    ) -> None:
        self.page.pop_dialog()
        self._restore_move_planner_control(
            pokemon_id,
            slot_index,
            control,
        )

    def _confirm_duplicate_move_relocation(
        self,
        pokemon_id: str,
        slot_index: int,
        duplicate_index: int,
        selected_slot: dict[str, str | None],
    ) -> None:
        self.page.pop_dialog()
        self.page.run_task(
            self._save_move_plan_slot,
            pokemon_id,
            slot_index,
            selected_slot,
            duplicate_index,
        )

    def _handle_move_planner_select(
        self,
        event: ft.AutoCompleteSelectEvent,
        pokemon_id: str,
        slot_index: int,
        control: ft.AutoComplete,
    ) -> None:
        """Persist only exact autocomplete selections."""

        del event
        display = str(control.value or "").strip()
        selected = self._move_plan_by_display.get(display.casefold())
        if selected is None:
            return

        legal = self._legal_moves_for_planned_pokemon(pokemon_id)
        if legal and str(selected['move_name']) not in legal:
            self._restore_move_planner_control(pokemon_id, slot_index, control)
            self._show_save_error('That move is not supported for this Pokémon in the base Sword/Shield learnset.')
            return

        selected_slot = {
            "move_name": str(selected["move_name"]),
            "source_item_id": selected.get("source_item_id"),
        }
        duplicate_index = self._duplicate_move_slot(
            pokemon_id,
            slot_index,
            selected_slot["move_name"],
        )
        if duplicate_index is not None:
            self._show_duplicate_move_prompt(
                pokemon_id,
                slot_index,
                duplicate_index,
                selected_slot,
                control,
            )
            return

        self.page.run_task(
            self._save_move_plan_slot,
            pokemon_id,
            slot_index,
            selected_slot,
        )

    async def _save_move_plan_slot(
        self,
        pokemon_id: str,
        slot_index: int,
        slot: dict[str, str | None] | None,
        clear_slot_index: int | None = None,
    ) -> None:
        """Persist one Move Planner slot and refresh linked checklist needs."""

        if slot_index < 0 or slot_index > 3:
            return
        if clear_slot_index is not None and (
            clear_slot_index < 0 or clear_slot_index > 3
        ):
            return

        previous = deepcopy(self.planned_moves)
        updated = deepcopy(self.planned_moves)
        slots = list(updated.get(pokemon_id, [None, None, None, None]))[:4]
        while len(slots) < 4:
            slots.append(None)

        if clear_slot_index is not None and clear_slot_index != slot_index:
            slots[clear_slot_index] = None

        if slots[slot_index] == slot and clear_slot_index is None:
            return

        slots[slot_index] = deepcopy(slot)
        if any(entry is not None for entry in slots):
            updated[pokemon_id] = slots
        else:
            updated.pop(pokemon_id, None)

        save_succeeded = await self.app_state.save_planned_moves(updated)
        if not save_succeeded:
            self.planned_moves = previous
            self._show_save_error("The Move Planner change could not be saved.")
            self._refresh()
            return

        self.planned_moves = updated
        self._reload_planner_dependencies()
        self._refresh()

    def _planned_ability_options(self, pokemon: dict[str, Any]) -> tuple[str, ...]:
        """Legal Ability choices for the intended Sword/Shield form."""
        from engine.ability_registry import eligible_abilities
        from engine.pokemon_identity import resolve_pokemon_id

        planned_id = str(pokemon.get("id") or "")
        prefs = self.planned_pokemon_forms.get(planned_id, {})
        selected_form = str(prefs.get("form") or "")
        species = (selected_form if selected_form.startswith((
            "Kantonian ", "Alolan ", "Unovan ", "Hoennian ", "Johtonian "
        )) else str(pokemon.get("pokemon") or ""))
        species_id = resolve_pokemon_id(
            species,
            gender=prefs.get("gender"),
            form=prefs.get("form"),
            game=self.app_state.game,
        )
        if not species_id:
            return ()
        abilities = eligible_abilities(species_id, game=self.app_state.game)
        # Some identity keys encode a battle form while the Ability registry
        # indexes its shared species entry (e.g., Aegislash-Shield).
        if not abilities:
            normalized = species_id
            for suffix in ("-standard", "-shield", "-disguised", "-ice", "-red-striped", "-solo"):
                if normalized.endswith(suffix):
                    normalized = normalized[:-len(suffix)]
                    break
            if normalized != species_id:
                abilities = eligible_abilities(normalized, game=self.app_state.game)
        return abilities

    def _build_planned_ability_cell(self, pokemon: dict[str, Any]) -> ft.Control:
        """An explicit planned Ability, distinct from an acquired Pokémon's Ability."""
        planned_id = str(pokemon.get("id") or "")
        options = self._planned_ability_options(pokemon)
        selected = str(self.planned_pokemon_forms.get(planned_id, {}).get("ability") or "")
        # An unselected Ability is genuinely unknown, not a recommendation guess.
        return ft.Dropdown(
            value=selected if selected in options else "",
            width=166,
            dense=True,
            text_size=12,
            options=[ft.DropdownOption(key="", text="Unspecified"), *[
                ft.DropdownOption(key=ability, text=ability) for ability in options
            ]],
            on_select=lambda event, pid=planned_id: self.page.run_task(
                self._save_planned_ability_choice,
                pid,
                str(event.control.value or ""),
            ),
        )

    async def _save_planned_ability_choice(self, pokemon_id: str, ability: str) -> None:
        record = next((row for row in self.pokemon if str(row.get("id") or "") == pokemon_id), None)
        if record is None or (ability and ability not in self._planned_ability_options(record)):
            self._show_save_error("The selected Ability is not valid for this planned Pokémon form.")
            self._refresh()
            return
        updated = deepcopy(self.planned_pokemon_forms)
        prefs = dict(updated.get(pokemon_id, {}))
        if ability:
            prefs["ability"] = ability
        else:
            prefs.pop("ability", None)
        if prefs:
            updated[pokemon_id] = prefs
        else:
            updated.pop(pokemon_id, None)
        if not await self.app_state.save_planned_pokemon_forms(updated):
            self._show_save_error("The planned Ability could not be saved.")
        else:
            self.planned_pokemon_forms = updated
        self._refresh()

    def _planned_move_type_badge(self, pokemon_id: str, slot_index: int) -> ft.Control:
        """Compact type indicator for a committed planned move."""
        slots = self.planned_moves.get(pokemon_id, [])
        slot = slots[slot_index] if slot_index < len(slots) else None
        name = str(slot.get('move_name') or '').strip() if isinstance(slot,dict) else ''
        move = next((row for row in self.app_state.moves_data
                     if isinstance(row,dict) and str(row.get('Move') or '') == name), {})
        move_type = str(move.get('Type') or '').strip()
        if move_type and (Path(__file__).resolve().parents[2] / 'assets' / 'type_badges' / f'{move_type}.png').exists():
            return ft.Image(src=f'type_badges/{move_type}.png',width=72,height=18,
                            fit=ft.BoxFit.CONTAIN)
        return ft.Container(width=72,height=18)

    def _build_move_planner_cell(
        self,
        pokemon_id: str,
        slot_index: int,
    ) -> ft.AutoComplete:
        """Build one autocomplete cell for a planned move slot."""

        slots = self.planned_moves.get(pokemon_id, [])
        slot = slots[slot_index] if slot_index < len(slots) else None
        value = self._move_plan_display_value(slot)

        control = ft.AutoComplete(
            value=value,
            suggestions=self._move_planner_suggestions(value,pokemon_id=pokemon_id),
            suggestions_max_height=240,
            width=166,
        )
        control.on_change = (
            lambda event,
            planned_id=pokemon_id,
            index=slot_index,
            autocomplete=control:
            self._handle_move_planner_change(
                event,
                planned_id,
                index,
                autocomplete,
            )
        )
        control.on_select = (
            lambda event,
            planned_id=pokemon_id,
            index=slot_index,
            autocomplete=control:
            self._handle_move_planner_select(
                event,
                planned_id,
                index,
                autocomplete,
            )
        )
        self._move_planner_controls[(pokemon_id, slot_index)] = control
        return control

    def _build_move_planner_card(self) -> ft.Control:
        """Render planned moves for the active Team Planner roster."""

        self._move_planner_controls = {}
        rows: list[ft.DataRow] = []

        for pokemon in self.pokemon:
            pokemon_id = str(pokemon.get("id", "")).strip()
            pokemon_name = str(pokemon.get("pokemon", "Unknown"))
            if not pokemon_id:
                continue

            rows.append(
                ft.DataRow(
                    cells=[
                        ft.DataCell(
                            ft.Text(
                                pokemon_name,
                                color=TEXT_PRIMARY,
                                weight=ft.FontWeight.BOLD,
                                size=14,
                            )
                        ),
                        ft.DataCell(self._build_planned_ability_cell(pokemon)),
                        *[
                            ft.DataCell(
                                ft.Row(controls=[
                                    self._build_move_planner_cell(pokemon_id,slot_index),
                                    self._planned_move_type_badge(pokemon_id,slot_index),
                                ],spacing=6,vertical_alignment=ft.CrossAxisAlignment.CENTER)
                            )
                            for slot_index in range(4)
                        ],
                    ]
                )
            )

        move_widths = [160, 186, 252, 252, 252, 252]
        table = fdt.DataTable2(
            columns=[
                fdt.DataColumn2(
                    label=ft.Text(
                        "Pokémon",
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    fixed_width=move_widths[0],
                ),
                fdt.DataColumn2(
                    label=ft.Text("Ability", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    fixed_width=move_widths[1],
                ),
                *[
                    fdt.DataColumn2(
                        label=ft.Text(
                            f"Move {slot_index + 1}",
                            weight=ft.FontWeight.BOLD,
                            color=TEXT_PRIMARY,
                        ),
                        fixed_width=move_widths[slot_index + 2],
                    )
                    for slot_index in range(4)
                ],
            ],
            rows=rows,
            fixed_left_columns=1,
            fixed_top_rows=1,
            fixed_columns_color=SURFACE,
            fixed_corner_color=SURFACE_RAISED,
            min_width=sum(move_widths),
            border=ft.Border.all(1, BORDER_DEFAULT),
            border_radius=12,
            heading_row_color=SURFACE_RAISED,
            column_spacing=10,
            horizontal_margin=8,
            data_row_height=72,
            heading_row_height=52,
            show_checkbox_column=False,
        )
        self._move_planner_table = table

        body_controls: list[ft.Control] = [
            ft.Text(
                (
                    "Choose a suggestion to save. Select the plain move name for "
                    "a level-up or otherwise self-supplied move; select a TM/TR "
                    "version to add that item to the Journey Checklist. The Ability "
                    "column is a planned choice, not a confirmation of the Pokémon's "
                    "currently owned Ability. Swipe left "
                    "or right to view more columns."
                ),
                size=12,
                color=TEXT_MUTED,
                italic=True,
            )
        ]

        body_controls.append(ft.Text(
            "To remove a Pokémon from Move Planner, remove it from Team Planner above. "
            "This also clears its saved moves and may change strategy projections and "
            "related Journey Checklist requirements. Your My Team and Box are unaffected.",
            size=12, color=TEXT_SECONDARY, italic=True))

        if rows:
            body_controls.extend([
                table,
            ])
        else:
            body_controls.append(
                ft.Text(
                    "Add Pokémon to the Team Planner above to start planning moves.",
                    color=TEXT_SECONDARY,
                    size=13,
                )
            )

        return self._build_card(
            title="Move Planner",
            icon=ft.Icons.LIST_ALT_ROUNDED,
            subtitle=(
                "Plan each member's Ability and four moves; automatically track "
                "required TMs and TRs."
            ),
            body=ft.Column(
                controls=body_controls,
                spacing=12,
            ),
            col={"xs": 12},
        )

    @staticmethod
    def _column(label: str) -> ft.DataColumn:
        return ft.DataColumn(
            label=ft.Text(
                label,
                weight=ft.FontWeight.BOLD,
                color=TEXT_PRIMARY,
            )
        )

    @staticmethod
    def _selected_row_color(selected: bool) -> str:
        """Return the persistent background used for the selected objective."""

        return (
            ft.Colors.with_opacity(0.16, PRIMARY_BLUE)
            if selected
            else SURFACE_RAISED
        )

    @staticmethod
    def _selected_row_border(selected: bool) -> ft.Border:
        """Return a subtle blue border for the selected objective."""

        return ft.Border.all(
            2 if selected else 1,
            (
                ft.Colors.with_opacity(0.85, PRIMARY_BLUE)
                if selected
                else BORDER_DEFAULT
            ),
        )

    def _register_objective_data_row(
        self,
        objective_id: str,
        row: ft.DataRow,
    ) -> ft.DataRow:
        self._objective_data_rows.setdefault(objective_id, []).append(row)
        return row

    def _build_objective_row(
        self,
        *,
        objective_id: str,
        status: str,
        title: str,
        detail: str,
        sprite_asset: str | None = None,
        sprite_size: int = 42,
        sprite_box_size: int = 48,
        action: ft.Control | None = None,
    ) -> ft.Control:
        """Build a selectable Current Objectives row."""

        selected = objective_id == self._selected_map_objective_id

        row_container = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(
                        content=self._status_icon(status),
                        width=34,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Container(
                        content=(
                            ft.Image(
                                src=sprite_asset,
                                width=sprite_size,
                                height=sprite_size,
                                fit=ft.BoxFit.CONTAIN,
                                semantics_label=f"{title} sprite",
                            )
                            if sprite_asset
                            else ft.Container(
                                width=sprite_size,
                                height=sprite_size,
                            )
                        ),
                        width=sprite_box_size,
                        height=sprite_box_size,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Column(
                        controls=[
                            ft.Text(
                                title,
                                color=TEXT_PRIMARY,
                                weight=ft.FontWeight.W_600,
                                size=14,
                            ),
                            ft.Text(
                                detail,
                                color=TEXT_SECONDARY,
                                size=12,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    *([action] if action is not None else []),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=12,
            bgcolor=self._selected_row_color(selected),
            border=self._selected_row_border(selected),
            border_radius=12,
            ink=True,
            on_click=lambda: self._select_objective_for_map(
                objective_id
            ),
        )
        self._objective_row_containers.setdefault(
            objective_id,
            [],
        ).append(row_container)
        return row_container

    def _item_display_name(self, item: dict[str, Any]) -> str:
        item_id = str(item.get("id", ""))
        quantity = self._required_item_quantity(item_id)
        name = str(item.get("name", "Unknown item"))
        return f"{name} ×{quantity}" if quantity > 1 else name

    def _item_status_tooltip(
        self,
        item: dict[str, Any],
        status: str,
    ) -> str:
        item_id = str(item.get("id", ""))
        required = self._required_item_quantity(item_id)
        obtained = self.item_quantities.get(item_id, 0)
        if status == "obtained":
            return f"Obtained ({obtained}/{required})"
        if obtained > 0:
            return f"In progress ({obtained}/{required})"
        return status.title()

    def _build_item_obtained_action(
        self,
        item: dict[str, Any],
        status: str,
    ) -> ft.Control:
        if status == "unavailable":
            return ft.Text("—", color=TEXT_MUTED, text_align=ft.TextAlign.CENTER)
        return self._build_item_progress_control(item)

    def _build_pokemon_obtained_action(
        self,
        pokemon: dict[str, Any],
        status: str,
    ) -> ft.Control:
        if status == "obtained":
            return ft.Text(
                "Acquired",
                color=PRIMARY_BLUE,
                size=12,
                weight=ft.FontWeight.W_600,
            )
        checkbox = ft.Checkbox(
            value=False,
            tooltip="I caught one!",
            active_color=PRIMARY_BLUE,
        )

        def handle_caught() -> None:
            # The actual acquisition is confirmed in the existing prompt.
            # Reset this transient checkbox immediately so Cancel never leaves
            # a misleading checked state behind.
            checkbox.value = False
            checkbox.update()
            self._show_pokemon_acquired_prompt(pokemon)

        checkbox.on_change = handle_caught
        return checkbox

    def _build_item_progress_control(
        self,
        item: dict[str, Any],
        *,
        compact: bool = False,
    ) -> ft.Control:
        item_id = str(item.get("id", ""))
        required = self._required_item_quantity(item_id)
        obtained = min(self.item_quantities.get(item_id, 0), required)
        status = self._item_status(item)
        enabled = status != "unavailable"

        if required == 1:
            checkbox = ft.Checkbox(
                value=obtained >= 1,
                disabled=not enabled,
                tooltip=self._item_status_tooltip(item, status),
                active_color=PRIMARY_BLUE,
            )
            checkbox.on_change = lambda: self._item_checkbox_handler(
                checkbox, item_id, required
            )
            return checkbox

        decrement = ft.IconButton(
            icon=ft.Icons.REMOVE_ROUNDED,
            icon_size=16,
            tooltip="Remove one obtained",
            disabled=not enabled or obtained <= 0,
            on_click=lambda: self.page.run_task(
                self._set_item_quantity, item_id, obtained - 1
            ),
        )
        increment = ft.IconButton(
            icon=ft.Icons.ADD_ROUNDED,
            icon_size=16,
            tooltip="Mark one obtained",
            disabled=not enabled or obtained >= required,
            on_click=lambda: self._request_item_completion(
                item,
                obtained + 1,
            ),
        )
        progress = ft.Text(
            f"{obtained}/{required}",
            size=12 if compact else 13,
            color=(PRIMARY_BLUE if obtained >= required else TEXT_SECONDARY),
            weight=ft.FontWeight.W_600,
        )
        quantity_controls: list[ft.Control] = [
            decrement,
            progress,
            increment,
        ]
        return ft.Row(
            controls=quantity_controls,
            spacing=0,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _available_sources(self, item: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            source
            for source in item.get("sources", [])
            if int(source.get("required_badge", 0)) <= self.earned_badges
        ]

    def _current_item_source_text(self, item: dict[str, Any]) -> str:
        available = self._available_sources(item)
        if not available:
            return "Locked"
        return str(available[0].get("location", "Location unavailable"))

    def _item_location_text(self, item: dict[str, Any]) -> str:
        sources = item.get("sources", [])
        available = self._available_sources(item)
        selected = available[0] if available else (sources[0] if sources else {})
        location = str(selected.get("location", "Location unavailable"))

        if len(sources) > 1:
            return f"{location} + {len(sources) - 1} more"
        return location

    @staticmethod
    def _primary_encounter(pokemon: dict[str, Any]) -> dict[str, Any]:
        acquisition = pokemon.get("primary_acquisition", {})
        encounters = acquisition.get("encounters", [])
        if encounters:
            return encounters[0]
        return {}

    @staticmethod
    def _pokemon_method_text(
        pokemon: dict[str, Any],
        encounter: dict[str, Any],
    ) -> str:
        acquisition = pokemon.get("primary_acquisition", {})
        raw_method = encounter.get("method") or acquisition.get("method", "")
        if not raw_method:
            return "Details forthcoming"
        method = str(raw_method).replace("_", " ").title()
        method = method.replace("Max Raid Battle", "Max Raid")
        return method

    @staticmethod
    def _pokemon_weather_text(encounter: dict[str, Any]) -> str:
        weather = encounter.get("weather")
        return str(weather) if weather else "—"

    @staticmethod
    def _pokemon_rarity_text(
        pokemon: dict[str, Any],
        encounter: dict[str, Any],
    ) -> str:
        rarity = encounter.get("rarity_percent")
        if rarity is not None:
            return f"{rarity}%"

        acquisition = pokemon.get("primary_acquisition", {})
        if acquisition.get("method") == "max_raid_battle":
            return "Raid"
        return "—"

    @staticmethod
    def _pokemon_level_text(encounter: dict[str, Any]) -> str:
        min_level = encounter.get("level_min")
        max_level = encounter.get("level_max")

        if min_level is None and max_level is None:
            return "Varies"

        if min_level == max_level:
            return str(min_level)

        if min_level is None:
            return str(max_level)

        if max_level is None:
            return str(min_level)

        return f"{min_level}–{max_level}"

    @staticmethod
    def _pokemon_encounter_option_line(
        pokemon: dict[str, Any],
        encounter: dict[str, Any],
    ) -> str:
        """Format one normalized encounter variant for Team Planner."""

        acquisition = pokemon.get("primary_acquisition", {})
        raw_method = encounter.get("method") or acquisition.get("method", "")
        method = (
            str(raw_method).replace("_", " ").title()
            if raw_method
            else "Encounter"
        )
        method = method.replace("Max Raid Battle", "Max Raid")

        weather = str(encounter.get("weather") or "").strip()

        rarity = encounter.get("rarity_percent")
        rarity_text = f"{rarity}%" if rarity is not None else ""

        min_level = encounter.get("level_min")
        max_level = encounter.get("level_max")
        if min_level is None and max_level is None:
            level_text = ""
        elif min_level == max_level:
            level_text = f"Lv. {min_level}"
        elif min_level is None:
            level_text = f"Lv. {max_level}"
        elif max_level is None:
            level_text = f"Lv. {min_level}"
        else:
            level_text = f"Lv. {min_level}–{max_level}"

        location = str(
            encounter.get("location")
            or acquisition.get("location")
            or "Location unavailable"
        ).strip()

        details = [
            value
            for value in (rarity_text, level_text, weather)
            if value
        ]

        encounter_text = (
            f"{method}: {' · '.join(details)}"
            if details
            else method
        )

        return f"{location} — {encounter_text}"

    @classmethod
    def _pokemon_encounter_options_control(
        cls,
        pokemon: dict[str, Any],
    ) -> ft.Control:
        """Render every encounter variant for the curated acquisition."""

        acquisition = pokemon.get("primary_acquisition", {})
        raw_encounters = acquisition.get("encounters", [])
        encounters = (
            [
                encounter
                for encounter in raw_encounters
                if isinstance(encounter, dict)
            ]
            if isinstance(raw_encounters, list)
            else []
        )

        if encounters:
            encounter_controls: list[ft.Control] = [
                ft.Text(
                    cls._pokemon_encounter_option_line(pokemon, encounter),
                    color=TEXT_SECONDARY,
                    size=13,
                    width=380,
                )
                for encounter in encounters
            ]
            # Badge progression is the only tracked unlock state. Display
            # additional prerequisites (such as post-Champion Wild Area Fog)
            # without suggesting that the eighth badge unlocks them.
            availability_note = str(
                acquisition.get("availability_note") or ""
            ).strip()
            if availability_note:
                encounter_controls.append(
                    ft.Text(
                        availability_note,
                        color=TEXT_MUTED,
                        size=12,
                        italic=True,
                        width=380,
                    )
                )
            return ft.Container(
                content=ft.Column(
                    controls=encounter_controls,
                    spacing=5,
                    tight=True,
                ),
                width=400,
                alignment=ft.Alignment.CENTER_LEFT,
            )

        raw_method = str(acquisition.get("method") or "").strip()
        method = (
            raw_method.replace("_", " ").title()
            if raw_method
            else "Details forthcoming"
        )
        method = method.replace("Max Raid Battle", "Max Raid")

        availability_note = str(
            acquisition.get("availability_note") or ""
        ).strip()

        controls: list[ft.Control] = [
            ft.Text(
                method,
                color=TEXT_SECONDARY,
                size=13,
                weight=ft.FontWeight.W_600,
                width=380,
            )
        ]
        if availability_note:
            controls.append(
                ft.Text(
                    availability_note,
                    color=TEXT_MUTED,
                    size=12,
                    italic=True,
                    width=380,
                )
            )

        return ft.Container(
            content=ft.Column(
                controls=controls,
                spacing=4,
                tight=True,
            ),
            width=400,
            alignment=ft.Alignment.CENTER_LEFT,
        )

    @staticmethod
    def _pokemon_more_locations_control(
        pokemon: dict[str, Any],
    ) -> ft.Control:
        source_url = str(pokemon.get("source_url", "")).strip()
        if not source_url:
            return ft.Text("—", color=TEXT_MUTED, size=13)

        return ft.TextButton(
            "View locations",
            url=source_url,
            icon=ft.Icons.OPEN_IN_NEW_ROUNDED,
        )

    @staticmethod
    def _pokemon_acquisition_text(pokemon: dict[str, Any]) -> str:
        final_name = normalized_display_name(pokemon.get("pokemon", "Unknown"))
        acquire_as = normalized_display_name(pokemon.get("acquire_as", final_name))
        return (
            f"Catch {acquire_as}"
            if acquire_as != final_name
            else f"Catch {final_name}"
        )

    @staticmethod
    def _pokemon_location_text(pokemon: dict[str, Any]) -> str:
        acquisition = pokemon.get("primary_acquisition", {})
        return str(acquisition.get("location", "Location unavailable"))

    @staticmethod
    def _pokemon_encounter_text(pokemon: dict[str, Any]) -> str:
        acquisition = pokemon.get("primary_acquisition", {})
        method = str(acquisition.get("method", "")).replace("_", " ").title()
        encounters = acquisition.get("encounters", [])

        if encounters:
            encounter = encounters[0]
            weather = str(encounter.get("weather", ""))
            min_level = encounter.get("level_min")
            max_level = encounter.get("level_max")
            level_text = ""
            if min_level is not None and max_level is not None:
                level_text = (
                    f"Lv. {min_level}"
                    if min_level == max_level
                    else f"Lv. {min_level}–{max_level}"
                )
            return " · ".join(
                value for value in [method, weather, level_text] if value
            )

        note = str(acquisition.get("availability_note", ""))
        return note or method or "Details forthcoming"

    @staticmethod
    def _build_card(
        *,
        title: str,
        icon: ft.IconData,
        subtitle: str,
        body: ft.Control,
        col: Any,
        height: float | None = None,
) -> ft.Container:
        controls: list[ft.Control] = [
            ft.Row(
                controls=[
                    ft.Icon(icon, size=25, color=PRIMARY_BLUE),
                    ft.Text(
                        title,
                        size=TEXT_SIZE_CARD_TITLE,
                        weight=ft.FontWeight.BOLD,
                        font_family=FONT_FAMILY_HEADER,
                        color=TEXT_PRIMARY,
                        expand=True,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Text(subtitle, size=TEXT_SIZE_BODY, color=TEXT_SECONDARY),
            ft.Divider(color=BORDER_DEFAULT, height=1),
            body,
        ]

        return ft.Container(
            content=ft.Column(
                controls=controls,
                spacing=16,
            ),
            padding=CARD_PADDING,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER_DEFAULT),
            border_radius=CARD_RADIUS,
            col=col,
            height=height,
        )