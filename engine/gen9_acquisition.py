"""Conservative Paldea acquisition/traversal rules (Gen VIII remains unchanged).

No regional danger ratings are stored here: those are UI calculations based on
current party levels and the region's encountered level range.
"""
from __future__ import annotations

TRAVERSAL_ABILITIES = frozenset({"dash", "swim", "high_jump", "glide", "climb"})
TRAVERSAL_CAUTION = (
    "Traversal requirements are not verified for this location; "
    "upgraded traversal capability may be required."
)
SV_CATCH_THRESHOLD_BY_BADGES = {0: 20, 1: 25, 2: 30, 3: 35, 4: 40, 5: 45, 6: 50, 7: 55, 8: 100}


def validate_traversal(acquisition: dict) -> None:
    """Require an explicit verification state and reject ambiguous empty lists."""
    verified = acquisition.get("traversal_verified")
    requirements = acquisition.get("required_traversal")
    if type(verified) is not bool:
        raise ValueError("traversal_verified must be explicitly true or false")
    if not isinstance(requirements, list) or any(
        not isinstance(x, str) or x not in TRAVERSAL_ABILITIES for x in requirements
    ) or len(requirements) != len(set(requirements)):
        raise ValueError("required_traversal must be a unique list of known abilities")
    if not verified and requirements:
        raise ValueError("Cannot assert requirements for an unverified route")


def traversal_notice(acquisition: dict, unlocked: set[str] | frozenset[str]) -> str | None:
    """Return missing-access guidance, not a danger/level warning.

    All five abilities suppress traversal notices; never suppress story gates.
    """
    validate_traversal(acquisition)
    if not set(unlocked).issubset(TRAVERSAL_ABILITIES):
        raise ValueError("Unknown traversal ability")
    if TRAVERSAL_ABILITIES.issubset(unlocked):
        return None
    if not acquisition["traversal_verified"]:
        return TRAVERSAL_CAUTION
    missing = set(acquisition["required_traversal"]) - set(unlocked)
    return "Requires traversal: " + ", ".join(sorted(missing)) if missing else None


def catch_penalty_notice(encounter_level: int, gym_badges: int) -> bool:
    """True if SV applies badge-related wild catch/obedience restrictions.

    Unlike Galar, this warning never implies the Pokémon cannot be caught.
    """
    if gym_badges not in SV_CATCH_THRESHOLD_BY_BADGES:
        raise ValueError("Gym badge count must be between 0 and 8")
    if type(encounter_level) is not int or not 1 <= encounter_level <= 100:
        raise ValueError("Encounter level must be 1..100")
    return encounter_level > SV_CATCH_THRESHOLD_BY_BADGES[gym_badges]


def validate_sv_journey_record(record: dict) -> None:
    if not record.get("Game") or not set((record["Game"] if isinstance(record["Game"], list) else [record["Game"]])).issubset({"Scarlet", "Violet"}):
        raise ValueError("SV journey records must identify Scarlet/Violet")
    if not isinstance(record.get("required_badge"), int) or not 0 <= record["required_badge"] <= 8:
        raise ValueError("required_badge must be an integer 0..8")
    sources = [record.get("primary_acquisition"), *record.get("alternate_acquisitions", [])]
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("Acquisition source must be an object")
        validate_traversal(source)
        for encounter in source.get("encounters", []):
            low, high = encounter.get("level_min"), encounter.get("level_max")
            if low is not None or high is not None:
                if type(low) is not int or type(high) is not int or not 1 <= low <= high <= 100:
                    raise ValueError("Encounter level bounds must be valid")
