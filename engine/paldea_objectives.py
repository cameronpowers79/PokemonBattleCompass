"""Read-only map objectives from version-specific acquisition catalogs and Journey state."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable
import re
import unicodedata
from engine.data_loader import load_json
from engine.game_support import matches_game, resolve_game_record
from engine.paldea_locations import MapPoint, paldea_locations
from engine.paldea_readiness import SourceRequirements


@dataclass(frozen=True)
class ObjectiveMarker:
    objective_id: str
    title: str
    kind: str
    target: str
    asset: str
    location_id: str
    location_name: str
    point: MapPoint
    precision: str
    method: str
    detail: str
    preview: bool = False
    locations_url: str = ""
    requirements: SourceRequirements = SourceRequirements()
    encounter_levels: tuple[int, int] | None = None


@dataclass(frozen=True)
class MapObjective:
    id: str
    title: str
    kind: str
    markers: tuple[ObjectiveMarker, ...]
    missing: tuple[str, ...]
    preview: bool = False
    locations_url: str = ""


def serebii_locations_url(acquire_as: str) -> str:
    """SV's location page is keyed by the acquired species, not its evolution."""
    name = acquire_as.split(" (", 1)[0].strip()
    name = re.sub(r"^(?:Paldean|Galarian|Alolan|Hisuian|Kantonian|Johtonian|Hoennian|Unovan)\s+", "", name, flags=re.I)
    name = re.sub(r"\s+(?:Male|Female)$", "", name, flags=re.I)
    normalized = unicodedata.normalize("NFKD", name.casefold())
    slug = re.sub(r"[^a-z0-9-]", "", normalized)
    return f"https://www.serebii.net/pokedex-sv/{slug}/locations.shtml" if slug else ""


def _preferred_pokemon_markers(markers: list[ObjectiveMarker]) -> list[ObjectiveMarker]:
    """The catalog curates earliest feasible sources first. Prefer a confirmed
    fixed point for the second location, otherwise retain the next best source.
    Unknown access requirements are never treated as proof of feasibility.
    """
    if not markers:
        return []
    first = markers[0]
    others = [m for m in markers if m.point != first.point]
    fixed_methods = {"fixed_spawn", "fixed_encounter", "static_encounter"}
    second = next((m for m in others if m.precision == "exact" and m.method in fixed_methods), None)
    if second is None and others:
        second = others[0]
    points = {first.point}
    if second is not None:
        points.add(second.point)
    return [m for m in markers if m.point in points]


def _count(value) -> int:
    return value if type(value) is int and value >= 0 else 0


def _source_detail(source: dict) -> str:
    details = []
    for key in ("location_detail", "availability_note"):
        if isinstance(source.get(key), str) and source[key].strip():
            details.append(source[key].strip())
    for encounter in source.get("encounters", []):
        if not isinstance(encounter, dict):
            continue
        low, high = encounter.get("level_min"), encounter.get("level_max")
        if type(low) is int and type(high) is int and 1 <= low <= high <= 100:
            levels = str(low) if low == high else f"{low}–{high}"
            details.append(f"{encounter.get('location', source.get('location', ''))} · Lv. {levels}")
    return "\n".join(dict.fromkeys(details))


def _encounter_levels(source: dict, location_id: str):
    registry = paldea_locations()
    spans = []
    for encounter in source.get("encounters", []):
        if not isinstance(encounter, dict):
            continue
        location = encounter.get("location")
        resolved = registry.resolve(location) if isinstance(location, str) else None
        if resolved is not None and resolved.id != location_id:
            continue
        if resolved is None and len(source.get("map_locations", [])) != 1:
            continue
        low, high = encounter.get("level_min"), encounter.get("level_max")
        if type(low) is int and type(high) is int and 1 <= low <= high <= 100:
            spans.append((low, high))
    return (min(a for a, _ in spans), max(b for _, b in spans)) if spans else None


def _requirements(row, source, kind):
    # SV legacy Pokémon required_badge is not a hard catch gate.
    badges = source.get("required_gym_badges", 0)
    if kind == "item":
        badges = source.get("required_gym_badges", source.get("required_badge", row.get("required_badge", 0)))
    if type(badges) is not int or not 0 <= badges <= 8:
        badges = 0
    return SourceRequirements(
        source.get("traversal_verified") is True,
        tuple(source.get("required_traversal", ())),
        tuple(source.get("required_story_flags", ())),
        badges,
    )


