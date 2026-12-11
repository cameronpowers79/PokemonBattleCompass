# Phase 3B.3a — Direct ability effects and Ruin abilities

Requires installed 3B.2. Extract to the project root, overwriting matching files.

## Calculation scope

- `engine/mechanics.py`: generation-aware defensive rules for Earth Eater (Ground immunity), Well-Baked Body (Fire immunity), Wind Rider (targeted wind move immunity), and Purifying Salt (Ghost damage ×0.5). Existing ability-bypass checks apply. These rules augment the existing rules only in an SV battle context; no shared JSON edits. Wind Rider does not block weather or Tailwind, and forced switching is not modeled. The move-class helpers use the SV slicing and wind lists, not newer Legends Z-A slicing classifications.
- Direct move power: Sharpness (slicing ×1.5), Rocky Payload (Rock ×1.5), Galvanize (converted damaging Normal moves ×1.2), Transistor (Electric ×1.3 in SV; ×1.5 in SwSh). Existing Dragon's Maw ×1.5 retained; the SV PokéAPI typographic apostrophe variant is now recognized. No terrain/trigger history, stat gains, or HP recovery are presumed.
- `engine/calculations.py`: shared Move Score and damage range paths pass explicit or snapshot-derived context through ability checks. Galvanize resolves type before effectiveness, STAB, held items, and Tera power floor. Conversion is idempotent; natural Tera Blast is eligible, active Tera Blast is not. Existing projected Weather Ball type overrides conversion. No stored move or Pokémon data is altered.
- The four Ruin abilities multiply the corresponding opposing effective stat by 0.75 in the two-participant model. Equal Ruin abilities do not affect one another. These field effects are not ordinary ability-bypass hit effects. The defensive stat used by Psyshock/Secret Sword is DEF; Body Press uses its raw DEF with Attack modifiers (Sword of Ruin does not reduce its offensive stat); Foul Play uses the target's raw ATK with the user's Attack modifiers, so a sole Tablets of Ruin user does not reduce its own Foul Play. No unrelated existing stage/rounding/Intimidate behavior is changed.
- `engine/notes.py`: existing defensive immunity and bypass explanations now recognize the new direct defensive rules; Wind Rider durability wording names the blocked attacks rather than implying full type immunity. Converted damaging move types are recognized by the incoming-move summary.

## Deferred

Purifying Salt status protection, priority protection, Mycelium Might, and Starmobile inherent status immunity are 3B.3b. Guard Dog Intimidate interaction and conditional guidance are 3B.3c. Guard Dog forced switching is description-only. Toxic Debris and Toxic Chain are guidance only, never assumed hazards or status, never strategy contributor counts. Recovery/boost triggers from Earth Eater, Well-Baked Body and Wind Rider are not assumed in calculations. Weather-dependent abilities and Protosynthesis belong to 3B.4 (confirmed sunlight in Weather Control only). No new UI or live battle tracking. Ability Information modeling-status display and other interface work remain for Phase 3C. General strategy tactical calibration remains for 3D.

## Verification

`python -m pytest -q` on the reconstructed installed 3B.2 baseline plus this patch: **336 passed, 1102 subtests passed** (21 new test cases). Tests cover explicit and snapshot contexts, generation isolation, all four new defensive rules and bypasses, both damage directions, new power effects, actual imported Orthworm/Bombirdier, Ruin exemptions/custom damage methods, Galvanize Tera interactions, Weather Ball override, recommendation display type, notes, and immutability. Interactive Flet rendering, live battle estimates, and comprehensive strategy-specific UAT remain untested. No data catalogs, UI, saved Journey schema, or assets modified.

## Mechanics references

- https://bulbapedia.bulbagarden.net/wiki/Slicing_move
- https://bulbapedia.bulbagarden.net/wiki/Wind_move
- https://bulbapedia.bulbagarden.net/wiki/Ignoring_Abilities
- https://bulbapedia.bulbagarden.net/wiki/Galvanize_(Ability)
- https://bulbapedia.bulbagarden.net/wiki/Tera_Blast_(move)
- https://bulbapedia.bulbagarden.net/wiki/Body_Press_(move)
- https://bulbapedia.bulbagarden.net/wiki/Tablets_of_Ruin_(Ability)
- https://bulbapedia.bulbagarden.net/wiki/Sword_of_Ruin_(Ability)
- https://bulbapedia.bulbagarden.net/wiki/Beads_of_Ruin_(Ability)
- https://bulbapedia.bulbagarden.net/wiki/Vessel_of_Ruin_(Ability)
