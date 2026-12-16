# Phase 3C.2 — Opponent presentation and Terastallization

Install into the project root after 3C.1, overwriting matching files. No changes to reference catalogs, saved Journey schemas, assets, or engine rules.

- Gen IX repeated Gym and Team Star locations use the original location and the `(PG)` suffix, preserving separate BattleOrder rosters. Arven's two main-story Poco Path battles remain numbered; old 3C.1 selection labels are mapped to the new labels on restore.
- The selected opponent's shared card is rendered even without a valid team recommendation in Scarlet/Violet. In that case the threat section is omitted, not populated with fabricated scores. Gen VIII empty-state behavior is unchanged.
- Active opponent and player Tera snapshots drive the single effective defensive type badge (spiky Gen IX Tera image). Type dialogs use the existing Gen IX style. Compact opponent moves use Gen IX palette and resolve deterministic dynamic typing; no arbitrary weather projection is applied to the whole moveset.
- The existing battle-scoped member selection is connected to the Terastallized checkboxes above the Full Analysis table, or beneath the no-recommendation message. Checking another member replaces the current selection; unchecking restores natural typing. Switching opponents within a battle retains the selection; changing battles clears it. Saved team data is never altered by these checkboxes.
- Pokémon artwork shares the Gen IX My Team lookup, with explicit form-specific filenames for Paldean Tauros, Oricorio, Starmobiles, Paradox Pokémon and other forms. Trainer portrait lookup checks Gen IX directories; absent portraits retain the trainer name. The Lite ZIP does not contain the actual assets, so exact file presence and rendered art require local verification.
- Recommendation and strategy presentation parity remains for 3C.3. My Journey remains deferred.

Validation: 34 targeted tests and 8 subtests passed, including 13 new presentation tests. Full regression run reached 89% without reported failure before execution timeout; not certified complete. Native Flet is not installed in the test environment. Local UAT required for actual card layout, controls, and art.