def _objective(key: str, row: dict, kind: str, *, preview=False, limit_pokemon=True) -> MapObjective:
    registry = paldea_locations()
    title = str(row.get("pokemon" if kind == "pokemon" else "name", key))
    target = str(row.get("acquire_as") or title) if kind == "pokemon" else title
    asset = str(row.get("marker_asset") or "")
    locations_url = (str(row.get("locations_url") or serebii_locations_url(target)) if kind == "pokemon" else str(row.get("source_url") or ""))
    if kind == "pokemon":
        sources = [row.get("primary_acquisition"), *row.get("alternate_acquisitions", [])]
    else:
        sources = row.get("sources", [])
    markers: list[ObjectiveMarker] = []
    missing: list[str] = []
    for source in sources:
        if not isinstance(source, dict):
            continue
        ids = source.get("map_locations", [])
        if not ids:
            description = str(source.get("location") or "Location unverified")
            if kind == "item" and _source_detail(source):
                description += " · " + _source_detail(source)
            missing.append(description)
            continue
        for location_id in ids:
            # Optional exact normalized position, tied to a single verified
            # location reference; multiple-location sources use registry anchors.
            exact_point = None
            raw = source.get("map_position")
            if raw is not None and len(ids) == 1:
                try:
                    exact_point = MapPoint(raw[0], raw[1])
                except (ValueError, TypeError, KeyError, IndexError):
                    missing.append(f"{source.get('location', location_id)} · invalid pickup coordinates")
                    continue
            marker = registry.marker(location_id, exact_point=exact_point)
            if marker is None:
                location = registry.resolve(location_id)
                missing.append(location.name if location else str(location_id))
                continue
            entry = ObjectiveMarker(
                key, title, kind, target, asset, marker.location.id, marker.location.name,
                marker.point, marker.precision, str(source.get("method") or ""),
                _source_detail(source), preview, str(source.get("source_url") or locations_url) if kind == "item" else locations_url,
                _requirements(row, source, kind), _encounter_levels(source, marker.location.id),
            )
            if entry not in markers:
                markers.append(entry)
    if not markers and not missing:
        missing.append("Location unverified")
    if kind == "pokemon" and limit_pokemon:
        markers = _preferred_pokemon_markers(markers)
    return MapObjective(key, title, kind, tuple(markers), tuple(dict.fromkeys(missing)), preview, locations_url)


class ObjectiveCatalog:
    """Version-filtered records. No Journey writes and no speculative availability."""
    def __init__(self, game: str, pokemon_rows=None, item_rows=None):
        if game not in ("Scarlet", "Violet"):
            raise ValueError("Paldea objectives require Scarlet or Violet")
        self.game = game
        def by_id(rows, filename):
            if rows is None:
                rows = load_json(filename)
            return {row["id"]: resolve_game_record(row, game) for row in rows
                    if matches_game(row, game)}
        self.pokemon = by_id(pokemon_rows, "journey_pokemon")
        self.items = by_id(item_rows, "journey_items")

    def preview(self, catalog_id: str) -> MapObjective | None:
        row = self.pokemon.get(catalog_id)
        if row is None:
            return None
        return _objective(f"preview:{catalog_id}", row, "pokemon", preview=True)

    def preview_item(self, catalog_id: str) -> MapObjective | None:
        row = self.items.get(catalog_id)
        if row is None:
            return None
        return _objective(f"preview:item:{catalog_id}", row, "item", preview=True)

    def pending(self, state: dict, *, starter: str | None = None) -> tuple[MapObjective, ...]:
        obtained = {r.get("id") for r in state.get("pokemon_objectives", [])
                    if isinstance(r, dict) and r.get("obtained") is True}
        objectives: list[MapObjective] = []
        for planned_id in dict.fromkeys(state.get("planned_pokemon_ids", [])):
            if planned_id in obtained:
                continue
            key = f"pokemon:{planned_id}"
            row = self.pokemon.get(planned_id.split("~", 1)[0])
            if row is None:
                objectives.append(MapObjective(key, planned_id, "pokemon", (), ("No SV acquisition record",)))
                continue
            primary = row.get("primary_acquisition", {})
            if (primary.get("method") == "starter_choice" and starter and
                    str(row.get("acquire_as")).casefold() != starter.casefold()):
                objectives.append(MapObjective(key, row["pokemon"], "pokemon", (), ("Different starter chosen; trade or transfer required",),
                                               locations_url=str(row.get("locations_url") or serebii_locations_url(str(row.get("acquire_as") or row["pokemon"])))))
                continue
            objectives.append(_objective(key, row, "pokemon"))
        for saved in state.get("item_objectives", []):
            if not isinstance(saved, dict) or not saved.get("id"):
                continue
            id_ = saved["id"]
            required = max(_count(saved.get("quantity_required")), _count(saved.get("manual_quantity_required")))
            if required <= _count(saved.get("quantity_obtained")):
                continue
            row = self.items.get(id_)
            key = f"item:{id_}"
            if row is None:
                objectives.append(MapObjective(key, id_.replace("_", " ").title(), "item", (), ("No SV item location record",)))
                continue
            objectives.append(_objective(key, row, "item"))
        return tuple(objectives)


FILTERS = {"all": "Everything", "pokemon": "Pokémon", "items": "Items",
           "current": "Current Objectives Only", "highlighted": "Highlighted Marker Only",
           "materials": "Material Locator Only"}


def filter_objectives(objectives: Iterable[MapObjective], filter_id: str,
                      selected_ids: frozenset[str] = frozenset(), *,
                      current_ids: frozenset[str] = frozenset()) -> tuple[MapObjective, ...]:
    if filter_id == "all":
        return tuple(objectives)
    if filter_id == "pokemon":
        return tuple(o for o in objectives if o.kind == "pokemon")
    if filter_id == "items":
        return tuple(o for o in objectives if o.kind == "item")
    if filter_id == "current":
        return tuple(o for o in objectives if o.id in current_ids and not o.preview)
    if filter_id == "highlighted":
        return tuple(o for o in objectives if o.id in selected_ids)
    if filter_id == "materials":
        return tuple(o for o in objectives if o.kind == "material")
    raise ValueError(f"Unknown Paldea objective filter: {filter_id}")


def group_markers(objectives: Iterable[MapObjective]) -> dict[MapPoint, tuple[ObjectiveMarker, ...]]:
    grouped: dict[MapPoint, list[ObjectiveMarker]] = {}
    for objective in objectives:
        for marker in objective.markers:
            group = grouped.setdefault(marker.point, [])
            if marker not in group:
                group.append(marker)
    return {point: tuple(entries) for point, entries in grouped.items()}
