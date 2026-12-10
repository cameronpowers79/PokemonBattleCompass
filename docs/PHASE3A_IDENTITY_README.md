# Phase 3A.8 — canonical Scarlet/Violet identity

Install at project root. No opponent, move, Journey, or certified learnset data changes.

- `engine/pokemon_identity.py` dispatches Scarlet/Violet identity queries to `engine/gen9_identity.py`; Sword/Shield logic is unchanged.
- The SV resolver indexes the 414 certified entries and 386 supplemental labels, with explicit aliases to existing canonical keys. A display label is not necessarily a raw PokéAPI identifier (e.g. Wooper means Paldean Wooper in SV).
- Unqualified Indeedee, Meowstic, Oinkologne, Squawkabilly, and Toxtricity are ambiguous unless sufficient explicit form/gender information is given. Nature is not used to guess Toxtricity in SV. Editor verification requires every unresolved candidate to have a supported move, while strategic lookup returns unknown for ambiguous identities.
- Explicit additional form labels (Lycanroc Midnight/Dusk, Oricorio Pom-Pom/Pa’u/Sensu, Meowstic Male/Female, Oinkologne Male/Female, Squawkabilly plumages) have natural typing and shared evolution-family guidance. These labels do not add Journey entries. Bare Lycanroc and Oricorio keep their certified Midday/Baile defaults.
- Missing form-specific base stats, abilities and learnsets remain missing rather than silently borrowing another form. Populate them in 3A.9; artwork mapping and remaining engine game-context propagation are deferred.
- Starmobiles are fixed-stat opponent-only identities, not player species.
- Shared learnset queries use the SV registry's game marker for identity resolution. Other strategy consumers will receive game context in 3A.11.
- Gen VIII DLC-only move power differences are intentionally left unchanged, per current base-game scope.

Verification: 285 tests and 1094 subtests passed. Includes all catalog labels, both regional defaults, form ambiguity, new form types/evolution guidance, opponent coverage, and game-aware learnset queries. Interactive Flet UI/artwork not tested here.
