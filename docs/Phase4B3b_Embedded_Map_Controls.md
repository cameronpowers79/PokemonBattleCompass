# Phase 4B.3b — Embedded Paldea map controls

Install over 4B.3a. Extract into the project root.

- Embedded map: Show markers above the map; floating top-left 1×–6× zoom slider in quarter-step increments. Zoom is applied on release to avoid repeated camera updates. Like the previous zoom buttons, magnification centers on the selected marker or the map center; Reset returns to the full map. The slider follows preview focus, reset and resize.
- The embedded viewer's native gesture scaling is disabled (Flet does not distinguish wheel scaling from pinch scaling through its scale_enabled property). Wheel scrolling over the map now scrolls the Journey page, with no scroll-position restoration; dragging still pans the map. Use the slider to zoom.
- Expanded map unchanged: 2×/4×/6× buttons, Reset, mouse wheel/pinch zoom, drag to pan, marker filter below the map.
- Marker split/collapse continues at 2×.
- Team Planner requirement for the later Journey integration: retain the Gen VIII placement and behavior of the Serebii location link, pointing to the acquired species and the active game's Pokédex pages. Existing map popup links are retained, not a substitute for the Team Planner link. The Material Locator is Gen IX-specific.
- No acquisition data, assets, battle logic, saved Journey schema or Gen VIII UI changes.

UAT: scroll over the embedded map with content above/below it; the page should scroll, but the map magnification should stay fixed. Move the slider to a higher value, pan, and Reset. Preview a Pokémon to confirm automatic 4× focus and slider sync. Expand and verify the old controls still operate.

Verification: targeted standalone control/zoom/marker contract checks, syntax compilation and Flet browser interaction checks. The local executor no longer has pytest installed, so the updated pytest files are supplied but were not run under pytest in this batch. Native Windows and mobile gesture rendering remain for UAT.
