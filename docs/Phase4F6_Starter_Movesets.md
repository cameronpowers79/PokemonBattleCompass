# Phase 4F.6 — Starter moveset verification

Install over the accepted Phase 4F.5 patch at the project root.

Scarlet/Violet starters are received at Lv. 5 with these three moves, in the
listed order:

| Starter | Move 1 | Move 2 | Move 3 | Move 4 |
| --- | --- | --- | --- | --- |
| Sprigatito | Scratch | Tail Whip | Leafage | Empty |
| Fuecoco | Tackle | Leer | Ember | Empty |
| Quaxly | Pound | Growl | Water Gun | Empty |

Sources for the actual Cabo Poco gift (rather than a theoretical learnset):
- https://www.serebii.net/scarletviolet/giftpokemon.shtml
- https://bulbapedia.bulbagarden.net/wiki/Director_Clavell#Gives_to_new_Trainers

Onboarding previously specified only the first two moves, and the shared
StarterDetails component fixed the last two slots as empty in both its summary
and its saved record. The component now reads all four slots from the
selected starter's explicit defaults. Existing generation-specific move
metadata enrichment recognizes the third move and standard 1.5x STAB.
The fourth slot remains empty. The starter's level, natural Tera Type,
ability, stat entry and other onboarding behavior are unchanged.

Existing Journeys are not migrated or silently modified. If a previously
created starter is missing its STAB move, update its actual current moves in
My Team as appropriate. Sword/Shield starter defaults are unchanged.
No level-up learnsets, reference JSON, saved schema, or battle engine changes.

Four targeted automated tests passed across 20 game/starter/save cases,
including real Flet control construction and onboarding completion,
persistence/reload, the existing STAB calculation, and the Next Milestone
readout (Lv. 7 Bite/Round/Work Up). Native Windows UAT remains pending.
