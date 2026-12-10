# Phase 3A.7 — Academy Ace Tournament

Append 86 opponent records for 13 trainers, 17 starter-specific team configurations (six slots each), to the 432 existing records. All existing records are unchanged. All records use `Battle: Academy Ace Tournament` and `Game: Scarlet and Violet`; BattleOrder increments per trainer, not tournament round. Initial bracket: Arven, Jacq, Dendra, Geeta. Repeat brackets share these same teams; no duplicate records needed. DLC-triggered team/level changes excluded.

Sources:
- https://bulbapedia.bulbagarden.net/wiki/Academy_Ace_Tournament (base-game teams, bracket rules)
- https://www.serebii.net/scarletviolet/academyacetournament.shtml (original opponent rosters, including pre-DLC Nemona; cross-check of moves and levels)
- https://bulbapedia.bulbagarden.net/wiki/Tyme (both Lycanroc have Keen Eye, preferred over Serebii's conflicting Vital Spirit for the second)
- https://bulbapedia.bulbagarden.net/wiki/Lycanroc (Midnight Form base stats)

Clavell's three variants use levels 65/66 as on Bulbapedia; Serebii lists 60/61 for one variant, inconsistent with the other two. Existing story records for returning trainers were reused where tournament teams match, with tournament levels. Dendra's Raging Bull uses Fire/Water depending on Tauros breed. Geeta's Tera Blast retains Rock type. Tyme's second Lycanroc uses Midnight Form base stats directly in opponent data, with label `Lycanroc (Midnight)`; shared player species registry currently lacks that form-specific entry. Future UI asset mapping and dynamic move-type mechanics are deferred. No engine or registry changes.

Validation: 86 new records, 344 populated move slots; 280 tests and 1,094 subtests pass. Tests validate data integrity rather than independently certifying every source transcription or live battle behavior.
