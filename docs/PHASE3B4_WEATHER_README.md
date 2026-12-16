# Phase 3B.4 — Gen IX weather mechanics

Apply to the project root after Phase 3B.3d. No importer rerun or Journey migration is required.

- Scarlet/Violet uses Snow and Snowscape; Sword/Shield retains Hail. Snow Warning resolves by game. Icy Rock extends either cold-weather condition as appropriate.
- Snow grants Ice-type defenders 1.5x Defense, including active Tera typing and attacks targeting Defense rather than Special Defense. It does not directly boost Body Press's offensive Defense or cause residual damage.
- Weather Ball, Blizzard, Thunder/Hurricane accuracy metadata, Solar Beam/Blade and Hydro Steam resolve for supported weather. Hydro Steam uses 1.5x damage in Sun instead of the ordinary Water penalty.
- Protosynthesis chooses the highest available modeled non-HP stat in ATK/DEF/SPA/SPD/SPE tie order, excluding held-item modifiers; sunlight provides 1.3x (1.5x Speed). Orichalcum Pulse sets Sun and grants the 5461/4096 Attack multiplier in Sun. Cloud Nine and Air Lock suppress applicable weather effects.
- Gen IX weather calculations require explicit projected or reported Weather Control context; other strategies do not assume active weather. Full Analysis remains neutral per existing Weather Control behavior. No activation-history, Booster Energy, terrain, live stat-stage or turn-duration tracking is added. Ice Body and Snow Cloak remain guidance rather than simulated HP/evasion. Legacy Gen VIII prediction conventions, including the existing speed-helper behavior, are not rebalanced by this patch.
- Team planning recognizes Snow setters and beneficiaries, and weather controls/labels distinguish the games. Snowscape's Weather tag is in the SV override catalog; shared moves.json is unchanged. Optional Snow artwork and instructional content can be finalized in Phase 3C.

## Verification

15 targeted weather tests; full suite: 389 passed, 1102 subtests passed. Native Flet rendering and live gameplay are not verified in this environment. Full strategy calibration remains in Phase 3D.

## Mechanics references

- https://bulbapedia.bulbagarden.net/wiki/Snow
- https://bulbapedia.bulbagarden.net/wiki/Protosynthesis_(Ability)
- https://bulbapedia.bulbagarden.net/wiki/Orichalcum_Pulse_(Ability)
- https://bulbapedia.bulbagarden.net/wiki/Hydro_Steam_(move)
