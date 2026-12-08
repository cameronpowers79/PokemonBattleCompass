# Gen IX Paldea species coverage — read-only audit

Canonical reference: original 400-entry Paldea Pokédex (not DLC). Names and order cross-checked with Serebii and Tall Grass.

## Summary

- Total base Paldea roster: 400
- Reference data + family acquisition plan present: 400
- Missing one or more reference catalogs: 0
- Reference catalogs present, Journey plan absent: 0
- Learnset complete/verified: **NOT ASSESSED**. A record's existence or move count does not certify completeness.
- Galar base-stat match is only a diagnostic, not validation of Gen IX moves, abilities, or availability.
- No asset folder was supplied, so image coverage is **NOT ASSESSED**.
- Danger/traversal verification and capture-penalty UI are **NOT ASSESSED** here.

## Required mechanical form follow-ups

- Paldean Tauros: Combat, Blaze, Aqua
- Paldean Wooper: regional form
- Squawkabilly: four plumage forms
- Oinkologne: male/female
- Palafin: Zero/Hero
- Tatsugiri: other forms deliberately deferred
- Vivillon/Flabebe family: cosmetic variants deliberately deferred

Missing expected form-specific stats IDs: none

## Missing/incomplete roster entries (0)



## Methodology

Matches normalized species names to `pokemon_id` records; folds form suffixes only for coverage counting. Checks the Scarlet/Violet ability and learnset keys separately. Detects Journey acquisition family coverage through `pokemon`, `acquire_as`, and `evolution_steps` fields, including final-evolution plans and both starter lines. Allows exact-ID shared base stats but still requires Gen IX abilities, learnsets, and Journey acquisition records. Does not modify source files.

## Caveats

This is a structural audit, not independent verification of stats, learnsets, evolution conditions, or capture locations. A family plan being present does not prove every wild acquisition or game restriction is fully documented. Base Paldea roster includes both version-exclusive Pokémon and Paldean Wooper/Tauros.
