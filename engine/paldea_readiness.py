"""Independent access, wild-catch and level-risk assessments for Paldea.

No inferred traversal gates or hard catch locks. Party levels are the saved
active party, not the box, planned team or badge-based level cap.
"""
from dataclasses import dataclass

from engine.gen9_acquisition import SV_CATCH_THRESHOLD_BY_BADGES, TRAVERSAL_ABILITIES
from engine.paldea_progress import GYMS, TITANS, SQUADS, traversal_unlocks
from engine.paldea_locations import paldea_locations


@dataclass(frozen=True)
class Progress:
    badges: frozenset[str] = frozenset()
    gym_badges: int = 0
    party_levels: tuple[int, ...] = ()
    story_flags: frozenset[str] = frozenset()

    @classmethod
    def from_state(cls, state):
        levels = tuple(m["Level"] for m in state.team_data
                       if isinstance(m, dict) and type(m.get("Level")) is int and 1 <= m["Level"] <= 100)
        return cls(state.paldea_badges, state.earned_badges, levels)

    @property
    def average_level(self):
        return sum(self.party_levels) / len(self.party_levels) if self.party_levels else None

    @property
    def catch_cap(self):
        return SV_CATCH_THRESHOLD_BY_BADGES[self.gym_badges]


@dataclass(frozen=True)
class SourceRequirements:
    traversal_verified: bool = False
    traversal: tuple[str, ...] = ()
    story_flags: tuple[str, ...] = ()
    gym_badges: int = 0


@dataclass(frozen=True)
class Readiness:
    access: str
    access_notes: tuple[str, ...]
    risk: str
    risk_note: str
    catch_note: str = ""


STORY_LABELS = {
    "auction_unlocked": "Porto Marinada auctions unlocked via Kofu’s Gym Test",
    "starfall_street_complete": "Starfall Street finale completed",
    "raifort_treasures_of_ruin": "History classes and all four Treasures of Ruin caught",
    "pokedex_30_registered": "30 Pokédex species registered",
    "fifth_gym_nemona_defeated": "Nemona defeated after the fifth Gym",
    "area_zero_unlocked": "Area Zero access (three stories completed)",
    "the_way_home_complete": "The Way Home completed",
    "shrine_wo-chien_eight_stakes": "Wo-Chien's eight stakes removed",
    "shrine_chien-pao_eight_stakes": "Chien-Pao's eight stakes removed",
    "shrine_ting-lu_eight_stakes": "Ting-Lu's eight stakes removed",
    "shrine_chi-yu_eight_stakes": "Chi-Yu's eight stakes removed",
}
TRAVERSAL_NAMES = {"dash": "Dash", "swim": "Swim", "high_jump": "High Jump",
                   "glide": "Glide", "climb": "Climb"}


def access_status(req, progress):
    blocked, unknown = [], []
    unlocked = traversal_unlocks(progress.badges)
    if req.traversal_verified:
        missing = set(req.traversal) - unlocked
        if missing:
            blocked.append("Requires traversal: " + ", ".join(TRAVERSAL_NAMES.get(a, a) for a in sorted(missing)))
    elif unlocked != TRAVERSAL_ABILITIES:
        unknown.append("Traversal requirements unverified; a ride upgrade may be needed.")
    if progress.gym_badges < req.gym_badges:
        blocked.append(f"Requires {req.gym_badges} Gym badges.")
    for flag in req.story_flags:
        if flag in progress.story_flags:
            continue
        if flag.startswith("gym-") and flag[4:] in GYMS:
            if flag[4:] not in progress.badges:
                blocked.append(f"Earn the {GYMS[flag[4:]]} Gym Badge first.")
        elif flag.startswith("star-") and flag[5:] in SQUADS:
            if flag[5:] not in progress.badges:
                blocked.append(f"Defeat {SQUADS[flag[5:]]} first.")
        elif flag == "auction_unlocked" and "cascarrafa" in progress.badges:
            continue
        elif flag == "starfall_street_complete" and not SQUADS.keys() <= progress.badges:
            blocked.append("Defeat all five Team Star squad bosses, then complete the finale.")
        elif flag.startswith("league_challenge_"):
            unknown.append("Confirm the required regional Trainer victories; completion is not tracked.")
        elif flag.startswith("possess_"):
            unknown.append(f"Confirm possession of {flag[8:].replace('_', ' ').title()}; not tracked.")
        elif flag == "titan-steel":
            if "lurking_steel" not in progress.badges:
                blocked.append("Defeat the Lurking Steel Titan first.")
        elif flag == "titan-earth":
            if "quaking_earth" not in progress.badges:
                blocked.append("Defeat the Quaking Earth Titan first.")
        elif flag in {"area_zero_unlocked", "the_way_home_complete"} and (progress.gym_badges < 8 or not (TITANS.keys() | SQUADS.keys()).issubset(progress.badges)):
            # All three badge paths are prerequisites, not sufficient proof of completion.
            blocked.append(f"Requires {STORY_LABELS[flag]}; all 18 badges are prerequisites.")
        else:
            unknown.append(f"Confirm {STORY_LABELS.get(flag, flag.replace('_', ' '))}; completion is not tracked.")
    if blocked:
        return "unavailable", tuple(blocked + unknown)
    if unknown:
        return "unverified", tuple(unknown)
    return "available", ("No unmet tracked access requirements.",)


def _range_label(levels):
    return str(levels[0]) if levels[0] == levels[1] else f"{levels[0]}–{levels[1]}"


def assess(marker, progress):
    req = marker.requirements
    access, notes = access_status(req, progress)
    loc = paldea_locations().resolve(marker.location_id)
    region_levels = loc.level_range if loc else None
    # A regional estimate is independent of the particular Pokémon's catch level.
    levels = region_levels or marker.encounter_levels
    basis = "Area levels (approx.)" if region_levels else "Encounter levels (area range unknown)"
    avg = progress.average_level
    if levels is None:
        risk, risk_note = "unknown", "Level risk unknown: no area or encounter range."
    elif avg is None:
        risk, risk_note = "unknown", f"{basis}: {_range_label(levels)}. Add party levels in My Team."
    else:
        risk = "low" if avg >= levels[1] else "caution" if avg >= levels[0] else "high"
        risk_note = f"{basis}: {_range_label(levels)} · party average Lv. {avg:.1f} · {risk.title()} level risk."
    catch = ""
    if marker.kind == "pokemon" and marker.encounter_levels and marker.method in {"wild_encounter", "fixed_spawn", "fixed_encounter", "static_encounter"}:
        lo, hi = marker.encounter_levels
        if hi > progress.catch_cap:
            quantifier = "All" if lo > progress.catch_cap else "Some"
            catch = (f"{quantifier} encounters exceed your Lv. {progress.catch_cap} catch/obedience threshold; "
                     "catching is still possible, but difficulty and obedience may be affected.")
    return Readiness(access, notes, risk, risk_note, catch)
