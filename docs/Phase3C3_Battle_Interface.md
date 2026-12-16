# Phase 3C.3 — Recommendation and Full Analysis parity

Install after Phase 3C.2a; extract the project-relative ZIP over the project root. No asset, data, or Journey-schema changes are included.

## Changes

- Gen IX My Team persists selected move names, whereas the damage engine expects per-slot type, power, category and accuracy. The Gen IX view-model boundary now resolves the four slots from the active game's move registry on isolated battle copies. Stale metadata is replaced, unknown/empty move slots cannot inherit stale fields, and stored team records and opponent sheets are unchanged. Incomplete level/stat records are not scored; Full Analysis identifies them instead of inventing stats.
- Restore the existing Recommendation, Opponent, Other Strong Options, strategy action and Full Analysis components for usable matchups. Gen IX Full Analysis has exactly one extra column, Terastallized, immediately after Pokémon. The original nine columns and styling remain; the standalone panel is removed. Checkboxes are keyed by MemberID and use the existing battle-scoped single-member selection and recalculation logic. Members without usable damaging moves are retained with unavailable values, not fictitious scores; a valid Tera selection can make a formerly unusable move available. Missing Tera type or incomplete stats disables the checkbox.
- Existing Gen IX artwork and type-badge resolution apply to recommendation and alternative cards. Missing player artwork uses a blank image area rather than an invalid Image source. The Full Analysis button scrolls the shared Gen IX app shell rather than the page.
- Restore the Strategy Recommender for current-team readiness, equipped-team coverage, viable strategy selection, and supported move-change guidance. New Pokémon acquisition suggestions, planned-team readiness, and writing objectives to My Journey remain deferred. The eight battle strategies remain selectable directly regardless of readiness.
- Native Flet rendering is not available in the test environment. Regression tests exercise shared control construction through headless substitutes, actual game references and representative saved-name-only party records; local UAT remains necessary. The supplied user Journey was not available, so the integration tests use representative Salazzle/Toxapex records, not the user's exact team stats.

## Local UAT

1. Open a saved Violet Journey and choose Brassius / Artazon Gym / Sudowoodo. Verify Recommendation, Opponent, Other Strong Options and Full Analysis appear.
2. Full Analysis has the same nine columns as Sword/Shield plus Terastallized beside Pokémon. No standalone panel. Select one member, then another, then uncheck. Verify scores, move names/types, badges, notes, and recommendation update. Check that changing opponent in the same battle retains selection, changing battle clears it.
3. Exercise all eight strategies, including a strategy fallback and Weather Control's weather selector. Verify Strategy Recommender opens, shows current team readiness, and allows viable strategy selection without Journey planning.
4. Update a saved move in My Team and return to Battle Compass. Verify the updated reference-derived move score; verify reopening the Journey works without migration. Try a party with no usable damaging move and confirm the table remains available.
5. Check the existing Full Analysis button scrolls to the table and test narrow-width scrolling. Test Sword/Shield Full Analysis (nine columns, unchanged).
