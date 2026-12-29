# Phase 4F.5 — Next Milestone

Install over the accepted 4F.3 Material Locator patch (which completed the
4F.3/4F.4 scope in the original roadmap).

Pokémon Details now includes a concise Next Milestone line immediately below
the existing evolution guidance in both generations, for party and boxed
Pokémon. Like the other details, it reflects the saved record; Save Team
after editing a level, species, item or moves. No automated evolution,
moveset change, stat change or Journey schema change is made.

## Behavior

- Read the active generation's actual current-species/form learnset.
- Select the earliest future verified level-up move not already in the saved
  four move slots. Exclude TM/TR, egg, tutor, evolution-only and past moves.
- If an applicable, predictable future level evolution comes first, display
  "Next Milestone: Evolution". The existing guidance supplies the details.
- At a tie, display all moves due at that level plus Evolution.
- Only future evolution thresholds are considered. Holding Everstone removes
  the evolution candidate. A declined or delayed evolution never blocks
  later learnset milestones. Do not predict an exact level for requirements
  such as items, friendship, weather, Union Circle or move usage.
- Gender-gated levels are included only for known eligible gender. Branches
  that are determined by stats or nature (Tyrogue and Toxel) still count.
- No future predictable event: "Next Milestone: None".
- Incomplete or ambiguous references with differing next moves: "Next
  Milestone: Unavailable". No fallback to another game's learnset.

Example: Gible at Lv. 23 shows Evolution. If still Gible at Lv. 24,
it shows Level 25 - Learns Bite. If evolved into Gabite instead, it shows
Level 27 - Learns Bite. Everstone at Lv. 23 skips the evolution placeholder.

Targeted engine and actual Flet detail-card construction tests cover both
generations, including the merged SV learnset, current form, same-level
events, withheld evolution, known moves, missing data, and level 100.
Native Windows rendering is not yet verified.

Following roadmap batch: 4F.6 starter beginning moveset verification.
