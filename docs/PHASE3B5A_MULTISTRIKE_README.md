# Phase 3B.5a — Cross-generation multistrike audit

Install by extracting this archive into the project root, overwriting the
matching files. Baseline: user-provided `BattleCompassLite(3).zip`, including
installed Phase 3B.5. No saved Journey migration, asset changes, opponent edits,
learnset import, or new move availability changes are required.

## Catalog audit

All 15 ordinary 2–5-strike move names already in the shared registry now have
Hits=3, using the previously agreed representative hit count (actual modern
conditional mean 3.1). Thirteen of these previously had Hits=1 in Galar:
Arm Thrust, Barrage, Bone Rush, Comet Punch, Double Slap, Fury Swipes, Icicle
Spear, Pin Missile, Rock Blast, Scale Shot, Spike Cannon, Tail Slap, Water
Shuriken. Bullet Seed and Fury Attack already had Hits=3.

Fixed strikes: Bonemerang, Double Iron Bash, Dual Chop, Dual Wingbeat now have
Hits=2. Surging Strikes now has Hits=3. Double Hit, Double Kick, Dragon Darts,
Gear Grind, Twin Beam, Twineedle and Triple Dive already had the right counts.
Dragon Darts uses both hits against one target (singles scope). Tachyon Cutter
is a DLC move not present in this base-game registry; it was not added. Existing
availability and learnset policies are unchanged, including unavailable legacy
moves. The audit covers the multistrike family, not a global catalog re-audit.

The raw move registry retains its uniform schema. For special accuracy-dependent
moves, Hits records their maximum strike count; actual calculations use a
separate strike sequence. Reference projections for all four games add MinHits
and MaxHits where applicable, without mutating raw records. Redundant SV-only
variable strike overrides are removed. Individual hit power is unchanged.

## Engine behavior

- Ordinary 2–5 strikes: use 3 without modifiers, 5 with Skill Link in either
  generation, or 4.5 with a modeled Loaded Dice in SV only. Skill Link takes
  precedence over Dice. Fixed counts are not boosted by either.
- Triple Kick / Triple Axel: per-hit power factors 1, 2, 3, conditional on the
  first hit connecting. At 90% accuracy, probabilities of reaching each hit
  are 1, 0.9, 0.81, giving a modeled total power of 52.3 or 104.6 respectively.
  Skill Link and No Guard (on either side for No Guard) remove continuation
  checks, giving 60 or 120. Damage bands sum weighted per-hit damage after
  per-hit rounding; these bands are not the minimum/maximum of all possible
  accuracy and hit-count outcomes.
- Population Bomb: ten possible equal-power strikes; conditional expected hit
  count sum(0.9**i for i in range(10)) = 6.513215599 (about 130.26 total BP).
  Skill Link/No Guard yield 10. No initial-miss probability is multiplied into
  Move Score, consistent with the app's existing conditional damage estimates.
- Technician: tested using per-hit BP, including the escalating strike family
  whose individual strike powers are all <=60. Tera floor excludes multistrike
  moves. Explicit Max Move records retain their separate one-hit calculations;
  no player-side dynamic Max Move conversion was added.
- Notes and move information dialogs distinguish variable, fixed and
  accuracy-dependent counts; Galar dialogs do not mention Loaded Dice.
  Incoming and outgoing damage notes identify average-hit estimates and Skill
  Link. Held-item recommendations continue using the shared ordinary 2–5-hit
  classifier; Phase 3B.5 item attribution is covered by regression tests.

## Deliberate limitations

Beat Up requires the eligible party members and their species base Attack;
its party-dependent power remains unmodeled. As agreed in 3B.5, Loaded Dice's
special interactions with Triple Kick, Triple Axel and Population Bomb are
still documented rather than scored; the ordinary 2–5 interaction is fully
modeled. Surging Strikes is corrected to three hits and its guaranteed critical
hits are documented, but general critical-hit damage remains outside the base
Move Score/damage model. No live accuracy/evasion stage tracking, per-strike
contact effects, Focus Sash/Sturdy resolution, Substitute or other sequential
battle-state simulation was added. The existing Galar opponent Max Move
power records are used as-is. Native Flet rendering and live gameplay remain
for local UAT; Gen IX Battle Compass remains gated by the app shell.

## Sources

- https://bulbapedia.bulbagarden.net/wiki/Multistrike_move
- https://bulbapedia.bulbagarden.net/wiki/Skill_Link
- https://bulbapedia.bulbagarden.net/wiki/Triple_Axel_(move)
- https://bulbapedia.bulbagarden.net/wiki/Population_Bomb_(move)
- https://bulbapedia.bulbagarden.net/wiki/Triple_Dive_(move)
- https://bulbapedia.bulbagarden.net/wiki/Gear_Grind_(move)
- https://bulbapedia.bulbagarden.net/wiki/Bone_Rush_(move)

Individual move pages used to avoid applying later-game power changes to
Sword/Shield or Scarlet/Violet. No BP values were changed by this patch.

## Verification

`PYTHONPATH=. python -m pytest tests -q`: 449 passed, 1102 subtests passed,
0 failures. 28 additional test cases, plus two intentional updates to previous
reference assertions to reflect the cross-generation corrections. The original
raw-schema uniformity test remains unchanged. Tests cover all four game
reference loads, all ordinary and fixed multistrike records, Skill Link,
Technician, Loaded Dice generation isolation, escalating per-hit power and
rounding, No Guard, Tera floor, Max Moves, actual Raihan and Bea opponents,
reference immutability and existing Phase 3B.5 held-item regressions.
