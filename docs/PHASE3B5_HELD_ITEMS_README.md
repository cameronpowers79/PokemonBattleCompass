# Phase 3B.5 — Gen IX held items

Install into the project root after Phase 3B.4. Based on the verified working
snapshot from `BattleCompassLite(2).zip` plus installed 3B.3b, 3B.3c, 3B.3d,
and 3B.4 patches. No saved data migration or importer rerun is required.

## Mechanics

- Punching Glove: 1.1 base-power multiplier on punching moves, applied with
  the existing power modifiers before the 60 BP Tera floor. It stacks with
  Iron Fist (1.2 × 1.1 = 1.32). Moves resolved for battle are temporary copies
  and lose the contact property; the shared reference is not rewritten.
  Contact-sensitive damage, ability/item warnings, and contact-punishment
  strategies use the resolved contact flag. Tough Claws no longer applies to
  those punches. The displayed item bonus is based on the actual score with
  versus without the glove, so contact benefits and the Tera floor are not
  double-counted. Sucker Punch and Double Shock are not SV punching moves.
- The Gen IX punching family extends the pre-existing Iron Fist list with
  Ice Hammer, Wicked Blow, Surging Strikes, Headlong Rush, Jet Punch, Rage Fist.
  The Gen VIII classifier is deliberately unchanged.
- Loaded Dice: ordinary 2–5-hit attacks use the agreed representative 4.5 hits
  instead of 3, without changing per-hit power. This is a simplified average,
  not a guaranteed result or complete hit probability distribution (the true
  no-item average in modern games is 3.1 conditional on the move connecting).
  The same modeled hit count is used in Move Score and estimated damage
  ranges. Fixed-hit attacks are not boosted. Triple Axel, Triple Kick, and
  Population Bomb have special in-game accuracy/hit-count interactions with
  Dice; they are described, not calculated. Beat Up's party-dependent hits
  remain outside scope. Existing fixed-hit metadata is not audited here.
- Skill Link: deterministic 5-hit calculation on the ordinary 2–5-hit family
  in SV; Dice adds no benefit. Arven's actual Cloyster encounter exercises
  this interaction. Gen VIII hit estimation is unchanged.
- Gen IX move overrides supply Hits=3 and MinHits=2/MaxHits=5 for the 15
  ordinary variable-hit moves in the shared catalog. Thirteen previously
  stored Hits=1; two already stored Hits=3. References remain unavailable
  for acquisition wherever the existing learnability policy excludes them.
  The popup explains the range and modeling convention, not a guaranteed
  three-hit result.
- My Team item recommendations use these same move families and do not
  suggest Dice for Skill Link. Punching Glove guidance identifies the Tough
  Claws trade-off. Strategy-selected move score popups use the same attribution
  helpers as direct matchup scoring. Both items are loaded by AppState only
  for Scarlet/Violet via `data/item_reference_additions_sv.json`. Model count:
  36 for SV, 39 for SwSh (both include the None placeholder).
- Other new held items remain validation-only. Eviolite and established item
  behavior are unchanged. No terrain, activation history, contact-trigger
  damage sequence, item loss, critical hit or additional live state is tracked.

## Sources

- https://bulbapedia.bulbagarden.net/wiki/Punching_Glove
- https://bulbapedia.bulbagarden.net/wiki/Punching_move
- https://bulbapedia.bulbagarden.net/wiki/Iron_Fist_(Ability)
- https://bulbapedia.bulbagarden.net/wiki/Loaded_Dice
- https://bulbapedia.bulbagarden.net/wiki/Multistrike_move
- https://bulbapedia.bulbagarden.net/wiki/Double_Shock_(move)
  (later Pokémon Champions classification is not applied to Scarlet/Violet)

## Validation

`python -m pytest -q` covers ordinary and boss battle regressions, Gen VIII
isolation, game-specific references and startup, power/hit calculations,
item guidance, contact punishment, Tera floor, and score attribution.
Native Flet rendering and live gameplay remain for local UAT; Gen IX Battle
Compass is still behind its Coming Soon screen. No assets, shared item/move
catalogs, opponent records, or saved Journey schemas are modified.
