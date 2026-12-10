# Phase 3A.11 — Game-aware reference loading

Install over the revised Phase 3A.10 patch and completed supplemental import.

AppState owns reference datasets keyed by exact game. Startup loads the saved Journey's game before activating it. New Journey onboarding uses pending-game references independently of the active Journey; replacement/import preloads target references before saving, and only activates the Journey after persistence succeeds. Clearing the active Journey returns to the legacy Sword default. Views reuse AppState references. Existing Gen IX Battle Compass and Journey placeholders remain in place.

Shared planning uses explicit mechanics-family context derived from the learnset catalog; temporary planning records carry that context without altering saved team data. SV stat and ability lookups use the merged 794-record catalog, not Galar fallbacks. Legacy `learnsets_swsh` key remains an alias to the selected game's learnsets for compatibility. Exact game context controls encounter and acquisition filtering. The no-argument standalone loader retains its legacy behavior; application calls specify a game.

Move policy: Hydro Steam, Psyblade, Lunar Blessing and Heart Swap are no longer validation-only. Hydro Steam's Sun multiplier remains a Phase 3B implementation (Weather Control only); Psyblade uses default BP without terrain tracking, Lunar Blessing recovery is recognized without status cure modeling, and Heart Swap's stage exchange is not modeled. No new battle mechanics in this patch.

Tests: `python -m pytest -q` — 298 passed, 1094 subtests passed. New tests use real reference catalogs and in-memory storage, covering startup in all four games, pending selections, replacement, imports, failed writes, clearing, canonical stat/ability/learnset use and move policy. Flet interactive rendering and actual desktop/browser storage were not exercised. Recommended UAT: reopen a saved Violet Journey, load a Sword Journey, switch back to Violet; verify My Team and game logo. Gen IX battle evaluation remains gated. No source data or assets replaced.

Release preparation: retain development tests and consolidated documentation in the repository, exclude tests, import tools, raw CSVs, caches and audit reports from the distribution, and validate a clean packaged build after UAT.
