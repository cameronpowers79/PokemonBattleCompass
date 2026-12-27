# Phase 4E.3 — Gen VIII transfer targets in SV Team Planner

Extract over the installed Phase 4E.2 project. The SV planner now extends its native catalog with compatible final targets from the existing Galar Journey catalog, using the already-installed SV identity and supplemental battle references. The current catalog produces 50 additional choices in either Scarlet or Violet (including Duraludon, Eternatus, Zacian, Zamazenta and Galarian Weezing). Incompatible and already represented local targets are excluded. This is not a new DLC encounter catalog or an exhaustive transfer-species expansion.

Adding an imported target displays a Trade / HOME popup. Rows retain the SV typing, ability and move references, and explicitly selected SV TMs generate checklist quantities normally. No Galar capture locations, badge gates, evolution item requirements or learnsets are copied. The imported target has no local map or Current Objectives entry; it is marked acquired when a matching individual is saved in party/box. DLC encounters are outside the existing base-game scope.

UAT: Add Duraludon and Eternatus to Violet Team Planner; confirm popup and no map pin. Give Duraludon Dragon Claw (TM078) and check TM tracking. Save a matching imported Pokémon to My Team or My Box and confirm acquired status. Confirm an incompatible Galar target (e.g. Aegislash) is absent.

No reference JSON, artwork, or saved Journey schema changes. 37 unique targeted/baseline tests passed (3 new cases; no failures); native Flet popup and table rendering remain for UAT.
