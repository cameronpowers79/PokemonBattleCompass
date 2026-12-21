# Phase 4B.2 · Paldea geographic registry

Install over Phase 4B.1a. Extract into the project root and restart. Keep the existing `assets/paldea_map_base.png`; no artwork or saved Journey data is included.

The base-game Paldea registry is in `data/paldea_locations.json`. It contains 49 location records, including towns, numbered areas, other named regions, seas and selected landmarks. Forty-one have a representative point on the supplied square map. Twenty have an approximate level range transcribed from the artwork. The four temporary map locator buttons now retrieve their existing coordinates from this registry. Their behavior and the wheel-focus correction are unchanged.

## Location and marker contract

- Each entry has a stable ID, display name, location kind, aliases, optional parent, reference pixel, marker precision, and optional level range.
- Reference pixels are measured from the top-left of the supplied 1960 × 1960 reference artwork. The engine converts these to normalized coordinates so that marker placement works at any display size. Town and site anchors represent the labeled locality or existing map pin. Regions have a representative anchor, never a precise encounter coordinate.
- A precise, independently confirmed item or TM pickup can supply a normalized `MapPoint` override. It does not modify the geographic record or the town-level shop anchor.
- A location whose anchor is unverified returns no marker. Province-wide information does not generate an arbitrary marker in a numbered area. Parent relationships are informational and do not silently create a marker or inherit encounter levels or traversal requirements.
- Names and aliases resolve consistently across punctuation, accents, spaces and underscore IDs. Numbered areas stay distinct, and both Academy names share one location. Unknown IDs are not guessed.

The registry's level ranges come from the map labels, including Los Platos. South Province (Area One), Dalizapa Passage, Area Zero and other unlabeled ranges remain unknown. These are approximate area ranges, not capture levels for individual Pokémon. Use actual encounter-specific levels when available.

The existing `engine/gen9_acquisition.py` contract remains the authority for verified traversal requirements, unknown traversal cautions and badge-related catch penalties. A low regional danger rating will not imply that a pickup is accessible. Actual danger indicators, route requirements and objective markers are subsequent batches.

## Current acquisition compatibility

All 27 distinct location IDs used by the current 214 SV acquisition records resolve. Of these IDs, 22 have map anchors and 5 need additional detail before marker placement: South Province, East Province, West Province, Paldea Watchtowers and Alfornada Cavern. Fifty-six acquisition records have no existing map location ID; they remain untouched for later encounter-data work. Alfornada Cavern's parent area is supported by [Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Alfornada_Cavern), but the cave entrance is not labeled on the supplied artwork. The unlabeled North and West Paldean Sea names are also retained without guessed anchors ([West Paldean Sea](https://bulbapedia.bulbagarden.net/wiki/West_Paldean_Sea)).

No Galar data, acquisition files, badges, map asset, saved Journey schema or battle mechanics change in this patch.

## Quick verification

Open Scarlet or Violet My Journey. Check the existing four landmark buttons, the zoom controls, pan, expand and Reset. The map should look the same as Phase 4B.1a. The automated registry checks verify aliases, bounds, level ranges, acquisition IDs, precise point overrides and the existing map controls. Actual acquisition and checklist markers follow in Phase 4B.3.
