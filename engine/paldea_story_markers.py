"""Read-only badge-opponent overlays for the printed Paldea Journey map."""
from dataclasses import dataclass
from functools import lru_cache

from engine.data_loader import load_json
from engine.game_support import matches_game
from engine.paldea_locations import MapPoint, paldea_locations
from engine.paldea_progress import GYMS, SQUADS, TITANS

# Centers of the printed pins on the user's 1960 x 1960 reference artwork.
# These are artwork hit targets, not city centers or precise world coordinates.
GYM_POINTS = {
    "cortondo": (563, 1461), "artazon": (1456, 1423),
    "levincia": (1586, 1136), "cascarrafa": (600, 1037),
    "medali": (779, 867), "montenevera": (1078, 563),
    "alfornada": (362, 1693), "glaseado": (1101, 674),
}
TITAN_PINS = {
    "stony_cliff": ("Stony Cliff Titan", (1317, 1365), ("Klawf",)),
    "open_sky": ("Open Sky Titan", (226, 1232), ("Bombirdier",)),
    "lurking_steel": ("Lurking Steel Titan", (1486, 984), ("Orthworm",)),
    "quaking_earth": ("Quaking Earth Titan", (245, 1027), ()),
    "false_dragon": ("False Dragon Titan", (649, 548), ("Dondozo", "Tatsugiri")),
}
SQUAD_POINTS = {
    "segin": (600, 1143), "schedar": (1431, 1344),
    "navi": (1188, 880), "ruchbah": (895, 326), "caph": (1626, 669),
}


@dataclass(frozen=True)
class LeagueMember:
    name: str
    role: str
    specialization: str
    ace_level: int


@dataclass(frozen=True)
class StoryMarker:
    badge_id: str
    title: str
    category: str
    point: MapPoint
    names: tuple[str, ...]
    specialization: str
    level_label: str
    level_value: str
    starmobile_level: int | None = None
    league_members: tuple[LeagueMember, ...] = ()
    hitbox: tuple[int, int] = (42, 54)

    def badge_status(self, earned: frozenset[str] | None) -> str:
        if self.category == "league" or earned is None:
            return "Not tracked"
        return "Earned" if self.badge_id in earned else "Not Yet Earned"


def _point(pixel):
    return paldea_locations().point_from_reference(*pixel)


def _types(row):
    return tuple(dict.fromkeys(t for t in (row.get("Type1"), row.get("Type2")) if t))


@lru_cache(maxsize=2)
def story_markers(game: str) -> tuple[StoryMarker, ...]:
    """Read levels and specialties from the existing version-filtered battle catalog."""
    if game not in ("Scarlet", "Violet"):
        raise ValueError("Paldea story markers require Scarlet or Violet")
    rows = [r for r in load_json("opponents") if matches_game(r, game)]

    result = []
    for key, label in GYMS.items():
        town, name = label.split(" · ")
        title = f"{town} Gym"
        battles = [r for r in rows if r["Trainer"] == name and r["Battle"] == title]
        aces = [max((r for r in battles if r["BattleOrder"] == order), key=lambda r: r["Slot"])
                for order in (1, 2)]
        result.append(StoryMarker(key, title, "gym", _point(GYM_POINTS[key]), (name,),
                                  aces[0]["TeraType"], "Ace Level",
                                  "/".join(str(r["Level"]) for r in aces)))

    for key in TITANS:
        title, pixel, names = TITAN_PINS[key]
        if key == "quaking_earth":
            names = ("Great Tusk" if game == "Scarlet" else "Iron Treads",)
        # Stage 1 and stage 2 share the same level; do not show a fake rematch.
        battlers = [next(r for r in rows if r["Trainer"] == name and r["Pokemon"] == name)
                    for name in names]
        types = " / ".join(dict.fromkeys(t for r in battlers for t in _types(r)))
        levels = str(battlers[0]["Level"]) if len(names) == 1 else " / ".join(
            f"{r['Pokemon']} {r['Level']}" for r in battlers)
        result.append(StoryMarker(key, title, "titan", _point(pixel), names, types, "Level", levels))

    for key, label in SQUADS.items():
        squad, name = label.split(" · ")
        title = f"{squad} Squad Base"
        battles = [r for r in rows if r["Trainer"] == name and r["Battle"] == title]
        first = [r for r in battles if r["BattleOrder"] == 1]
        mobile = next(r for r in first if r["Pokemon"].endswith(" Starmobile"))
        ace = max(r["Level"] for r in first if r is not mobile)
        rematch = max(r["Level"] for r in battles if r["BattleOrder"] == 2)
        result.append(StoryMarker(key, title, "star", _point(SQUAD_POINTS[key]), (name,),
                                  mobile["Type1"], "Ace Level", f"{ace}/{rematch}", mobile["Level"]))
    # The league's overlapping printed pins form a single hit target.
    members = []
    for name in ("Rika", "Poppy", "Larry", "Hassel", "Geeta"):
        ace = max((r for r in rows if r["Trainer"] == name and r["Battle"] == "Pokémon League"),
                  key=lambda r: r["Slot"])
        champion = name == "Geeta"
        # Geeta uses a mixed-type roster; her Rock Tera ace is not a specialty.
        specialty = f"Mixed types (ace Tera: {ace['TeraType']})" if champion else ace["TeraType"]
        members.append(LeagueMember(name, "Top Champion" if champion else "Elite Four",
                                    specialty, ace["Level"]))
    result.append(StoryMarker("pokemon_league", "Pokémon League", "league", _point((755, 1292)),
                              tuple(m.name for m in members), "", "", "",
                              league_members=tuple(members), hitbox=(80, 90)))
    return tuple(result)
