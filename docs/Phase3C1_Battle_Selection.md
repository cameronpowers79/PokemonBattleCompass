# Phase 3C.1 — Gen IX Battle Compass development preview

Install the project-relative files over the Phase 3B.7 baseline. No data, assets or saved Journey schema changes are required.

Scarlet/Violet now route Battle Compass navigation to the shared view, lazily creating a fresh instance per application shell and refreshing from the committed party on return from My Team. The saved battle selection is restored. The default trainer is Nemona when no valid trainer is saved. Repeated locations use distinct BattleOrder labels; the original battle rows remain unchanged. Saved ambiguous location labels resolve to the earliest matching battle. Galar battle labels and navigation are unchanged.

This is an explicitly labeled development preview for local UAT, not a finished Gen IX UI. Player Terastallization controls, artwork and strategy presentation remain for 3C.2/3C.3. Strategy selection remains available; the strategy-building recommender is hidden in SV until its Journey-related behavior is reviewed. My Journey and About remain placeholders in SV.

Local UAT: open an existing SV Journey, navigate to Battle Compass, choose Brassius / Artazon Gym (Battle 1) and (Battle 2), verify Sudowoodo is offered in both with distinct levels and rosters. Verify Nemona starter exploration, version-exclusive AI Sada/Turo, save a changed party in My Team and return to Battle Compass; reopen Journey to verify selection persistence. Check Sword/Shield navigation remains unaffected. Native Flet and asset rendering cannot be tested in the supplied Lite environment.

Ten targeted headless selection tests passed. The full suite reached 91% plus further passing tests before the execution timeout; no final regression total is certified.
