# Phase 2E follow-up: Team Editor function buttons

Extract into the Compass project root. Overwrite the three matching UI files and the Phase 2E test file, preserving directories.

- Shared Gen VIII action styles for Add Pokémon, Box / Release Pokémon, Save Team and Discard Changes, including icons, active/disabled colors and elevation. Reorder Party continues to use the already-shared button.
- Gen IX Save/Discard disabled when the draft matches saved data; update immediately on regular field and autocomplete edits, including reverting edits. Composition operations, successful save and discard rebuild the action controls using the current dirty state.
- Gen IX action row uses Gen VIII spacing, wrapping, centered alignment and inline status. No battle-score explanatory note added while Gen IX Battle Compass is still deferred.
- Gen VIII action styling remains unchanged; the common factory prevents drift.

No data/assets changed. Automated tests: 255 passed, 1094 subtests passed. Interactive Flet rendering is not verified in this environment; verify both generations visually and check Save/Discard activation and reversion in UAT.
