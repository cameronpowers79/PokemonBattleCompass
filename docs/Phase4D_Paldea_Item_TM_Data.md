# Phase 4D — Paldea item and TM acquisition data

## Scope

Adds 364 Scarlet/Violet catalog records and 603 source entries to the shared Journey reference, keeping all 331 original Galar records unchanged. Each SV version has 363 records (version-specific Charcadet armor). Includes all 171 base-game TMs, 171 held-item records and 22 evolution-item records (five evolution items also occur in the validated held-item list). All 176 existing SV held-item validation names have corresponding catalog entries. No DLC TMs, medicine, picnic ingredients, TM crafting recipes or material lookup are added.

- Shop markers represent the correct town/branch, with price and known Gym badge-count stock requirements. Fixed evolution pickups, rotating auctions, exchanges and special gifts are differentiated.
- TM sources prioritize early feasible acquisition using area levels and documented progress/traversal requirements, normally retaining up to two mapped alternatives. Exact field movement and elevation requirements still require playtesting. The reference data is curated, not an exhaustive atlas.
- Reward sources distinguish specific Gym/Star badge milestones from badge counts. Regional Trainer challenge victories, Pokédex milestones, auctions before the Cascarrafa badge, special auction possession and finale completion remain untracked; these are not presumed complete.
- Pickup markers use existing town/area/landmark references, not invented exact object coordinates. Five new Team Star base anchors reuse the printed pins calibrated in 4C.1. Item markers that overlap printed opponent hitboxes are displayed beside them, without changing reference coordinates.
- The temporary preview dropdown now accepts items and TMs as well as Pokémon. The item category filter, access/risk indicators, source details and clickable reference links work on both map surfaces. Previewing an item never saves a checklist goal.
- Persisted manual objectives now validate the active game's catalog; an empty SV checklist is not automatically seeded with every item in the reference. Gen VIII's legacy checklist seeding is retained using its own game catalog.
- Full Checklist/Team Planner/Move Planner integration is not part of this data batch.

## Unmapped sources and caveats

TM067/068/069 (Fire/Thunder/Ice Punch) have no documented base-game field pickup; their recipes unlock after Atticus. No crafting ingredients or costs are tracked. Lucky Egg is given before the sixth Gym, whose town depends on play order. TM171 Tera Blast is a guaranteed fifth-Gym story reward after the ensuing Nemona battle. In 4D.1 both variable-town rewards are represented by the Cabo Poco milestone anchor, explicitly not a pickup location. The later Area Zero marker for Tera Blast is omitted in favor of the earlier guaranteed reward.

Many field locations are regional approximations. Source links are included for further guidance. A source labelled as a regional item source is not an assertion that it is a guaranteed pickup. Known traversal requirements are explicit (for example Dragon Dance at Inlet Grotto needs High Jump); unknown requirements remain flagged.

## Sources

- https://www.serebii.net/scarletviolet/tm.shtml
- https://www.serebii.net/scarletviolet/items.shtml
- https://www.serebii.net/scarletviolet/leaguechallenge.shtml
- https://bulbapedia.bulbagarden.net/wiki/List_of_TMs_in_Pok%C3%A9mon_Scarlet_and_Violet
- https://bulbapedia.bulbagarden.net/wiki/Delibird_Presents
- https://bulbapedia.bulbagarden.net/wiki/Auction
- https://pokemondb.net/scarlet-violet/tms/149
- Individual pickup and reward sources in the records where available.

## UAT

1. Preview Fire Stone: three Delibird Presents towns with a three-Gym-badge shop gate; independent regional alternative.
2. Preview Loaded Dice: Levincia shop and the East Province (Area One) League challenge.
3. Preview TM021 Pounce: Cortondo, unavailable until Katy's badge is earned; check the badge popup remains separately clickable.
4. Preview TM100 Dragon Dance: Inlet Grotto's High Jump requirement; TM133 Earth Power: Asado Desert plateau with unverified approach.
5. Preview TM067 Fire Punch: unmapped recipe-unlock guidance. Preview Lucky Egg and Tera Blast: Cabo Poco milestone markers with current Gym badge count.
6. Change marker filters, expand the map, and clear previews. Switch Scarlet/Violet and confirm the proper Charcadet armor is offered.

41 targeted unittest tests passed across Phase 4D, prior readiness/acquisition/story markers and frozen Gen VIII regression snapshots. 4D.1: 23 targeted unittest tests passed, covering sprite resolution, the Cabo Poco milestone popup, item clustering and badge-count updates alongside previous readiness and story marker tests. Native Flet rendering, the full local item artwork inventory and field traversal have not been tested in this environment. No battle engine, learnset, opponent, asset or saved-Journey schema changes.

## Phase 4D.1 — milestone and sprite refinement

- All 364 SV item records include a marker asset relative to the existing asset root; TM discs use the matching move-type graphic (all 171 checked against the SV move reference).
- Ordinary item graphics follow the existing PokéSprite folder conventions. The native renderer checks that the file exists, tries alternate item folder conventions, then uses a safe fallback icon. It does not create or download images. The supplied Lite archives do not contain the item artwork tree, so local file availability cannot be verified here. If needed, check the three new evolution-related sprites at `assets/raw/pokesprite/items/evo-item/auspicious-armor.png`, `assets/raw/pokesprite/items/evo-item/malicious-armor.png`, and `assets/raw/pokesprite/items/other-item/gimmighoul-coin.png`; alternate known folders are also supported. Berries use `berry/<name>.png` or an alternate berry filename convention.
- Cabo Poco represents only variable-town badge milestones, not physical collection points. Actual shop branches retain their original map locations and specific Gym rewards remain at their respective Gyms. Badge progress is shown for all item sources with a Gym-count requirement.
- Existing item grouping uses the same +n and zoom separation as Pokémon objectives; no save schema or Gen VIII data changes.
