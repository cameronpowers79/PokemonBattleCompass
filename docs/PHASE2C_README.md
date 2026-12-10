# Phase 2C — Pokémon Details parity

Install by extracting into the existing Compass project root, preserving paths. This patch was built by overlaying the prior installed packages onto BattleCompassLite.zip and incorporating the user's expanded supplemental SV identity catalog. It does not replace any data files or assets.

Changes:
- Gen IX Details header: natural badges plus divider and existing spiky Tera badge on the same centered row; level below, no visible Tera label. Tera badge only shown when a valid Tera type is recorded. Natural and Tera badges open separate defensive matchup dialogs; the Tera badge describes hypothetical Terastallized typing only.
- Grouped Party/Box selector with heading guards and Gen VIII width; existing selection/editing behavior retained for Phase 2D.
- Gen IX move cards use 18px badges and shared move/type reference dialogs. Existing Gen VIII callers retain default badge palette/paths.
- Held Item card uses Gen VIII blue background, existing sprite resolver and 32x32 contain scaling for both old and new source dimensions. Existing item information popup and filtered, read-only modeled-item recommendations are available. Equip recommendations through the team editor for now. Direct equip/comparison and Journey-checklist actions are not yet ported. No Galar acquisition information is used.
- Shared coverage panel shown after Box using saved party, natural types, recorded moves and abilities. Gen IX badge art and two Gen IX unconditional type immunities (Earth Eater and Well-Baked Body) are supported without changing default Gen VIII calculations.
- Manifest includes 36 existing Gen IX badges and the 11 user-collected held-item sprite names; no image files are included. The full asset tree was unavailable, so existing manifest entries were preserved rather than regenerating from an incomplete directory.

Validation: python -m compileall -q ui engine; python -m pytest -q (235 passed, 1094 subtests). Flet and the full assets are not available in this environment; visual/interactive UAT is required. Existing Gen IX details still reflect the tracker selection and are not yet switched to the Gen VIII saved-only details workflow. Ability information parity, full item recommendation workflow, nickname toggle, Box/party workflow and ordering remain pending. New item battle effects and full transferred-species battle reference integration remain Phase 3 work. No Journey changes.

Suggested UAT: open a saved dual-type and single-type Pokémon; confirm badge grouping and level position; tap natural badges and Tera badge separately, move card and move badge separately, select dropdown headings and members, verify new and old held-item sprites occupy equal-sized slots, open item suggestions, check coverage excludes box/unsaved changes and scrolls on mobile. Verify Gen VIII unchanged. Run python -m pytest -q.
