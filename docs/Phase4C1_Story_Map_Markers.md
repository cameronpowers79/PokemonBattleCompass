# Phase 4C.1 — Story opponent map markers

Adds 19 invisible, proportionally positioned hit targets to the supplied Paldea artwork: eight Gyms, five Titans, five Star bases, and one combined Pokémon League hotspot. No new images or map edits are needed. Coordinates are calibrated to the printed map pins (1960×1960 reference), not in-game position data.

- Gyms read first challenge and inspection ace levels and Tera specialties from the battle records.
- Star bosses read first challenge and rematch ace levels, plus the initial Starmobile level and its specialty.
- Titans show both species for the False Dragon encounter and the version-specific Quaking Earth opponent. Types and levels come from the existing opponent records.
- The League shows Rika, Poppy, Larry, Hassel and Geeta together. Geeta's roster is mixed-type, with her Rock Tera ace indicated separately. League completion is not tracked as a badge.
- Each badge popup checks current saved badge state on opening, including badge undo. The popup does not modify the Journey or camera. Both map surfaces use the same map-relative targets; the filter and objective marker count remain independent of opponent hotspots.
- Uses existing Gen IX artwork and version-aware trainer asset lookup. Missing images use a neutral fallback. Printed pin hotspots sit above objective markers; if an objective partly overlaps a pin, click outside the pin on the objective or temporarily use the existing marker filters.

## UAT
1. Click Katy in Cortondo: Bug, 15/66, current badge status. Earn/undo the badge and reopen the popup.
2. Click the clustered Pokémon League pins: all five members in a scrollable popup.
3. Click a Star boss, Quaking Earth Titan and False Dragon Titan; check artwork, both stages where relevant and version-specific names/typing.
4. Zoom/pan the embedded map, expand it and test again. Verify objective markers and filters still function.

20 focused unittest tests passed (new marker tests plus 4B.4 readiness and 4C acquisition tests). Native click hit testing and visual placement remain for UAT; the current environment's Chromium launcher could not start because its browser binary was missing. No opponent records, assets, battle mechanics, Gen VIII behavior or save schema changed.
