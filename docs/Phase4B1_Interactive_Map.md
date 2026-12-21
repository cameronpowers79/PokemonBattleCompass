# Phase 4B.1 · Interactive Paldea map

Install over Phase 4A.3 by extracting the patch into the project root and restarting Compass. Keep the original square PNG at `assets/paldea_map_base.png`. The patch does not supply or replace any artwork.

In Scarlet or Violet My Journey, scroll below the badge tracker. The map opens at its full extent. Use the mouse wheel over the map to zoom, and drag to pan when zoomed in. The 2×, 4× and 6× controls jump to the corresponding magnification, centered on the selected landmark or the map center. Reset clears the landmark and returns to the full map. The expand icon opens a larger viewer; closing it leaves the embedded map unchanged. The expanded viewer starts centered on the selected landmark, or shows the full map if none is selected.

The four temporary Locate buttons test the shared map/marker coordinate system. Each selects a ring and zooms to its labeled location. They are not acquisition records. Coordinates are normalized against the supplied 1960×1960 square reference image, so the artwork and markers scale together at different viewport sizes. Wheel and drag gestures are handled by the Flet viewer. No Journey fields or reference catalogs have changed.

## UAT

1. Open My Journey in Violet or Scarlet and confirm the full image and badge tracker render.
2. Select each of Casseroya Lake, Cascarrafa, Levincia and Mesagoza. Confirm the ring surrounds the corresponding label.
3. Zoom with the wheel, drag the map, and try the three magnification buttons. Confirm the ring remains on the label. Reset to the full extent.
4. Select a landmark, expand the map, pan in the expanded view, then close it. Confirm the embedded view remains where you left it.
5. Switch to a Sword or Shield Journey. Confirm its existing map is unchanged.

The supplied reference artwork was exercised in a Flet web viewer during development. Native Windows rendering with the installed PNG remains for UAT. Targeted automated checks cover coordinate alignment, viewport callbacks, independent expanded views, badge progress and game identity. Geographic registry data, real objective markers, danger and traversal indicators are subsequent work.

## Phase 4B.1a · Wheel scroll focus

The embedded Paldea map now remembers the outer Journey offset when the pointer enters the image. A wheel event still zooms the native viewer, and Compass immediately restores the enclosing scroll viewport to its captured offset. Moving the pointer outside the map returns wheel scrolling to the ordinary Journey page. The toolbar, expanded map dialog, and Galar views are unchanged.

Flet 0.86.5 does not expose pointer-signal cancellation for this nested viewer; this implementation restores the position after the native event. Very brief movement remains possible, particularly with large wheel deltas or a slow connection. The expanded map already isolates wheel zoom completely from the background page.

UAT: position the map partway down the page. Move the pointer over the image and roll the wheel in both directions, including near its top edge. Verify the map zooms and the Journey offset returns to the same point. Move the pointer into the margins and confirm normal scrolling. Check the expanded map and switch back to a Sword/Shield Journey.
