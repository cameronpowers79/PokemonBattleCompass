"""Geographic references for Paldea, shared by all future Journey locators.

A regional marker is a representative map anchor, never a confirmed encounter,
shop entrance or field pickup. Traversal and encounter levels remain properties
of individual acquisition sources in gen9_acquisition.
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Iterable

from engine.data_loader import load_json


KINDS = frozenset({"group", "area", "town", "site", "sea"})
PRECISIONS = frozenset({"region", "landmark", "unlocated"})


def normalize_location_key(value: str) -> str:
    """Normalize display names and IDs while preserving numbered areas."""
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", value).strip("_")


@dataclass(frozen=True)
class MapPoint:
    """Normalized top-left artwork coordinates, independent of render size."""
    x: float
    y: float

    def __post_init__(self):
        for value in (self.x, self.y):
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError("Map coordinates must be finite numbers between 0 and 1")

    def as_pixels(self, width: float, height: float) -> tuple[float, float]:
        return self.x * width, self.y * height


@dataclass(frozen=True)
class PaldeaLocation:
    id: str
    name: str
    kind: str
    point: MapPoint | None
    reference_pixel: tuple[int, int] | None
    precision: str
    level_range: tuple[int, int] | None
    parent_id: str | None
    aliases: tuple[str, ...]
    note: str | None = None
    source_url: str | None = None


@dataclass(frozen=True)
class LocationMarker:
    location: PaldeaLocation
    point: MapPoint
    precision: str


class PaldeaLocationRegistry:
    def __init__(self, document: dict):
        if document.get("schema_version") != 1 or document.get("region") != "Paldea":
            raise ValueError("Unsupported Paldea location registry")
        self.map_asset = document["map_asset"]
        size = document["reference_size"]
        if (not isinstance(size, list) or len(size) != 2 or
                any(type(n) is not int or n <= 0 for n in size) or size[0] != size[1]):
            raise ValueError("Paldea reference artwork must be square")
        if self.map_asset != "paldea_map_base.png":
            raise ValueError("Unexpected Paldea map asset")
        self.reference_size: tuple[int, int] = (size[0], size[1])
        self._by_id: dict[str, PaldeaLocation] = {}
        self._keys: dict[str, str] = {}
        for row in document["locations"]:
            location_id, name = row["id"], row["name"]
            kind, precision = row["kind"], row["precision"]
            if not isinstance(location_id, str) or not location_id or normalize_location_key(location_id) != location_id:
                raise ValueError(f"Invalid canonical location ID: {location_id!r}")
            if location_id in self._by_id:
                raise ValueError(f"Duplicate location ID: {location_id}")
            if not isinstance(name, str) or not name.strip() or kind not in KINDS or precision not in PRECISIONS:
                raise ValueError(f"Invalid location metadata: {location_id}")
            raw = row["reference_pixel"]
            point = None
            pixel = None
            if raw is not None:
                if (not isinstance(raw, list) or len(raw) != 2 or
                        any(type(n) is not int for n in raw)):
                    raise ValueError(f"Invalid reference pixels: {location_id}")
                pixel = (raw[0], raw[1])
                point = self.point_from_reference(raw[0], raw[1])
            if (point is None) != (precision == "unlocated") or (kind == "group" and point is not None and precision != "region"):
                raise ValueError(f"Invalid marker precision: {location_id}")
            levels = row["level_range"]
            if levels is not None:
                if (not isinstance(levels, list) or len(levels) != 2 or
                        any(type(n) is not int for n in levels) or not 1 <= levels[0] <= levels[1] <= 100):
                    raise ValueError(f"Invalid level range: {location_id}")
            aliases = row["aliases"]
            if not isinstance(aliases, list) or any(not isinstance(a, str) or not normalize_location_key(a) for a in aliases):
                raise ValueError(f"Invalid aliases: {location_id}")
            location = PaldeaLocation(
                location_id, name, kind, point, pixel, precision,
                (levels[0], levels[1]) if levels is not None else None, row["parent_id"],
                tuple(aliases), row.get("note"), row.get("source_url"),
            )
            self._by_id[location_id] = location
            for key in (location_id, name, *aliases):
                normalized = normalize_location_key(key)
                if normalized in self._keys and self._keys[normalized] != location_id:
                    raise ValueError(f"Ambiguous location alias: {key}")
                self._keys[normalized] = location_id
        for location in self._by_id.values():
            seen = {location.id}
            parent = location.parent_id
            while parent is not None:
                if parent not in self._by_id or parent in seen:
                    raise ValueError(f"Invalid parent chain: {location.id}")
                seen.add(parent)
                parent = self._by_id[parent].parent_id

    @property
    def locations(self) -> tuple[PaldeaLocation, ...]:
        return tuple(self._by_id.values())

    def point_from_reference(self, x: float, y: float) -> MapPoint:
        """Convert a pixel coordinate on the original map to normalized units."""
        if type(x) not in (int, float) or type(y) not in (int, float):
            raise ValueError("Reference coordinates must be numbers")
        return MapPoint(x / self.reference_size[0], y / self.reference_size[1])

    def resolve(self, name_or_id: str) -> PaldeaLocation | None:
        key = self._keys.get(normalize_location_key(name_or_id))
        return self._by_id.get(key) if key is not None else None

    def require(self, name_or_id: str) -> PaldeaLocation:
        location = self.resolve(name_or_id)
        if location is None:
            raise KeyError(f"Unknown Paldea location: {name_or_id}")
        return location

    def resolve_many(self, names_or_ids: Iterable[str]) -> tuple[PaldeaLocation, ...]:
        """Deduplicate known aliases in input order; reject unknown references."""
        return tuple(dict.fromkeys(self.require(name) for name in names_or_ids))

    def marker(self, name_or_id: str, *, exact_point: MapPoint | None = None) -> LocationMarker | None:
        """Use a verified caller-supplied pickup point or the geographic anchor.

        A broad geographic record may have an explicitly approximate region
        anchor. A missing anchor stays missing; parent points are not inherited.
        """
        location = self.resolve(name_or_id)
        if location is None:
            return None
        if exact_point is not None:
            if not isinstance(exact_point, MapPoint):
                raise TypeError("Exact pickup coordinates must be a MapPoint")
            return LocationMarker(location, exact_point, "exact")
        if location.point is None:
            return None
        return LocationMarker(location, location.point, location.precision)


@lru_cache(maxsize=1)
def paldea_locations() -> PaldeaLocationRegistry:
    return PaldeaLocationRegistry(load_json("paldea_locations"))
