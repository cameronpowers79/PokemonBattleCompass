# Phase 3B.6 — Dynamic move typing and bounded Gen IX mechanics

Install by extracting the ZIP into the project root, overwriting matching files.
Baseline: `BattleCompassLite(3).zip` plus the installed 3B.5a multistrike patch.
The source tree was verified against both archives before packaging. No saved
Journey schema, raw shared move catalog, opponent records, assets or learnsets
are changed. All newly added battle behavior is SV-specific.

## Implemented

- Raging Bull: the Paldea Combat, Blaze and Aqua breed labels resolve to
  Fighting, Fire and Water respectively; Kantonian Tauros uses Normal.
  Terastallization does not change the breed-based type. Screen Control
  recognizes Raging Bull as a screen-breaking attack in both incoming-score
  and HP-damage projections, using the same approach as Brick Break.
- Revelation Dance: primary natural type, or the active Tera Type if
  Terastallized; no assumed activation from merely having a Tera Type saved.
  Resolution is reversible and does not mutate the source record. It cannot
  be converted by Galvanize.
- Both dynamic types feed My Team's move cards/dialogs, current team coverage,
  and held-item recommendations in the natural state. Battle scoring uses
  active battle snapshots or explicit context. Stored opponent move types
  are not treated as immutable overrides for these moves.
- Collision Course and Electro Drift: apply 5461/4096 (~1.3333) power modifier
  on super-effective hits, before damage flooring, in both Move Score and HP
  damage estimates. The defender's active Tera Type determines eligibility;
  immunity and resistance abilities are still resolved separately. The
  ordinary type effectiveness badge remains the type-chart multiplier.
- Double Shock: initial use requires active Electric typing; Electric Tera
  permits use, other Tera types do not. No loss-of-type state is persisted.
- Fillet Away is excluded from automatic Setup Offense projections, as is
  already done for HP-cost Belly Drum. This is a conservative scope decision:
  no safe HP-payment model or continuation simulation exists yet.
- Notes flag unsupported state effects for Rage Fist, Last Respects, Ruination,
  Comeuppance, Glaive Rush, Double Shock, Flower Trick, Gigaton Hammer, Fillet
  Away, Shed Tail and Salt Cure, including equipped alternatives when supplied.
  Selected super-effective Collision Course/Electro Drift receive a bonus note.
- SV reference descriptions clarify implemented rules, and correct Last
  Respects' theoretical cap (5050 after 100 allied fainting events, including
  repeated faints after revival). Initial 50 BP is still used in forecasts.

## Boundaries and remaining audit items

No live turn tracking, terrain state, prior damage, current HP, faint count,
critical-hit damage, residual damage or doubles state is introduced. Ruination
and Comeuppance still lack modeled HP estimates. Their zero scores must not be
interpreted as immunity; a caveat is provided, but the general legacy zero-score
matchup classification is not redesigned here. These moves do not occur in the
current opponent catalog. Rage Fist and Last Respects use initial power only;
this can underestimate later threats. Double Shock does not update typing after
use. Fillet Away remains a valid move and retains its reference stage data; only
automatic setup projection is excluded. Other post-hit effects, such as Torch
Song's boost, Armor Cannon's drops and Glaive Rush's vulnerability, are not
simulated in subsequent turns. Existing Tera Blast, weather and multistrike
mechanics are preserved. Planner potential-moveset search, other legacy
conditional move types and strategy-specific follow-up sequencing are not
expanded in this batch. No new DLC content or ability state is added.

## Verification

`python -m pytest -q`: 464 passed, 1102 subtests passed, no failures (20.15 s).
15 new test cases: breed and form coverage, reversible Tera resolution,
legacy generation isolation, power bonus and damage bands, active defender
Tera typing, Double Shock eligibility, real opponent records, screen breaking,
current-team coverage, item recommendations and battle notes. Native Flet
rendering and complete strategy UAT remain untested.

Mechanics references:
- https://bulbapedia.bulbagarden.net/wiki/Raging_Bull
- https://bulbapedia.bulbagarden.net/wiki/Revelation_Dance
- https://bulbapedia.bulbagarden.net/wiki/Collision_Course
- https://bulbapedia.bulbagarden.net/wiki/Damage_formula
- https://bulbapedia.bulbagarden.net/wiki/Double_Shock
- https://bulbapedia.bulbagarden.net/wiki/Last_Respects
