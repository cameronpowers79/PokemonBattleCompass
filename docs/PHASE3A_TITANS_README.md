# Phase 3A.3 — Titan opponents

Install at project root after Gym Leaders and Nemona patches. Replaces data/opponents.json; adds tests/test_gen9_titan_opponents.py and this note. Prior 314 records preserved exactly as JSON values. Total 327 records.

Source: https://bulbapedia.bulbagarden.net/wiki/Titan_Pok%C3%A9mon#Challenges (base-game challenges, accessed 2026-12-10). Moves and base stats resolved from existing Compass registries. Opponent stats are species base stats, not exact boss battle stats.

Each of six two-stage species has a separate Stage 1 and Stage 2 encounter, slot 1, with HPMultiplier 1 and 2 respectively. Great Tusk is Scarlet only; Iron Treads Violet only. Tatsugiri is a separate single-stage encounter with multiplier 1. Dondozo gains Order Up in Stage 2. All TeraType values are null because these opponents do not Terastallize. Arven's allied Pokémon and Former Titan capture encounters are not included. No assumed IVs or natures added. HPMultiplier is data-only in this patch: apply after normal opponent HP estimation during Phase 3B, not to species base HP. Stage 1 retreat at low HP, ally damage, and other battle-state mechanics are not implemented here. Tatsugiri multiplier 1 is the ordinary-HP estimate pending UAT.

Validation: python -m pytest -q: 268 passed, 1094 subtests passed. Tests cover source examples, stage naming and multipliers, version isolation, base stats, abilities, and move metadata.
