# Phase 3C.3a — Weather Control and visual parity

Install over the Phase 3C.3 Battle Interface patch. Extract into the project root. No saved Journey changes, reference imports or new artwork are required.

## Changes
- Snow uses the same `Weather Overlays/hail.png` decoration as Hail. The engine still distinguishes Snow from Hail. Both cards use the existing shared overlay resolver and existing weather selection/automatic-entry semantics.
- Weather Control considers dedicated manual setters even when they lack an offensive matchup row. Incoming threats are evaluated separately; a selected setter receives the actual setup action and incoming threat on the recommendation card, with no invented direct damage ratio.
- Manual setup is gated against modeled incoming HP damage before and after weather changes. Existing beneficiary, switch and knockout-ranking rules remain in place; no full turn-by-turn HP simulation is added.
- A proposed setup or handoff cannot justify a degraded attack and non-improved attack-to-threat ratio solely through the opposing roster's elemental pressure. Real offensive, defensive, speed, accuracy and charging-turn benefits remain eligible, subject to existing safety and competitiveness checks. An automatic weather Ability's unavoidable entry effect remains distinct from voluntarily spending a turn on weather.
- Corrected speed comparison to compare neutral speeds before weather and weather-adjusted speeds afterward. Why? identifies the actual beneficiary and attack, and uses calculated incoming-threat evidence for defensive gains.
- Proactive Tera advice is unchanged. A positive opportunity is tested through the Recommendation Card's note arguments, including removal after the player activates Terastallization.

## Verification
- Reproduced the original Rain Dance → Lava Plume recommendation against Arven's real Poco Path Battle 2 Greedent roster, using representative Orthworm stats and the intentionally overridden moveset. Corrected version rejects the unnecessary setup and retains the direct attack. This is not a reproduction of the exact local Journey.
- Dedicated manual Rain Dance → Vaporeon Surf, unsafe setters, no-benefit weather plans, automatic Drought leads, and harmful roster-pressure plans tested in both Sword and Violet.
- Overlay transitions tested against a temporary asset fixture containing hail.png but no snow.png; both cards receive identical decoration arguments. Actual native Flet rendering remains local UAT.
- 605 tests and 1,102 subtests passed in two groups (349 + 256 tests; 21 + 1,081 subtests). No failures. 14 new tests.

## Local UAT
- With the test Orthworm, confirm Rain Dance → Lava Plume is rejected when there is no compensating advantage. A direct Lava Plume attack is still legal under the intentional override.
- A manual-only setter plus a viable beneficiary should be considered against a lead; a weather recommendation is not guaranteed without a useful and safe payoff.
- Select Snow, Rain, Sun, Sandstorm and No weather; verify both overlays. Automatic entry weather continues to follow the established behavior.
- Confirm Cirra's existing Gen VIII Weather Control team continues to behave as expected.
- Continue live Paldea UAT with a legitimate saved team; check Tera opportunities when meaningful. Performance optimization is deferred by agreement.
