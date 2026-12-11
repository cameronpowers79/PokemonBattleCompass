# Phase 3B.2 — Titan and Starmobile stats

Requires installed 3B.1. Extract to project root.

`engine/calculations.py:get_stat` now treats opponent `FixedStats: true` as actual stats (same explicit-stat path used for players) and multiplies ordinary estimated opponent HP by `HPMultiplier` (default 1). The multiplier applies after the existing level/IV estimate, including average-IV OHKO estimates. It does not alter base stats, player HP, or the other five stats. Fixed stats take precedence over estimation. No data changes or new schema fields.

Existing damage, speed, knockout, survival, and strategy paths call the shared accessor. Move Scores and per-hit damage do not change merely because a Titan has more HP. No new special-boss damage rules are introduced. Gen VIII Dynamax handling is unchanged. Starmobile status immunity and other special restrictions remain deferred to 3B.3/later mechanics review. Titan retreat threshold, partner damage, and unknown boss-specific IVs remain out of scope. Existing unrelated opponent stat-stage projection behavior is not modified.

Tests: `python -m pytest -q`: 315 passed, 1102 subtests passed. Six new cases (including two game variants) cover all imported Titan stages and all five Starmobiles, damage in both directions, actual recommendation OHKO threshold, unchanged ordinary opponent/player behavior, and record immutability. Flet rendering and live battle accuracy remain untested.
