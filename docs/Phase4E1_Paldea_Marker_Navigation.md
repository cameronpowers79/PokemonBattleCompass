# Phase 4E.1 — Paldea marker navigation parity

Extract over the installed Phase 4E project. First selection from Current Objectives, Journey Checklist or Team Planner highlights and pulses the selected map marker. A second selection scrolls the outer page to the map and restarts the pulse. It does not change map zoom, pan or marker filter. A selected marker hidden by the active filter remains hidden; an unmapped objective cannot pulse. Grouped markers pulse as a group until zoomed in, when only the selected marker pulses. Marker rendering returns to normal size after the pulse; the selection ring remains.

No changes to Gen VIII, saved Journeys or acquisition data. The embedded map no longer auto-zooms to a selection on its first layout, and retains its zoom level on subsequent resizes. Expanded map behavior is unchanged.

Targeted tests: 34 passed, including 3 new tests for objective clicks, unchanged filter and camera, and group/split pulses. Native desktop animation still needs UAT.
