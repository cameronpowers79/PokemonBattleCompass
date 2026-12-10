# Phase 3A.2 — Nemona story encounters

Extract into the project root after installing Phase 3A.1 Gym Leaders. Replaces data/opponents.json and adds one regression test. No engine/UI changes.

Source: https://bulbapedia.bulbagarden.net/wiki/Nemona (First through Sixth battle sections, accessed 2026-12-10). Move properties and species base stats are drawn from the existing Compass registries; abilities and actual move lists from the trainer tables. Shared roster slots stored once; changing starter slot tagged PlayerStarter (the player's starter). Natural types remain intact; TeraType is set only for the scripted Terastallization target. Lycanroc uses Midday form stats (Sand Rush). Gym-count labels Third Gym, Fifth Gym, Seventh Gym indicate progression milestones, not fixed gym locations.

Six story encounters, 32 stored rows (14 shared + 18 starter-specific), 18 selectable roster variants, 113 populated move slots. Academy Ace Tournament deferred to tournament batch; allied Area Zero teams and DLC battles excluded. Existing opponent rows preserved by value. Battle runtime and selection UI integration are still pending.

Test: python -m pytest -q — 265 passed, 1094 subtests passed locally.
