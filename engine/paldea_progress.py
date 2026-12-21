"""Independent Paldea milestones. Display order does not constrain progression."""
from engine.gen9_acquisition import SV_CATCH_THRESHOLD_BY_BADGES

GYMS = {
    "cortondo": "Cortondo · Katy",
    "artazon": "Artazon · Brassius",
    "levincia": "Levincia · Iono",
    "cascarrafa": "Cascarrafa · Kofu",
    "medali": "Medali · Larry",
    "montenevera": "Montenevera · Ryme",
    "alfornada": "Alfornada · Tulip",
    "glaseado": "Glaseado · Grusha",
}
TITANS = {
    "stony_cliff": ("Klawf", "dash"),
    "open_sky": ("Bombirdier", "swim"),
    "lurking_steel": ("Orthworm", "high_jump"),
    "quaking_earth": ("Quaking Earth", "glide"),
    "false_dragon": ("Dondozo & Tatsugiri", "climb"),
}
SQUADS = {
    "segin": "Segin · Giacomo",
    "schedar": "Schedar · Mela",
    "navi": "Navi · Atticus",
    "ruchbah": "Ruchbah · Ortega",
    "caph": "Caph · Eri",
}
BADGES = (*GYMS, *TITANS, *SQUADS)


def titan_labels(game):
    labels = {}
    for key, (name, ability) in TITANS.items():
        if key == "quaking_earth":
            name = "Great Tusk" if game == "Scarlet" else "Iron Treads"
        labels[key] = f"{name} · {ability.replace('_', ' ').title()}"
    return labels


def traversal_unlocks(earned):
    return frozenset(ability for key, (_, ability) in TITANS.items() if key in earned)


def gym_progress(earned):
    count = len(GYMS.keys() & set(earned))
    return count, SV_CATCH_THRESHOLD_BY_BADGES[count]


def valid_badges(value):
    return (isinstance(value, list) and all(isinstance(k, str) and k in BADGES for k in value)
            and len(value) == len(set(value)))
