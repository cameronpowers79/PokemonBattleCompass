# Gen IX Paldea species coverage — read-only audit

Canonical reference: original 400-entry Paldea Pokédex (not DLC). Names and order cross-checked with Serebii and Tall Grass.

## Summary

- Total base Paldea roster: 400
- Reference data + family acquisition plan present: 311
- Missing one or more reference catalogs: 89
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

## Missing/incomplete roster entries (89)

- #241 Indeedee (stats)
- #265 Hippopotas (stats)
- #266 Hippowdon (abilities)
- #267 Sandile (stats)
- #268 Krokorok (stats)
- #269 Krookodile (stats)
- #270 Silicobra (stats)
- #271 Sandaconda (abilities)
- #272 Mudbray (stats)
- #273 Mudsdale (abilities)
- #274 Larvesta (stats)
- #275 Volcarona (stats)
- #276 Bagon (stats)
- #277 Shelgon (stats)
- #278 Salamence (stats)
- #282 Hatenna (stats)
- #283 Hattrem (stats)
- #284 Hatterene (abilities)
- #285 Impidimp (stats)
- #286 Morgrem (stats)
- #287 Grimmsnarl (abilities)
- #297 Sableye (stats)
- #298 Shuppet (stats)
- #299 Banette (stats)
- #300 Falinks (abilities)
- #301 Hawlucha (abilities)
- #302 Spiritomb (stats)
- #303 Noibat (stats)
- #304 Noivern (abilities)
- #305 Dreepy (stats)
- #306 Drakloak (stats)
- #307 Dragapult (abilities)
- #310 Rotom (abilities)
- #313 Oranguru (stats)
- #314 Passimian (abilities)
- #315 Komala (stats)
- #316 Larvitar (stats)
- #317 Pupitar (stats)
- #318 Tyranitar (stats)
- #319 Stonjourner (abilities)
- #320 Eiscue (stats)
- #321 Pincurchin (abilities)
- #322 Sandygast (stats)
- #323 Palossand (stats)
- #324 Slowpoke (stats)
- #325 Slowbro (stats)
- #326 Slowking (stats)
- #327 Shellos (stats)
- #328 Gastrodon (abilities)
- #329 Shellder (stats)
- #330 Cloyster (abilities)
- #331 Qwilfish (abilities)
- #332 Luvdisc (stats)
- #333 Finneon (stats)
- #334 Lumineon (stats)
- #335 Bruxish (stats)
- #336 Alomomola (stats)
- #337 Skrelp (stats)
- #338 Dragalge (stats)
- #339 Clauncher (stats)
- #340 Clawitzer (stats)
- #341 Tynamo (stats)
- #342 Eelektrik (stats)
- #343 Eelektross (stats)
- #344 Mareanie (stats)
- #345 Toxapex (abilities)
- #347 Dratini (stats)
- #348 Dragonair (stats)
- #349 Dragonite (stats)
- #350 Snom (stats)
- #351 Frosmoth (abilities)
- #352 Snover (stats)
- #353 Abomasnow (abilities)
- #354 Delibird (abilities)
- #355 Cubchoo (stats)
- #356 Beartic (abilities)
- #357 Snorunt (stats)
- #358 Glalie (abilities)
- #359 Froslass (abilities)
- #360 Cryogonal (stats)
- #363 Bergmite (stats)
- #364 Avalugg (abilities)
- #365 Rufflet (stats)
- #366 Braviary (abilities)
- #367 Pawniard (stats)
- #368 Bisharp (abilities)
- #370 Deino (stats)
- #371 Zweilous (stats)
- #372 Hydreigon (abilities)

## Methodology

Matches normalized species names to `pokemon_id` records; folds form suffixes only for coverage counting. Checks the Scarlet/Violet ability and learnset keys separately. Detects Journey acquisition family coverage through `pokemon`, `acquire_as`, and `evolution_steps` fields, including final-evolution plans and both starter lines. Allows exact-ID shared base stats but still requires Gen IX abilities, learnsets, and Journey acquisition records. Does not modify source files.

## Caveats

This is a structural audit, not independent verification of stats, learnsets, evolution conditions, or capture locations. A family plan being present does not prove every wild acquisition or game restriction is fully documented. Base Paldea roster includes both version-exclusive Pokémon and Paldean Wooper/Tauros.
