# Phase 4F.3 — Material Locator and area risk

Install over Phase 4F.2a in the project root.

## Material Locator

The temporary Pokémon/item preview dropdown has been replaced with Material Locator
on both the embedded and expanded Paldea maps. Enter or select any supported
species in a material family (e.g., Skiddo or Gogoat, Gible or Garchomp).
The locator searches the entire family for up to two distinct known habitats.
It does not add anything to Team Planner, the checklist, Current Objectives,
or saved Journey data.

Searching selects Material Locator Only, without resetting zoom or pan.
Everything can show materials alongside ordinary objectives; the other objective
filters retain their original meaning. Clear removes the temporary search and
restores the prior filter if Material Locator Only is still selected.
The expanded map starts with the embedded search and filter, but can be searched
independently.

Habitats favor accessible, repeatable wild encounters and manageable levels,
with fixed/static encounters as fallback. Relative spawn density has not been
verified; these are known habitats, not guaranteed optimal farming spots.
Version-specific availability and existing story/traversal gates are respected.
Ditto and Gimmighoul have special notes. No TM recipes, material quantities,
or crafting inventory are tracked.

## Reference data

The supplemental `data/paldea_material_habitats.json` file reuses the previously
researched Phase 4C wild encounter observations. It uses standard Journey source
fields, including map_locations, encounters, traversal_verified, required_traversal,
and optional story flags. Its regional locations are approximate, not exact
spawn coordinates. Existing Journey acquisition records take precedence over
supplemental records for the same species and area; edit the applicable Journey
record if one already exists. Restart the app after editing reference JSON.
The locator covers 174 supported families in each base-game version; unsupported
families without mapped habitats or material drops are not offered.

Material-family mechanics references:
- https://bulbapedia.bulbagarden.net/wiki/TM_Material
- https://www.serebii.net/itemdex/skiddoleaf.shtml

South Province (Area One) now has an approximate regional level range of 3–8,
matching the map reference. This supplies area risk for items without their own
encounter range.

Existing journey_pokemon.json, journey_items.json, assets, saved Journey schemas,
and battle calculations are unchanged. In particular, the playtest-verified
TM133 traversal requirement is untouched.

## Verification

Targeted locator, readiness, map interaction, and planner tests were exercised,
including mounted Flet transport. Native Windows rendering and touch gestures
still require UAT. Confirm the locator and Clear behavior at non-default zoom
levels, both embedded and expanded, and check the TM065 Area One marker.
