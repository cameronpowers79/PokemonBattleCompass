# Phase 2A — My Team reference fields and temporary Journey actions

Install the ZIP into the project root, preserving paths. No data files are replaced, including the manually updated Sword/Shield item validation file. Requires data/item_validation_sv.json from the preceding batch.

- Gen IX My Journey placeholder now hosts Export Journey, Load Journey and Start New Journey, with separate operation status feedback. Existing callbacks and web-import limitation are retained.
- Gen IX party and box editors now use searchable species, Tera Type and held-item fields. Tera and held items are validated at save (blank remains allowed); natural types are read-only and derived from catalog names and SV family types. Changing species preserves the player's Tera Type. Box editors include ability and item fields.
- Type lookup covers all 414 catalog rows. Oinkologne and Squawkabilly share display names across forms; these share natural typing, but full form-specific ability/identity editing remains a later task. Legacy unqualified family names are accepted for typing. No claim of complete species-specific move/ability validation or version-gated acquisition is made.
- No Gen VIII runtime changes, Box redesign, party ordering, battle mechanics or map changes are included yet.
- Item modeling decisions: retain Eviolite's existing behavior. Phase 3 will handle Punching Glove and Loaded Dice (only variable 2–5-hit moves, not fixed-hit moves). Ability Shield, Booster Energy, Clear Amulet, Covert Cloak and Mirror Herb remain valid inputs but unmodeled. Egg and DLC policies unchanged.

Validation: 231 tests and 1094 subtests passed in the reconstructed Phase 1 baseline; Python compilation passed. Flet is not installed in the test environment; interactive rendering, focus, saving, navigation, and desktop/mobile layout must be checked on a runtime with dependencies installed.

Suggested smoke test: open a Scarlet/Violet Journey; confirm the three Journey operations are absent from My Team and present in My Journey. Pick a species, confirm natural types update and cannot be edited. Enter an unusual Tera Type and change species; confirm Tera Type is preserved. Try a misspelled Tera Type/item and confirm Save Team refuses it, then select a valid option and save. Repeat on boxed Pokémon. Check Sword/Shield remains unchanged. Run python -m pytest -q.
