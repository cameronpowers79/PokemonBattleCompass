# Phase 4B.3 · Paldea objective markers and filtering

Install over 4B.2. Extract into the project root and restart. No artwork, existing acquisition catalogs, save schema, battle logic or Galar Journey code changes.

## Alfornada Cavern

The user supplied a zoomed screenshot with the entrance circled. Matching the surrounding artwork against the original square reference gives approximately (372, 1569) in reference pixels, or normalized (0.189796, 0.800510). This replaces the cavern's previously unlocated registry entry. It is an entrance reference, not a precise Glimmet spawn position.

## Map behavior

The map reads the current game's acquisition catalog and the player's existing saved planned Pokémon IDs and obtained flags. It also accepts pending item quantities and the version-specific item source catalog. Completed Pokémon and fully obtained item objectives do not generate markers. The full Team Planner, item requirement derivation, Journey Checklist and Current Objectives UI are subsequent batches.

The old four alignment buttons have been replaced with a temporary searchable Preview Pokémon field. Choose a catalog target by name; the map adds its acquisition marker or reports an unmapped source. Multiple previews may be added. Clear previews removes them all. Previews do not mutate the player's Journey or create checklist entries. The actual catalog remains game-filtered, including exclusives. Previewing a starter shows its catalog location/availability note; actual pending objectives for a different chosen starter are not assigned a starter-choice marker.

Each group of markers at one geographic coordinate displays a single Pokémon/item marker and the number of unique represented objectives when greater than one. Select a marker to see its target Pokémon, source, location, precision, and known encounter levels. Marker art uses the catalog asset, with the existing Gen IX/Gen VIII artwork resolver as a fallback. Missing images get a generic marker icon. Locations with insufficient precision are accessible through the Unmapped button; a province-wide location does not get a guessed pin.

Everything, Pokémon, Items and Highlighted Marker Only are implemented. Highlighted follows the selected objective(s) at a shared location and their other known locations. Reset clears the highlight and camera, preserving previews. Expanding the map carries the current objective/preview snapshot and filter into the larger independent view; changing selection/filter there leaves the embedded map unchanged. The mouse-wheel correction remains in place. Availability/danger and Current Objectives filtering require the later 4B.4/4F logic and are not enabled yet.

For exact field pickups, a future catalog source may contain one valid map_locations ID and a map_position pair of normalized coordinates. Town-level shop sources use the registry anchor. No actual SV item acquisition records have been added in this batch; the item marker path was checked with isolated fixtures, not invented real item records.

## Quick UAT

1. Select Glimmora in Preview Pokémon. Verify its Glimmet marker is on the circled Alfornada Cavern entrance. Select the marker to see details.
2. Select Pawmot and Clodsire. Reset the map. Both should share one South Province (Area One) marker with count 2; selecting it shows both objectives.
3. Select Pachirisu. Its currently broad South Province reference should appear under Unmapped, without a guessed marker.
4. Switch Show markers between Everything, Pokémon, Items and Highlighted Marker Only. The SV item filter may be empty until 4D.
5. Expand, pan, zoom, and close the map. Clear previews. Check that badge state remains unchanged and a Sword/Shield Journey still shows its ordinary map.

The actual Flet browser viewer was exercised with catalog marker data, grouping, click details, dropdown search/selection, zoom and expanded view. Native Windows rendering remains for UAT. The current screen still has only the badge tracker and map; the agreed checklist/map layout and planners are integrated later.
