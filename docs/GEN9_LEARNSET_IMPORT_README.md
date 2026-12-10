# Gen IX PokéAPI source-based learnset importer

**Status: importer and smoke test prepared; original Gen IX learnset data NOT replaced.**

The original `data/learnsets_sv.json` and `data/gen9_learnset_verification.json` remain unchanged. The bulk PokéAPI `pokemon_moves.csv` download was not available in the development environment, so running the importer without full upstream CSVs would be unsafe.

To fetch upstream source CSVs and attempt the import on a networked computer, run from the project root:

```
python tools/populate_gen9_learnsets_pokeapi.py --csv-dir pokeapi_csv --download
```

If source files already exist locally, omit `--download`. The importer requires all seven unmodified upstream PokéAPI CSVs, identifies the `scarlet-violet` version group, matches Pokémon/form identifiers explicitly, maps English move names, preserves level 0, maps TM machine numbers, excludes egg moves from strategy automation, and includes source URLs and SHA-256 hashes.

It **refuses to overwrite** the learnset dataset when a Pokémon form, move, machine, or method cannot be mapped. Review `audit_reports/paldea/pokeapi_import_report.json` to fix explicit mappings and rerun. Some Gen IX move methods may require manual handling and independent QC before they can be marked verified; imported data alone does not change any readiness flags.

Run tests: `python -m unittest discover -s tests -p 'test_gen9*.py' -q`. The new synthetic importer test passed, and the existing 187 Gen IX tests passed prior to packaging.
