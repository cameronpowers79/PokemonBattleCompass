# Phase 4F.2 — Paldea map interaction refinements

Install over Phase 4F.1a by extracting the patch into the Compass project root.

## Changes
- Preserve native viewer transform (zoom and pan) across story, objective,
  unmapped-location and expanded-map dialogs. Save before selection patches,
  restore after opening and at dismissal. Snapshot operations have bounded
  timeouts; a missing client response does not prevent the popup.
- Keep the existing viewer identity and avoid implicit page-wide patches
  after camera restoration. Suppress automatic recentering for transient
  size changes while a dialog is open. New camera actions invalidate stale
  snapshots. Embedded and expanded cameras remain independent.
- Fit individual Gym, Titan, Star and objective dialogs to content, with
  overflow scrolling handled by the dialog. The combined League retains
  its previous bounded scrollable layout.
- Add Current Objectives Only to both marker filters. Reuse exactly the
  priorities displayed by the Current Objectives card (up to six);
  display their mapped sources, including alternate locations, and exclude
  temporary previews. Recompute automatically when the card changes.
  Printed story hotspots remain accessible under all filters.
- Preserve the Phase 4F.1a frozen marker fix, zoom coalescing and marker
  pulse optimization. No changes to encounter/item data, artwork, saves,
  battle engine or Gen VIII presentation.

## Verification
Targeted Python unittest suite: 35 tests, including six new tests.
Covers actual planner priority refresh and item completion, both map
surfaces, mocked native matrix preservation, dialog sizing, snapshot timeout,
and mounted Flet MessagePack patch/dismissal lifecycle. Native Windows
visual behavior and animation still require user acceptance testing.

## Suggested UAT
1. Zoom to 3.25×, pan away from center, click an item or opponent, close
   using Close or outside the popup. Camera and slider should agree throughout.
2. Repeat in the expanded map, then close it and confirm the embedded
   camera is unchanged. Compare individual popups to the League popup.
3. Select Current Objectives Only; confirm only priorities listed on the
   Current Objectives card have dynamic markers, including alternate sources.
   Obtain a listed item and confirm the next priority appears in the filter.
4. Check marker pulsing and repeated inputs still behave as in 4F.1a.
