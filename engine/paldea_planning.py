"""Paldea-only planner derivations. Reference records are never rewritten."""
from collections import Counter
from copy import deepcopy
from functools import lru_cache
import unicodedata

from engine.gen9_identity import resolve_sv_candidates
from engine.data_loader import load_json
from engine.game_support import matches_game, resolve_game_record


TRANSFER_LOCATION = "Trade or Pokémon HOME"
TRANSFER_NOTE = ("No base-game Paldea acquisition is modeled. Obtain through trade "
                 "or Pokémon HOME; DLC encounters are outside the Compass's current scope.")


@lru_cache(maxsize=1)
def _transfer_references():
    """Use only certified SV-compatible identities, not arbitrary Galar species."""
    extra = load_json("pokemon_team_extra_sv")["pokemon"]
    battle = load_json("pokemon_battle_extra_sv")["learnsets"]["pokemon"]
    return extra, frozenset(battle)


def sv_planner_catalog(game, rows=None):
    """Base-game acquisition records plus compatible Galar transfer targets.

    Synthesized rows carry no Galar locations, evolution requirements or move data.
    IDs reuse the existing Galar target ID when it does not collide with an SV row.
    """
    if game not in ("Scarlet", "Violet"):
        raise ValueError("SV planner catalog requires Scarlet or Violet")
    rows = load_json("journey_pokemon") if rows is None else rows
    native = [resolve_game_record(row, game) for row in rows if matches_game(row, game)]
    occupied = {row["id"] for row in native}
    native_ids = {identity for row in native for name in row.get("types", {})
                  for identity in resolve_sv_candidates(name)}
    extra, supported = _transfer_references()
    transfers = []
    for row in rows:
        if not any(matches_game(row, g) for g in ("Sword", "Shield")) or row["id"] in occupied:
            continue
        target = row["pokemon"]
        # In the legacy Galar catalog, an unqualified regional default may
        # refer to Galarian Weezing, etc. Match its actual natural types.
        old_types = row.get("types", {}).get(target) or row.get("types", {}).get("Galarian " + target)
        for name in (target, "Galarian " + target):
            profile = extra.get(name)
            if not profile or profile["types"] != old_types:
                continue
            ids = set(resolve_sv_candidates(name))
            if not ids or not ids <= supported or ids & native_ids:
                continue
            transfers.append({
                "id": row["id"], "pokemon": name, "acquire_as": name,
                "marker_pokemon": name, "marker_asset": row.get("marker_asset", ""),
                "Game": [game], "transfer_only": True, "required_badge": 0,
                "types": {name: list(profile["types"])},
                "primary_acquisition": {"method": "trade_or_home", "location": TRANSFER_LOCATION,
                                        "map_locations": [], "encounters": [], "availability_note": TRANSFER_NOTE},
                "alternate_acquisitions": [], "evolution_steps": [], "required_items": [],
                "evolution_summary": "Transfer the planned Pokémon",
            })
            occupied.add(row["id"])
            native_ids.update(ids)
            break
    return native + transfers


def _name(value):
    return unicodedata.normalize("NFKC", str(value or "")).casefold().replace("’", "'").strip()


def family_path(record):
    """Follow the chosen final species, not sibling evolution branches."""
    target = record.get("pokemon", "")
    stages = [target]
    steps = []
    for _ in range(len(record.get("evolution_steps", []))):
        step = next((s for s in record.get("evolution_steps", [])
                     if _name(s.get("to")) == _name(stages[0]) and s.get("from") not in stages), None)
        if not step or not step.get("from"):
            break
        stages.insert(0, step["from"])
        steps.insert(0, step)
    acquire = record.get("acquire_as")
    if acquire and acquire not in stages:
        stages.insert(0, acquire)
    return stages, steps


def planned_record(row, planned_id, prefs):
    result = deepcopy(row)
    result["id"] = planned_id
    result["catalog_id"] = row["id"]
    form = prefs.get("form", "")
    if row["id"].startswith("squawkabilly-"):
        form = row["id"].split("-", 1)[1].title()
        result["pokemon"] = f"Squawkabilly ({form})"
        result["types"][result["pokemon"]] = result["types"]["Squawkabilly"]
        result["acquire_as"] = result["pokemon"]
    return result


