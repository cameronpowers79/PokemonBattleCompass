# Phase 3B.3d — Integrated ability audit

Baseline: user-confirmed 3B.3b installation (BattleCompassLite(2).zip plus 3B.3b and 3B.3c patches), existing 366 tests / 1,102 subtests passed. Changes are limited to the following Gen IX eligibility and guidance fixes:

- Status protection distinguishes known self/side-targeted setup, recovery and protection from opponent-targeted effects. Good as Gold, opposing priority protection and Dark/Prankster do not block these self/side actions. Known sound status moves respect Soundproof and applicable bypass; the shared registry does not supply exhaustive move-target metadata. Explicit non-targeted contact/hazard effect checks retain their existing immunity logic.
- Defensive Attrition's contact-punishment plan uses the same SV poison eligibility check as the poison strategy, preventing Baneful Bunker → Venoshock projections against inherent Starmobile immunity. Poison Attrition's protection score and prose no longer award contact-poison credit when that effect is blocked; ordinary protection remains available. Gen VIII branches are unchanged.
- Combined regressions cover Galvanize, Tera typing, priority guards, Mold Breaker, Sword of Ruin and Purifying Salt interaction, and snapshot immutability. Existing tests cover other direct abilities, conditional guidance, strategy entry paths, reference loading and application initialization. No new live battle-state assumptions.

Mechanic references: https://bulbapedia.bulbagarden.net/wiki/Good_as_Gold ; https://bulbapedia.bulbagarden.net/wiki/Soundproof ; https://bulbapedia.bulbagarden.net/wiki/Baneful_Bunker .

Validation: python -m pytest -q — 374 passed, 1,102 subtests passed (17.80s). Eight added test cases. No catalogs, assets, saved schemas or visual UI files modified. This is a bounded audit of modeled mechanics, not exhaustive simulation of every ability/move pairing. Native Flet launch and live strategy UAT remain user-side. Weather-dependent abilities are scheduled for 3B.4, and other dynamic move/item mechanics for 3B.5–6.

Install by extracting at project root over 3B.3c.
