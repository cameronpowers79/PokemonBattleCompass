# Phase 4F.2a — Route-free map detail popups

Install over Phase 4F.2. The 4F.2 native camera snapshot did not resolve
the Windows UAT report: map visibly reverted to 1× while the slider stayed
at 4×.

Flet's client implements save_state/restore_state using a snapshot stored
inside the InteractiveViewer's native widget state. That snapshot cannot
survive native widget recreation. Rather than rely on snapshots for marker
details, this patch removes the native dialog route from that interaction.

- A persistent, initially empty Stack is a sibling of the native map viewer
  and (embedded only) zoom controls. Marker detail views patch just this
  layer. Opening/closing does not call any camera method or push/pop a
  native dialog route.
- Gyms, Titans, Star squads, the combined League, grouped or individual
  objectives and unmapped locations retain their existing contents.
- The detail card is centered over a dark scrim **inside the map viewport**.
  It fits to content or scrolls when constrained; the League remains bounded.
  Close or tap/click the surrounding map scrim to dismiss. This is a local
  overlay, not a full application modal; other page controls remain usable.
- The expanded map retains its existing native dialog and navigation.
  Its own marker detail overlays are local to that map. Expansion/filter
  camera logic from 4F.2 is unchanged.
- Marker selection, status, filter, clustering, and pulse behavior continue
  to use the existing code. No data, asset, engine or saved-state changes.

Verification: 37 targeted unittest tests and 1 directly exercised legacy
grouping/filter test passed. Updated tests validate detail contents,
both close paths, marker/row selection, no camera calls during details,
and actual Flet MessagePack patch targets. Native Windows rendering cannot
be verified in this environment.

UAT: at zoom 4×, pan away from center, open a Gym and an item, close each
using Close and by tapping the dimmed map. Verify map stays in the same
position, slider reports the same zoom, and normal map gestures work after
close. Repeat in expanded view and check League/grouped detail scrolling.
