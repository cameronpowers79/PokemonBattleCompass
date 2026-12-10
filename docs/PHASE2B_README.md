# Phase 2B — palette and supplemental team identities

Install at project root. Gen VIII colors are unchanged; Gen IX move cards and fallback type badges now use the dominant fully opaque RGB from each supplied non-Tera PNG. The badge assets themselves are unchanged.

The supplemental tracker-only catalog contains 150 display labels (including aliases) whose source identifiers have Scarlet/Violet version-group 25 learnability records. Natural types are taken from established project data or explicit regional type mappings. Weezing defaults to Poison; Galarian Weezing is Poison/Fairy. Goodra remains Dragon. Explicit forms use form-specific artwork filenames and never fall back to a different regional form. Assets and Flet runtime rendering were unavailable for interactive testing.

This is not the full transferable roster or a certified battle catalog expansion. No Journey records, Paldea learnsets, base stats, or abilities were changed. Some additional compatible species and alternate forms still require data. The source CSV type download failed in the development environment; an optional helper can expand default and regional forms using the existing PokéAPI CSVs and two additional CSV files:

    python tools/expand_sv_team_identity.py --csv-dir pokeapi_csv --download

The helper is not an independent legality certification and does not add nonregional alternate forms automatically. It has not been exercised against the downloaded upstream type/name CSVs here. Review additions before Battle Compass integration. Existing certified 414 records are untouched. Save-time species errors now name the offending record.

Regression: 233 tests, 1094 subtests passed. Python compilation passed. Test UI saving both Weezing forms in party/box and verify move card color and artwork. No changes to item validation or Gen VIII UI behavior.
