'''ui/constants.py'''

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = PROJECT_ROOT / "assets"

TYPE_BADGE_DIR = ASSETS_DIR / "type_badges"

SPRITE_DIR = (
    ASSETS_DIR
    / "raw"
    / "pokesprite"
    / "pokemon-gen8"
    / "regular"
)

NOTE_ICONS = {
    "info": "ℹ️",
    "opportunity": "💡",
    "caution": "⚠️",
    "warning": "🚨",
}

TYPE_COLORS = {
    "Normal": "#A8A77A",
    "Fire": "#EE8130",
    "Water": "#6390F0",
    "Electric": "#F7D02C",
    "Grass": "#7AC74C",
    "Ice": "#96D9D6",
    "Fighting": "#C22E28",
    "Poison": "#A33EA1",
    "Ground": "#E2BF65",
    "Flying": "#A98FF3",
    "Psychic": "#F95587",
    "Bug": "#A6B91A",
    "Rock": "#B6A136",
    "Ghost": "#735797",
    "Dragon": "#6F35FC",
    "Dark": "#705746",
    "Steel": "#B7B7CE",
    "Fairy": "#D685AD",
}

POKEMON_TYPES = [
    "Normal",
    "Fire",
    "Water",
    "Electric",
    "Grass",
    "Ice",
    "Fighting",
    "Poison",
    "Ground",
    "Flying",
    "Psychic",
    "Bug",
    "Rock",
    "Ghost",
    "Dragon",
    "Dark",
    "Steel",
    "Fairy",
]

# Dominant fully opaque RGB from the 18 supplied Gen IX non-Tera badges.
TYPE_COLORS_GEN8 = TYPE_COLORS
TYPE_COLORS_GEN9 = {'Bug': '#81A253', 'Dark': '#403525', 'Dragon': '#5757DD', 'Electric': '#E9C741', 'Fairy': '#E473E8', 'Fighting': '#F0961C', 'Fire': '#D21A27', 'Flying': '#87BCF7', 'Ghost': '#662B75', 'Grass': '#4DA851', 'Ground': '#7D4F33', 'Ice': '#4EDEF8', 'Normal': '#AEAEAE', 'Poison': '#9158DC', 'Psychic': '#EC4089', 'Rock': '#BBB18A', 'Steel': '#5D9FBA', 'Water': '#2380C5'}

def type_colors_for_game(game):
    return TYPE_COLORS_GEN9 if str(game).strip().casefold() in {"scarlet", "violet", "scarlet/violet"} else TYPE_COLORS_GEN8
