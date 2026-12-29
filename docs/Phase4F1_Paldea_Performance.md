# Phase 4F.1a — Paldea map performance and frozen-marker hotfix

Install by extracting the patch at the project root. This changes only the Paldea map UI,
adds focused performance-contract tests, and includes a reproducible headless benchmark.
No catalog, asset, saved Journey, battle engine, or Gen VIII UI changes.

## 4F.1a correction
Flet 0.86.5 reconciles newly created marker controls sharing a ValueKey with
the previous control as immutable/frozen. On startup sizing or a subsequent
layout change, the original marker-reuse optimization could try to mutate a
frozen control when the user selected a planner objective.

New markers now receive instance-unique keys, stable for their lifetime and
for normal pulse frames. If Flet nevertheless freezes an existing marker,
regenerate just the affected marker from its stored render parameters and
patch the parent scene. Never remove Flet's frozen flag. Markers unrelated to
the change and the camera remain intact. The first patch's tests omitted
MessagePack serialization, which captures the prior structural snapshots.
The strengthened test replicates native IPC serialization, startup/size
changes, planner selection, frozen fallback, and subsequent targeted pulses.
The resize test fails against the previous 4F.1 implementation and passes
with this fix.

## Changes
- Cache marker layout against objectives, progress, map dimensions, cluster band and filter.
  Normal selection/pulse changes mutate existing marker borders/scales, without recreating
  artwork, risk/access indicators, story targets or the native viewer.
- Patch only affected marker controls during animation. Reuse singleton markers and printed
  story hotspots across split/merge transitions. Rebuild when sources, progress, filter
  or geometry change; the Highlighted filter also invalidates on selection changes.
- Limit expanded-map interaction events to 50 ms intervals. Native pan/zoom still runs
  in the client. Suppress implicit Flet auto-updates for native-only gesture events and
  update the map/slider/status controls only when needed.
- Collapse bursts of camera button/slider requests to one in-flight operation plus
  the latest pending request, including Reset. Preserve existing camera behavior,
  marker filters, and the 2× cluster threshold.

## Measurements
In-memory Violet Journey, 36 pending objectives / 23 grouped marker positions, Flet 0.86.5.
Median Python-side durations (milliseconds), same fixture, 12 samples per pulse/refresh
and crossing, 8 for Acquired. These revised timings include Flet's native
MessagePack encoding in the dummy transport. They supersede 4F.1's measurements,
which did not include serialization/snapshot costs. No native Flutter frames or
IPC round-trip timing.

| Operation | Snapshot | Patch |
| --- | ---: | ---: |
| Pulse frame | 35.065 | 0.342 |
| Unchanged map refresh | 8.941 | 0.028 |
| Split/merge threshold crossing | 59.156 | 38.987 |
| Dispatched map gesture event | 23.254 | 0.257 |
| Acquired callback | 0.497 | 0.577 |

Run `python -m tools.profile_paldea_map` from the project root to reproduce the
headless benchmark. The Acquired callback builds a small dialog, resets the
transient checkbox, and does not reload planner data. Its isolated execution
did not reproduce the reported visible delay; changing it without proof would
risk the established acquisition flow. The queue/patch reductions may help
when there are simultaneous map interactions, but native UAT is necessary.

## Validation
4F.1a: 23 targeted tests passed, zero failures (performance, planner,
and readiness suites). The 4F.1 run had 41 targeted cases: 40 passed,
one existing data assertion failed identically on the unmodified snapshot. The TM133 Earth Power Asado Desert test
expects traversal_verified=False; the user's UAT correction sets it True.
Preserve the correction. Rework that test to avoid hardcoding evolving UAT data
during the next map-data audit. Four new tests cover mounted marker-only Flet
patches, layout reuse/invalidations, cluster state, and latest-wins zoom.

## Native UAT
1. On a populated early-game Journey, click Acquired immediately after launch
   and again after several map zoom/pan inputs. Confirm Congratulations appears
   promptly, Not Yet resets the checkbox, and no acquisition is saved prematurely.
2. Expand the map and use fast wheel/pan and successive zoom buttons. Verify the
   last requested zoom wins, markers still merge/split near 2×, and Reset works.
3. First/second click list objectives; confirm pulse and scroll behavior remains
   unchanged without changing the filter, camera, or story hotspots.
4. If Acquired remains slow, note whether the app is idle or following map input.
   Native client event/draw timing remains unmeasured.

Popup camera reset/sizing, temporary preview cleanup, area data, Material Locator,
Next Milestone, and starter records remain separate 4F batches.
