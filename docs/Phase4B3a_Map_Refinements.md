# Phase 4B.3a — Paldea map refinements

Install over Phase 4B.3. Extract the ZIP into the project root and restart the Compass.

## Marker behavior
- Below 2× magnification, an exact shared anchor uses its leading objective's sprite and a +N tag (the number of additional unique objectives).
- At 2× or above, the group spreads into individually clickable sprites. The small gold dot identifies the shared location; the spread is visual only and does not imply separate encounter coordinates. Zooming out collapses the group again.
- Mouse-wheel and native scale gestures use the tracked zoom factor; magnification buttons, preview focus and Reset also synchronize the marker layer. No refresh is triggered by ordinary panning.
- Province-wide records use representative South, East, West or North Province points labeled approximate. Truly unknown or broad multi-site references such as unlocated watchtowers remain unmapped.
- Pokémon detail dialogs and unmapped records with a known target link to that acquired species' Serebii SV locations page (e.g. Glimmet when planning Glimmora), not a Sword/Shield page.

## Acquisition data policy (for Phase 4C)
For each intended acquisition species and version, curate at most two distinct recommended locations:
1. Earliest feasible acquisition, considering location, known traversal gates, encounter levels, and progression.
2. A known reliable fixed spawn (even if later), if distinct from the first.
3. Otherwise, the next-earliest feasible acquisition.

Store the prioritized source first and alternatives in preference order. The map takes the first mapped source and prefers an available verified fixed point for the second, falling back to the second distinct mapped source. Do not fabricate a second location or imply that unverified traversal is confirmed. Province centers are planning references, not spawn coordinates. A full catalog audit is deferred to 4C.

Two example records revised in this patch:
- Glimmora acquisition (Glimmet): East Province Area Three (23–37), then West Province Area Two (23–29), both regional cave references. The Alfornada Cavern entrance remains in the registry, but is no longer a preferred Glimmet acquisition pin. Source: https://rotomlabs.net/dex/scarlet-violet/glimmet
- Farigiraf acquisition (Girafarig): West Province Area Two (22–29); fixed level-25 spawn near Porto Marinada, both versions. The fixed icon was aligned from the user-supplied Serebii screenshot to reference pixel (272,972) on the 1960×1960 artwork. It is a specific encounter with a screenshot-estimated coordinate, not game-engine coordinates. Sources: https://rotomlabs.net/dex/scarlet-violet/girafarig and https://www.serebii.net/pokedex-sv/girafarig/locations.shtml . Traversal remains unverified for both examples.

## UAT
Preview Pawmot and Clodsire; Reset to reveal the +1 label. Zoom in by wheel or select 2×/4×; click each separate marker and zoom out. Preview Pachirisu for the approximate South Province reference; preview Gholdengo for an unmapped reference. Check Glimmora and Farigiraf, and open their Serebii links. Verify in the expanded map as well. Check that Gen VIII Journey still opens normally.

Targeted map/registry/objective/acquisition tests and affected Gen IX catalog batch tests are run; full battle regressions are not necessary for this map-only refinement. Native Windows and actual mobile touch input remain for UAT. No save-schema, battle engine, Gen VIII acquisition record, or asset changes.
