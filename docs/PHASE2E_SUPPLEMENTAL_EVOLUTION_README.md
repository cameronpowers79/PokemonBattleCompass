# Phase 2E – Supplemental evolution coverage

Extract into the project root. Adds `data/evolutions_extra_sv.json`, updates `engine/gen9_evolution_info.py` and `ui/views/gen9_team_view.py`, and adds three regression tests. No changes to Journey data, existing Gen VIII evolution data, learnsets, or assets.

The supplemental file adds 376 tracker labels that lacked Paldea evolution coverage, including 220 with empty evolution lists and 162 routes. The 10 remaining supplemental labels already have Paldea references. Unchanged routes are carried over from evolutions.json; explicit regional and SV-specific overrides cover cases such as Koffing, Galarian Weezing, Hisuian Qwilfish, Duraludon, Dipplin and Kubfu. The separate reference is not a new Journey catalog. DLC-origin requirements are identified where explicitly overridden; no DLC acquisition support is added. Stantler and Ursaring show that evolution occurs in another game instead of offering an SV evolve action. The shared Gen VIII confirmation dialogs are unchanged. Unknown future labels still display unavailable rather than being guessed terminal.

Source references: existing evolutions.json; https://www.serebii.net/scarletviolet/evolution.shtml ; https://bulbapedia.bulbagarden.net/wiki/Evolution_methods . Reused legacy methods have not individually been independently certified. 

Tests: `python -m pytest -q` (258 passed, 1094 subtests passed in reconstructed baseline). Interactive Flet rendering not tested. Test Galarian Weezing, Koffing, Duraludon and ordinary Paldea evolutions. This is tracker guidance, not full transferred-Pokemon battle-data support.
