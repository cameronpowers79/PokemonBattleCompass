# Phase 3A.9 — Supplemental SV battle-reference importer

Install this patch over 3A.8 (not the superseded 3A.10 patch). From the project root, with the application closed:

```
python tools/populate_gen9_supplemental_references.py --csv-dir pokeapi_csv --download
```

Existing source CSVs are reused. Missing CSVs are downloaded from the same upstream PokéAPI CSV repository used for the original Paldea learnsets: `https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/`. In the current project snapshot only `pokemon_stats.csv`, `pokemon_abilities.csv`, and `ability_names.csv` are missing. Network access is needed for those files. Their hashes and those of the existing source files are recorded in the output. The upstream master branch is not a frozen generation snapshot; any later source changes should be reviewed before release.

The importer produces `data/pokemon_battle_extra_sv.json` as a single atomic write only after successful validation. Please return this generated file to ChatGPT before 3A.10 so the actual imported ability names and move gaps can be audited. No generated battle reference file is included in the patch: actual upstream stats and abilities were unavailable in the build environment. Do not substitute test fixtures for actual data.

## Scope

- 380 new canonical IDs from the existing supplemental identity catalog and explicit form mappings; combined with the 414 certified original records, 794 exact references. Multiple display aliases may map to one ID. No Journey acquisition entries are added.
- Base stats and normal/hidden ability slots use exact PokéAPI identifiers, not approximate matches or unrelated Galar forms.
- Existing original Paldea catalogs and verification tracker remain byte-for-byte unchanged. `load_sv_catalogs(..., include_supplemental=True)` merges the supplemental catalog; default base-catalog validation remains unchanged. My Team opts in; the shared Battle Compass game-aware consumers will be wired in 3A.11. Direct SV base-stat lookup also recognizes supplemental references.
- Egg/Mirror Herb and DLC TM routes remain ineligible. The supplemental identity catalog includes transfer-compatible species not obtainable in base Paldea. Their SV move rows are reference data, not a claim of base-game catchability or acquisition. Unknown moves are retained for audit but blocked from validation and strategy; 20 currently have at least one otherwise-supported acquisition route. Their original method and availability are retained alongside `reference_block: missing_move_registry`. DLC-only signature moves, move-name aliases and any genuinely missing base-game definitions will be assessed in 3A.10; no shared move definitions are changed here.
- 21,827 species/move combinations imported in dry run from existing source CSVs, with no unresolved identifiers, moves, methods or TM numbers. These counts are for the supplied snapshot; updated upstream CSVs can differ.
- 287 tests and 1,094 subtests passed. Full pipeline and rejection tests use synthetic stat/ability fixtures solely for structural testing, not game-data verification. Actual base stats and abilities must be validated after the local import. Flet interactive rendering not tested here.

After generating the file, restart the application. If the import fails, the existing catalog remains unchanged. Retain the full error output for troubleshooting. This patch does not contain any of the superseded 3A.10 changes.

Release preparation: retain regression tests in the development repository but exclude them, development-only data-import CSVs/scripts, and redundant milestone documentation from the distributable build; consolidate the durable documentation and verify a clean packaged installation after UAT.
