# Phase 2C refinements

Extract into the project root after Phase 2C. This patch only changes Gen IX details styling and adds read-only evolution guidance. It does not modify data, assets, the Gen VIII My Team view, party/box operations, or Battle Compass.

- Gen IX move-card fills blend 55% of the original type RGB with 45% of the raised surface (#151B27). Badges and text retain their original opacity and palette. Gen VIII fills remain unchanged.
- Gen IX matchup pop-ups display standalone 22px badges without individual colored containers. Existing group headings and backgrounds remain. Gen VIII chips are unchanged.
- Evolution guidance appears below the level indicator in the same position as the Gen VIII summary. It uses the Scarlet/Violet family evolution steps already in journey_pokemon.json, deduplicates branching routes, and filters explicit gender conditions. Supplemental identities lacking family data are marked unavailable. This is informational only; the Evolve action and confirmation workflow are not yet ported. Both version branches may be shown (e.g. Charcadet); acquisition is not evaluated here.

Validation: Python compilation and local full regression suite: 237 passed, 1094 subtests passed. Reconstructed from BattleCompassLite.zip with subsequent incremental patches and the expanded supplemental identity JSON. Flet is unavailable in this environment; desktop/mobile appearance and interaction still require UAT.

Suggested checks: Revavroom's Steel/Poison move cards; Normal matchup dialog; final form summary; Varoom or Glimmet if available; Gen VIII unchanged. Run `python -m pytest -q` if desired.
