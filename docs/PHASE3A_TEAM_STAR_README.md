# Phase 3A.4 — Team Star opponents

Extract into the project root, replacing matching files. Requires the preceding Titan batch. Appends 42 records (17 initial, 25 rematch) to the 327 existing records; total 369. Existing records are preserved.

Sources (initial and rematch rosters, moves, abilities and levels):
- https://bulbapedia.bulbagarden.net/wiki/Giacomo
- https://bulbapedia.bulbagarden.net/wiki/Mela
- https://bulbapedia.bulbagarden.net/wiki/Atticus
- https://bulbapedia.bulbagarden.net/wiki/Ortega
- https://bulbapedia.bulbagarden.net/wiki/Eri
- https://bulbapedia.bulbagarden.net/wiki/Starmobile (fixed stats and immunities)

Battle is the squad base name; BattleOrder 1 initial, 2 rematch. All are shared Scarlet and Violet, TeraType null. Ordinary opponents use species base stats; five named Starmobiles instead use exact documented battle stats and optional FixedStats=true, StatusImmune=true. Neither flag is consumed by the engine yet. Phase 3B must bypass stat estimation for fixed stats and prevent incompatible status strategies. Status immunity does not imply immunity to stat stage changes. Other special mechanics (unlimited PP, type-change immunity, Transform/Imposter, Destiny Bond and Explosion exceptions) are documented here but not implemented. Starmobile sprite mapping and UI integration are deferred. Star Barrage auto-battles and subordinate trainers are outside this boss batch. Move metadata uses the existing registry (159 populated move slots). No engine, UI or registry files modified.

Validation: 271 tests and 1094 subtests passed. Tests cover roster counts, game filtering, fixed stats, status flags and registry consistency, not live behavior.
