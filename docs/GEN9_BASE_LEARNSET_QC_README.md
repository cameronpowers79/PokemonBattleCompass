# Gen IX base-game learnset source QC — December 9, 2026

## Install
Extract `Compass_Gen9_Base_Learnset_QC.zip` into the Compass project root, preserving folders. It **adds**:

- `tools/audit_gen9_base_learnsets.py`
- `tests/test_gen9_base_learnset_source_qc.py`
- `audit_reports/paldea/gen9_base_learnset_source_qc.json`

It does **not** replace any production source file, move definition, learnset, ability, or readiness flag.

## Run

```powershell
python tools/audit_gen9_base_learnsets.py --output audit_reports/paldea/gen9_base_learnset_source_qc.json
python -m pytest -q
```

The audit checks the local PokéAPI CSV snapshot and saved source SHA-256 values, reproduces each of the 414 imported learnsets, checks TM001–171 vs. DLC TM172–229, disallows egg-only/DLC-only acquisition recommendations, checks known form-change and level-zero move records, and confirms readiness was not prematurely promoted.

## Findings

- 414 Pokémon/form records; none empty.
- 22,079 Pokémon+move pairs (some moves have multiple acquisition routes).
- 115 level-zero move source records; 41 reminder source records; 6 form-change records.
- All seven CSV source file hashes match the recorded provenance, and all 414 imported move dictionaries reproduce byte-for-byte in parsed content from the archived source CSVs.
- 953 egg-method rows and 2,545 DLC TM method rows remain explicitly excluded from strategy eligibility.
- No source-integrity or policy-check issues in this pass.
- Full reconciled regression suite with the three new tests: 226 passed and 1,094 subtests passed.

## What this does *not* certify

This is **source-integrity and static policy QC**, not independently verified gameplay accuracy for every species. It uses the *same PokéAPI snapshot* the importer used to check reproducibility, so it cannot detect errors upstream in PokéAPI. The game's UI behavior and per-form acquisition nuances require their own targeted confirmation. Most importantly, `data/gen9_learnset_verification.json` still has all `ready_for_recommendations` flags false: **do not automatically mark the catalog recommendation-ready**.

Base-game TM learnability is not the same as having obtained that TM/recipe during the journey. Rotom's `form_change` methods require being in the corresponding form, and level-zero records require evolved forms where applicable. Reminder-only moves have no source level. Moves exclusive to a pre-evolution may not be relearnable after evolution.

The user's chosen scope remains: egg/Mirror Herb moves excluded; DLC-only methods deferred. These are deliberate policies, not accidental omissions.