def _ids(name, prefs=None):
    prefs = prefs or {}
    return set(resolve_sv_candidates(name, gender=prefs.get("gender"), form=prefs.get("form")))


def owned_objectives(catalog, state, owned):
    """One owned individual satisfies at most one active planned member."""
    by_id = {r["id"]: r for r in catalog}
    preferences = state.get("planned_pokemon_forms", {})
    entries = []
    for pid in state.get("planned_pokemon_ids", []):
        row = by_id.get(pid.split("~", 1)[0])
        if row:
            prefs = preferences.get(pid, {})
            entries.append((pid, row, prefs))
    entries.sort(key=lambda e: bool(e[2].get("gender") or e[2].get("form") or e[1]["id"].startswith("squawkabilly-")), reverse=True)
    available = list(owned)
    obtained = set()
    for pid, row, prefs in entries:
        selected = planned_record(row, pid, prefs)
        stages, _ = family_path(row)
        # Replace the final stage by a specific form where selected.
        stages = [selected["pokemon"] if s == row["pokemon"] else s for s in stages]
        if row["id"].startswith("squawkabilly-"):
            stages = [selected["pokemon"]]
        expected_gender = _name(prefs.get("gender"))
        if row["pokemon"] == "Gallade":
            expected_gender = "male"
        elif row["pokemon"] in ("Froslass", "Vespiquen", "Salazzle"):
            expected_gender = "female"
        for i, member in enumerate(available):
            gender = _name(member.get("Gender"))
            if expected_gender and gender != expected_gender:
                # Explicit sexed final names also identify their own sex.
                if not _name(member.get("Pokemon")).endswith(expected_gender + ")") and not _name(member.get("Pokemon")).endswith(" " + expected_gender):
                    continue
            owned_ids = _ids(member.get("Pokemon"), {"gender": member.get("Gender"), "form": member.get("Form")})
            if not owned_ids:
                continue
            for stage in stages:
                # Preferences on final forms do not constrain pre-evolutions.
                stage_prefs = prefs if stage == selected["pokemon"] else {}
                desired = _ids(stage, stage_prefs)
                if desired and owned_ids <= desired:
                    obtained.add(pid)
                    available.pop(i)
                    break
            else:
                continue
            break
    return [{"id": pid, "obtained": True} for pid in state.get("planned_pokemon_ids", []) if pid in obtained]


def item_requirements(catalog, items, state):
    """One copy per evolution item and per planned SV TM use; no recipe modeling."""
    by_id = {r["id"]: r for r in catalog}
    item_by_name = {_name(r["name"]): r for r in items}
    item_by_id = {r["id"]: r for r in items}
    evolution = {name:r for name,r in item_by_name.items() if r.get("category") == "evolution_item"}
    totals = Counter()
    for pid in state.get("planned_pokemon_ids", []):
        row = by_id.get(pid.split("~", 1)[0])
        if row is None:
            continue
        _, steps = family_path(row)
        needed = {}
        for req in row.get("required_items", []):
            if isinstance(req, str) and _name(req) in item_by_name:
                needed[item_by_name[_name(req)]["id"]] = 1
            elif isinstance(req, dict) and req.get("item_id") in item_by_id:
                quantity = req.get("quantity", 1)
                if type(quantity) is int and quantity > 0:
                    needed[req["item_id"]] = quantity
        for step in steps:
            method = _name(step.get("method"))
            # A choice between two pots is not a requirement to obtain both.
            if "cracked pot" in method and "chipped pot" in method:
                continue
            for name, item in evolution.items():
                if name == _name(step.get("item")) or name in method:
                    needed[item["id"]] = 1
            if step.get("coins") == 999 and "gimmighoul_coin" in item_by_id:
                needed["gimmighoul_coin"] = 999
            if method == "defeat_leader_crest_bisharp_then_level" and "leaders_crest" in item_by_id:
                needed["leaders_crest"] = 1
        totals.update(needed)
        for slot in state.get("planned_moves", {}).get(pid, []):
            if isinstance(slot, dict):
                item = item_by_id.get(slot.get("source_item_id"))
                if item and item.get("category") == "tm":
                    totals[item["id"]] += 1
    return dict(totals)
