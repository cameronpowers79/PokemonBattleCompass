# Phase 2D — Party and Box parity

Install by extracting this ZIP into the Compass project root (the directory containing `ui`, `engine`, and `tests`). Preserve the directory paths; the two updated view files go in `ui/views`, not `ui/components`.

## Changes
- Both views inherit `PartyBoxActions`, extracted from the existing Gen VIII management dialogs. Party boxing and release require choosing an active member and confirming. The last active member cannot be removed. Box retrieval selects a boxed member, confirms an open-slot move or chooses a party member and confirms a full-party swap. Box release also requires a choice and confirmation. The dialogs operate on drafts, not persisted storage; Save Team commits and Discard Changes restores.
- Gen IX no longer has a separate boxed-member editor. Add Pokémon is disabled at six active members, matching Gen VIII. Use Box / Release Pokémon to make space or Move to Party to retrieve/swap. Details selection is inspection only for these operations.
- Both views render the same 146px-wide, wrapping Box tiles with 75px artwork, name, level, selection border. Gen VIII uses its existing form-aware texture-first resolver; Gen IX uses its existing artwork resolver. Clicking a tile inspects the corresponding saved member by MemberID, including after duplicate-species swaps. New unsaved members do not have saved details yet.
- Gen IX Details now uses the saved party/Box snapshots, as in Gen VIII, and its notice explains that Save Team updates Details. Selection follows the saved MemberID through successful ordinary saves where possible. Gen VIII ordinary saves also preserve member identity for inspection.
- Long Box selection lists scroll; selection dialogs use numbered labels to distinguish same-species members.

## Validation
Reconstructed the latest full project ZIP plus subsequent installed patches and the uploaded expanded supplemental identity JSON. No data, assets, or storage implementation changed by this package. `python -m compileall -q ui engine` passed; `python -m pytest -q` returned 243 passed, 1094 subtests passed. Six new headless tests exercise the shared confirmation handlers, draft isolation, capacity/last-member guards, duplicate identities and cancellation. Flet is not installed in the development container; these tests do not test widget rendering or real client interaction.

## UAT (both generations)
1. Inspect one Pokémon in Details, then box a different active member through Box / Release Pokémon; cancel once, then confirm. Check the tile appears and Discard restores the old party/Box. Save and reload to verify persistence.
2. Try adding with six active members; button should be disabled. Move a boxed member to an open slot; confirm. With six members, select a boxed member, choose the outgoing active member, and confirm. The correct records, including moves, items, Tera Type (IX) and level, must travel with each member.
3. Click a boxed tile to inspect; ensure there is no boxed editor. Move it to Party before editing. Verify selecting Details does not determine which member is transferred or released.
4. Test release cancellation and confirmation, last-party-member guard, empty Box disabled actions, duplicate species and mobile wrapping.
5. Verify Gen VIII textures (including female/regional forms if assets exist) and Gen IX tiles have the same dimensions and selection treatment. Check the prior Details visual refinements remain intact.

## Deferred
Manual party ordering, nickname visibility, ability validation, full held-item recommendation workflow, evolution actions, remaining UI parity and mobile UAT. No My Journey or Battle Compass implementation changes.
