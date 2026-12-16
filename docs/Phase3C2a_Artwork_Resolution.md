# Phase 3C.2a — Artwork and form resolution

Install over Phase 3C.2, preserving local asset directories. No image assets are included.

- The current Gen IX inventory contains separate Scarlet and Violet portraits for Clavell, Eri, Giacomo, Mela, Nemona and Ortega. The selected game determines the exact filename; a missing version-specific portrait never falls back to the other version. Other trainers retain the common filename. Penny is also the Cassiopeia fallback.
- Battle Compass and Gen IX My Team share form-aware artwork lookup. Lycanroc defaults to Midday; explicit Midday, Midnight and Dusk use the installed underscore filenames. Sawsbuck and Deerling use season-specific filenames (Spring default when unspecified). Toxtricity uses explicit form, then known Nature, then Amped for artwork only; the Gen VIII identity/legality resolver is unchanged. Existing Gen VIII Amped and Low Key textures are reused before their sprites. A missing explicit form is not replaced by another form.
- Female artwork is searched before the ordinary Gen IX texture when Gender is Female. Distinct Indeedee, Meowstic and Oinkologne gender forms are handled without substituting the other gender.
- Added Form metadata to eight existing Scarlet/Violet opponent records: both Ryme Toxtricity encounters, four Nemona Midday Lycanroc encounters, Tyme's Midday Lycanroc and Miriam's Autumn Sawsbuck. No names, roster ordering, levels, moves, or stats changed. Existing saved battle selections continue using their original names.
- Opponent Card uses an empty 150x150 artwork placeholder when no correct art exists rather than constructing an Image with an empty source.
- Verified all 304 raw SV opponent records against the new Gen IX archive and the previously supplied Gen VIII artwork inventory. All resolve to existing files. All 12 version-specific trainer portraits exist. Archive files are not redistributed.
- This batch does not remove the temporary standalone Tera panel or restore Full Analysis/Recommendation Card functionality; the agreed checkbox column belongs to 3C.3. Native Flet rendering requires local UAT.
