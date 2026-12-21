# Phase 4E — Paldea Planner Integration

Install by extracting to the Battle Compass project root, overwriting the matching Python files. No reference JSON, map, sprites, or Journey save files are included. Preserve locally confirmed traversal records and added item sprites.

## Features
- Badge Tracker, Current Objectives, Journey Checklist alongside Paldea map, Team Planner, Move Planner, and planned type coverage, in that order.
- Saved active planner choices, legal SV learnset options, optional explicit TM sources, manual checklist goals, evolution items, and one consumable TM per planned use. Galar TM quantities remain reusable.
- Acquisition status reflects known story/terrain requirements; unknown traversal is flagged rather than asserted. The map receives derived and manual objectives and removes markers when goals are fulfilled.
- Team Planner links to SV Serebii locations, supports planned forms and duplicate individuals, and synchronizes obtained state against saved party and box. Prefill a caught Pokémon in My Team (if party is full, free a slot first).
- Gen IX defensive coverage honors supported Gen IX immunity abilities. Gimmighoul Coins can be updated as a quantity rather than one at a time.
- Gen IX held-item recommendation dialog can add catalog-backed goals to Journey Checklist.

## UAT
1. Add two compatible Pokémon and choose the same explicit TM in both Move Planner rows. Verify quantity 2, then add a manual copy and verify 3. Mark each acquired and check marker removal/restoration.
2. Add an evolution target, e.g. Ceruledge in Violet. Review its required armor, location link, and marker. Save a caught Charcadet in My Team and return; the objective should be acquired.
3. Add a gated TM and an unverified route, check their status, earn/undo the appropriate badge, and check both checklist and map. Test row-to-map and marker-to-row selection.
4. Check coverage with a Gen IX immunity Ability and legal planned moves. Switch to Sword/Shield to verify it still uses the original planner.
5. Examine layout at your normal window size and when resized.

Native Flet rendering and mobile interaction were not exercised. This is a planner integration patch, not a new acquisition-data audit. TM recipes and the separate Material Locator are not included. Existing reference coverage and unverified terrain requirements remain as previously curated.

## Verification
Targeted unittest suite: 51 passed, including 8 new tests and Gen VIII reference/mechanics baselines. Full pytest suite not run (pytest unavailable in this execution environment).
