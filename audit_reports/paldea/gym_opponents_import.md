# Phase 3A — Paldea Gym Leader opponent import

Source: Bulbapedia individual trainer pages, Gym battle and Rematch sections, accessed 2026-12-10:

- https://bulbapedia.bulbagarden.net/wiki/Katy
- https://bulbapedia.bulbagarden.net/wiki/Brassius
- https://bulbapedia.bulbagarden.net/wiki/Iono
- https://bulbapedia.bulbagarden.net/wiki/Kofu
- https://bulbapedia.bulbagarden.net/wiki/Larry
- https://bulbapedia.bulbagarden.net/wiki/Ryme
- https://bulbapedia.bulbagarden.net/wiki/Tulip
- https://bulbapedia.bulbagarden.net/wiki/Grusha

68 new rows, 16 encounters, 234 populated move slots. Existing 214 Galar records preserved as JSON objects. Battle uses location, BattleOrder 1 initial/2 rematch within the gym location. Slot is source roster order, not a guaranteed in-battle send-out sequence. TeraType is null except on each ace, with natural types preserved. Game is Scarlet and Violet. Larry's League battle is deferred to the League import; use Battle plus BattleOrder to distinguish encounters. No DLC League Club battles imported.

Base stats resolved from the project's merged SV/shared catalog; moves resolved from its move registry and power/accuracy cross-checked with bundled PokéAPI CSV. Trainer abilities cross-checked against the SV registry. Female Oinkologne uses female stats, labeled Oinkologne (Female) to preserve identity without adding fields. Toxtricity form not explicit in retrieved game text; unqualified label used, with shared form stats. Iono's rematch Electrode uses current patched Magnet Rise rather than pre-Teal Mask Sucker Punch; no DLC access required for this base-game encounter. Ursaring's Fury Cutter and Crabominable's Crabhammer (both encounters) intentionally retained as trainer-specific moves despite absence from player learnsets. Ryme's initial and rematch are double battles; audience effects and double-battle mechanics not implemented here. No opponent IV/EV/nature/held item changes; schema and base-stat convention retained. All listed held items are None.

Shared game filtering updated to recognize Scarlet and Violet while preserving legacy Galar filtering. No UI or Tera activation changes.

Installation: extract into project root, overwrite data/opponents.json and engine/game_support.py; add tests and this report. Run python -m pytest -q. Local results: 262 tests and 1094 subtests passed. No interactive UI testing.
