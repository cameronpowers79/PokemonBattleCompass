"""Read-only Paldea material-family locator, independent of Journey objectives."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from functools import lru_cache
import re
import unicodedata

from engine.data_loader import load_json
from engine.paldea_locations import paldea_locations
from engine.paldea_objectives import MapObjective, ObjectiveCatalog, _objective
from engine.paldea_readiness import Progress, assess

# These base-Paldea families do not have a corresponding TM material.
# Source: Bulbapedia TM Material, Acquisition; starters, legendary and Paradox.
_NO_MATERIAL = frozenset({
    "sprigatito", "fuecoco", "quaxly", "wo-chien", "chien-pao", "ting-lu", "chi-yu",
    "koraidon", "miraidon", "great tusk", "scream tail", "brute bonnet", "flutter mane",
    "slither wing", "sandy shocks", "roaring moon", "iron treads", "iron bundle",
    "iron hands", "iron jugulis", "iron moth", "iron thorns", "iron valiant",
})
_WILD_METHODS = {"wild_encounter", "fixed_spawn", "fixed_encounter", "static_encounter"}
_ACCESS = {"available": 0, "unverified": 1, "unavailable": 2}
_RISK = {"low": 0, "caution": 1, "unknown": 2, "high": 3}


def _species_name(name: str) -> str:
    """Forms and sexes share a material; retain distinct species names."""
    name = re.sub(r"^(?:Paldean|Galarian|Alolan|Hisuian|Kantonian|Johtonian|Unovan)\s+", "", name, flags=re.I)
    return re.sub(r"\s+(?:Male|Female)$", "", name.split(" (", 1)[0], flags=re.I).strip()


def _key(name: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", _species_name(name).casefold())
                   if not unicodedata.combining(c))


def _root(row: dict) -> str:
    steps = row.get("evolution_steps", [])
    origins = [s["from"] for s in steps if s.get("from") and s.get("to")]
    targets = {_key(s["to"]) for s in steps if s.get("to")}
    return _species_name(next((n for n in origins if _key(n) not in targets),
                              row.get("acquire_as") or row["pokemon"]))


@lru_cache(maxsize=1)
def _habitats():
    doc = load_json("paldea_material_habitats")
    if doc.get("schema_version") != 1:
        raise ValueError("Unsupported Paldea material habitat schema")
    return doc["habitats"]


class MaterialLocator:
    """One family per lookup, even when intermediate or final forms are entered.

    Uses the active game's acquisition rows and previously researched ordinary
    spawns. The latter are unverified for traversal, never override a current
    record, and do not imply relative abundance.
    """
    def __init__(self, catalog: ObjectiveCatalog, habitats=None):
        self.catalog = catalog
        self.habitats = _habitats() if habitats is None else habitats
        self.families = defaultdict(list)
        self.aliases = {}
        self.names = {}
        self.roots = {}
        for id_, row in catalog.pokemon.items():
            root = _root(row)
            family = _key(root)
            if family in _NO_MATERIAL or row.get("primary_acquisition", {}).get("method") == "starter_choice":
                continue
            self.families[family].append(id_)
            self.roots.setdefault(family, root)
            names = {root, row["pokemon"], row.get("acquire_as", root), *row.get("types", {})}
            for step in row.get("evolution_steps", []):
                names.update(n for n in (step.get("from"), step.get("to")) if n)
            for name in sorted(names):
                alias = _key(name)
                # Family names and aliases are canonicalized, but display all
                # distinct species stages in the searchable list.
                self.aliases[alias] = family
                self.names.setdefault(alias, _species_name(name))
        self.options = tuple(sorted(self.names.items(), key=lambda item: item[1].casefold()))

    def family_for(self, query: str) -> str | None:
        if not isinstance(query, str):
            return None
        return self.aliases.get(_key(query.strip()))

    def _supplement(self, id_, sources):
        cached = self.habitats.get(id_)
        if not cached:
            return []
        # A non-Area Zero story requirement can apply family-wide (Orthworm
        # is a prime example). Don't infer additional ways around that gate.
        if any(set(s.get("required_story_flags", ())) - {"area_zero_unlocked", "the_way_home_complete"}
               for s in sources):
            return []
        registry = paldea_locations()
        protected = {loc for s in sources if s.get("traversal_verified") or
                     s.get("required_traversal") or s.get("required_story_flags")
                     for loc in s.get("map_locations", ())}
        existing = {loc for s in sources if s.get("method") == "wild_encounter"
                    for loc in s.get("map_locations", ())}
        extra = []
        for source in cached["sources"]:
            ids = source.get("map_locations", ())
            if len(ids) != 1 or source.get("method") != "wild_encounter":
                continue
            loc_id = ids[0]
            loc = registry.resolve(loc_id)
            if not loc or not loc.point or loc_id in protected or loc_id in existing:
                continue
            # Preserve the same editable access metadata as Journey sources.
            # A current acquisition record takes precedence over a cached row.
            extra.append({**source, "source_url": source.get("source_url") or cached["source"]})
        return extra

    def locate(self, query: str, progress: Progress | None = None) -> MapObjective | None:
        family = self.family_for(query)
        if family is None:
            return None
        progress = progress or Progress()
        root = self.roots[family]
        id_ = "material:" + family.replace(" ", "_")
        title = f"{root} family materials"
        candidates = []
        for row_id in self.families[family]:
            row = self.catalog.pokemon[row_id]
            sources = [s for s in [row.get("primary_acquisition"), *row.get("alternate_acquisitions", ())]
                       if isinstance(s, dict) and s.get("method") in _WILD_METHODS]
            sources += self._supplement(row_id, sources)
            if not sources:
                continue
            obj = _objective(id_, {**row, "primary_acquisition": sources[0],
                                  "alternate_acquisitions": sources[1:]},
                             "pokemon", limit_pokemon=False)
            for m in obj.markers:
                note = {
                    "ditto": "A transformed Ditto may drop the material of the Pokémon it copies instead.",
                    "gimmighoul": "Chest encounters provide coins; roaming Gimmighoul also provide coins. Not a normal farming spawn.",
                }.get(family, "")
                detail = "\n".join(part for part in (m.detail, note) if part)
                candidates.append(replace(m, kind="material", title=title, preview=True, detail=detail))

        def rank(m):
            readiness = assess(m, progress)
            levels = m.encounter_levels or (101, 101)
            loc = paldea_locations().resolve(m.location_id)
            regional = loc.level_range[1] if loc and loc.level_range else levels[1]
            # Same modest travel preference as the Phase 4C acquisition
            # ranking, not a new hard traversal requirement.
            burden = 5 if m.location_id == "alfornada_cavern" else 3 if loc and loc.kind == "sea" else 0
            return (_ACCESS[readiness.access], m.method != "wild_encounter",
                    _RISK[readiness.risk], max(regional, levels[1]) + burden,
                    levels[0], m.location_id, m.target)

        # Prioritize normal, repeatable wild encounters; fixed/static sources
        # are fallbacks, not a claim of a reliable farming rate.
        chosen = []
        locations = set()
        for marker in sorted(candidates, key=rank):
            if marker.location_id in locations:
                continue
            locations.add(marker.location_id)
            chosen.append(marker)
            if len(chosen) == 2:
                break
        return MapObjective(id_, title, "material", tuple(chosen),
                            () if chosen else ("No mapped material habitat in this game.",), preview=True)
