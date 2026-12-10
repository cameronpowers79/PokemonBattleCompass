# Phase 3A.5 — Pokémon League opponents

Append 26 records to the 369-record Team Star baseline (395 total). All previous records are unchanged. Extract into the project root. Data-only update; no engine/UI changes.

Sources (Champion Assessment sections):
- https://bulbapedia.bulbagarden.net/wiki/Rika
- https://bulbapedia.bulbagarden.net/wiki/Poppy
- https://bulbapedia.bulbagarden.net/wiki/Larry
- https://bulbapedia.bulbagarden.net/wiki/Hassel
- https://bulbapedia.bulbagarden.net/wiki/Geeta

All encounters use Battle = Pokémon League; BattleOrder = 1 except Larry = 3 to preserve his existing two Gym encounter order values. Natural types and species base stats retained. Ace TeraType set, other slots null. All abilities are trainer-specific. Baxcalibur has three moves. No held items are listed for these teams.

Oricorio (Pom-Pom) uses Electric/Flying typing and shares the Oricorio species base stats; Revelation Dance is explicitly Electric. Glimmora's Tera Blast is recorded as Rock for the documented Terastallized encounter. Both are exceptions to generic move registry typing. Phase 3B must handle dynamic move types and ensure no stale type override if evaluating an untransformed ace. Oricorio form-specific asset mapping is deferred to UI integration; user reports Starmobile textures use [squadname]_starmobile-texture.png, also deferred to UI mapping. Geeta and Hassel's Academy Ace Tournament teams are deferred to the tournament batch; DLC encounters excluded. 

Validation: 274 tests and 1094 subtests passed; 103 populated move slots; ability and base-stat reference checks; game filtering; roster and Tera checks. Live battle behavior not tested.
