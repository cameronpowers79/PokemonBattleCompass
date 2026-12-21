# Phase 4B.4 — Progression, accessibility and danger indicators

Install over 4B.3b, extracting into the project root. No saved Journey, acquisition catalog, artwork, battle-engine, or Gen VIII view changes.

## Three independent signals

1. **Level risk**: Compare the mean of valid saved active-party levels (never box or planned Pokémon) to the approximate local area range in the geographic registry. Green: mean at or over upper bound. Amber: mean within range but below upper bound. Red: mean below lower bound. Gray: no known levels or no valid party level. Where the map has no area range, use a known encounter range and explicitly identify that fallback. No parent-region inference or type-matchup/survival promise. These thresholds are a deliberately simple travel-planning heuristic, not a game mechanic.
2. **Access**: A marker with a confirmed unmet prerequisite gets a ×, an unverified route or untracked story requirement gets a ?. Otherwise there is no known unmet access gate. Actual source coordinates and precision are unchanged. The absence of a marker warning is not a guarantee of access.
3. **Catch/obedience**: The Gym badge count governs the existing SV threshold. Specific wild encounter levels, when present, are compared to this threshold. Some/all encounter levels above it generate an advisory, never an impossible-catch declaration. Existing legacy Pokémon required_badge values are not hard access restrictions; independently confirmed source gates may be expressed via required_gym_badges.

At shared coordinates, the group uses the highest known risk/access severity (unknown ranked above low risk and below caution); split groups show their individual indicators and click dialogs explain each source. The legend and saved-party average are below the map. The embedded slider now has a visible Zoom label. New filters follow Gen VIII: All Available Objectives and All Unavailable Objectives, plus Unverified Access for SV uncertainty. They filter individual sources, including alternative locations; unmapped objectives are listed under Unverified Access. Current Objectives Only comes with the later actual Current Objectives module, not a guessed ordering.

## Progression inputs

The saved Titan badges unlock independent ride abilities; the existing Lurking Steel Titan source flag is mapped to its specific badge. Verified source traversal requirements can block access; unverified requirements generate a caution until all five upgrades are unlocked. Gym badge count is independent of Titans and Star badges. Item sources can use required_gym_badges (or the existing item-specific required_badge field); no real SV item data is added here.

Area Zero / The Way Home flags require completion of the three story paths. Until the badge prerequisites are met, these are marked unavailable. Afterward story completion remains unverified because the current Journey schema does not track finales or shrine stakes; do not infer completion from badges alone. These flags can be evaluated when a future explicit story state becomes available. The map recomputes in place after a badge celebration is dismissed or a badge undone; reopening My Journey reads saved My Team levels.

## UAT

- Preview Glimmora and Orthworm. With an early party, East Province Area Three should indicate high level risk; Orthworm should have a × until you earn its Titan badge. Its verified Titan requirement disappears after saving that badge, but unverified traversal may remain.
- Preview Pawmot/Clodsire to verify grouping, zoom split, and risk indicators; preview Pachirisu for an unknown range.
- Change party levels in My Team and return; risk updates. Earn/undo Gym badges; the catch threshold changes independently from regional risk.
- Try the access filters and expanded map. Check a low-risk marker with a catch penalty notice. Verify badge progress does not reset previews or camera.

Eight targeted unittest tests passed, covering thresholds, real encounter sources, party-only level selection, catch penalties, traversal/story separation, item fixtures, access filtering, expanded rendering contract and badge callbacks. Flet browser viewer smoke tested progression refresh, marker rendering and detail dialog. Full regression suite not run; pytest unavailable in restarted executor. Native Windows and mobile rendering remain for UAT.
