# Phase 3B.3b — Status and priority protection

Install into the project root over the verified Phase 3B.3a + generation-reference recovery baseline (BattleCompassLite(2).zip). No data migration or importer rerun is required.

- `engine/status_protection.py`: SV-only targeted status eligibility, major status immunities, intrinsic Starmobile status protection, priority protection, ability bypass and Mycelium Might status order. Hazards/contact effects are distinct from targeted status moves. Comatose cannot be bypassed. Terrain/full-HP-dependent priority is not newly simulated; Grassy Glide is treated as ordinary priority without terrain.
- `engine/mechanics.py`: integrate priority immunity into shared defensive Ability rule evaluation, preserving legacy Galar behavior.
- `engine/calculations.py`: status-aware burn-risk penalty, status opportunity eligibility, deterministic Comatose Hex/Wake-Up Slap bonus, Grassy Glide priority under untracked terrain. Score, damage range and effectiveness share priority immunity.
- `engine/strategy_capabilities.py`: poison source/hazard/contact eligibility, blocked attrition tools and conditional payoff protection. Toxic Spikes remain a potential strategy against later eligible opponents, not the current immune opponent. Starmobile immunity is not stat-stage immunity.
- `ui/viewmodels/battle_compass_vm.py`: live status-control eligibility, Nuzzle included in SV, Mycelium Might same-bracket last-action considerations in status/screen/setup planning, Leech Seed/Strength Sap counterattack support checks.
- `engine/notes.py`: blocked effects explained without describing move-specific immunity as immunity to the entire type. No false team-status opportunity notes when all modeled sources are blocked.

Sources: https://bulbapedia.bulbagarden.net/wiki/Armor_Tail_(Ability), https://bulbapedia.bulbagarden.net/wiki/Good_as_Gold_(Ability), https://bulbapedia.bulbagarden.net/wiki/Mycelium_Might_(Ability), https://bulbapedia.bulbagarden.net/wiki/Comatose_(Ability), https://bulbapedia.bulbagarden.net/wiki/Starmobile, https://bulbapedia.bulbagarden.net/wiki/Salt_Cure_(move).

Scope: single-opponent forecasts, not a comprehensive status simulator. No actual status, terrain, current HP, residual damage, or hazard history inferred. Status applicability checks concern known modeled moves and effects. Full strategy-by-strategy UAT and the integrated ability audit are pending. Gen VIII behavior remains unchanged. Guard Dog, Toxic Debris, Toxic Chain and conditional guidance are deferred to 3B.3c; weather effects to 3B.4. Native Flet runtime unavailable in test environment; startup tests use simulated storage and actual catalogs.

Validation: 351 tests, 1102 subtests, zero failures on user's fresh snapshot, including 15 new targeted tests and existing application initialization tests for all four games.
