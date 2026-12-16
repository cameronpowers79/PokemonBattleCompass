# Phase 3C.3b — Battle refresh reference performance

Baseline: BattleCompassLite(4).zip, including Phase 3C.3a.

## Installation
Extract the patch into the project root, overwriting matching files. No assets,
reference catalogs, Journey records, or dependency changes are required.

## Changes
- `engine/battle_reference_cache.py`: context-local, synchronous refresh scope;
  cache a type chart and move-name indexes by source catalog identity.
- `engine/mechanics.py`: use the scoped type chart in effectiveness calculations.
- `engine/calculations.py`: share the move index in move and status lookups.
- `ui/viewmodels/battle_compass_vm.py`: wrap the public view-model build and
  share its move indexes with the engine.
- `tests/test_phase3c3b_reference_performance.py`: 20 tests covering cache
  lifetime, catalog isolation, exception cleanup, all eight strategies across
  Sword/Violet, and positive Tera advice.

Reference catalogs are treated as read-only during each synchronous build. The
scope is discarded afterward; the standalone helpers keep fresh-read behavior
outside the scope. No persistent cache, battle-result cache, ranking changes,
Tera eligibility changes, or changes to the number of hypothetical evaluations.

## Benchmark
Representative six-member synthetic saved party with a dedicated manual setter,
automatic setters, and mixed attacks against Arven's actual BattleOrder 2 roster.
Python 3.13.5, container, median of five alternating runs per configuration;
reference data loaded outside the timer. Cache-disabled comparison uses the
same code with the reference scope replaced by a no-op. Complete view models
compare equal for each configuration. Native Flet rendering is not timed.

| Strategy | Active Tera | Cache off (ms) | Cache on (ms) |
|---|---|---:|---:|
| Strongest Matchup | None | 144.8 | 37.2 |
| Strongest Matchup | First member | 21.1 | 5.4 |
| Weather Control | None | 721.0 | 193.8 |
| Weather Control | First member | 116.4 | 31.1 |

Initial uncached cProfile Weather Control run: 7 complete evaluations, 11,971
chart loads, 1,501 get_moves calls (each rebuilt the 830-entry move lookup),
3,890 calculate_move_score calls and 1,002 calculate_damage_range calls.
Profiling adds overhead; the table above reports unprofiled wall-clock times.

## Regression
625 tests and 1,102 subtests passed, zero failures, across two groups to avoid
execution timeout: 382 tests / 25 subtests and 243 tests / 1,077 subtests.
Native Flet rendering and the user's own PC latency require local UAT.
