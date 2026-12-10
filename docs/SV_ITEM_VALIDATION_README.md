# Scarlet/Violet held item validation

Install `data/item_validation_sv.json` in the project root. This is a plain sorted JSON array, matching the Sword/Shield validation contract. 176 names: 104 ordinary held items, 46 berries, 26 conditional auction items (compatible transferred species may be required). No `None` sentinel, matching existing validation file; the UI handles empty/no item separately.

Scope: base-game obtainable held items with gameplay relevance, including EV/friendship utility and held evolution items. Excludes DLC-only items, unobtainable legacy items, ordinary consumables, TMs, crafting supplies, and full shop inventories. This is a curated reference list, not an exhaustive enumeration of every inert bag object a Pokemon could carry. No acquisition or mechanics implementation and no UI wiring. Conditional auction entries are validation only, not claims of early availability.

Sources checked: https://www.serebii.net/scarletviolet/items.shtml ; https://samurai-gamers.com/pokemon-sv/all-held-items-list/ ; https://www.gamerguides.com/pokemon-scarlet-and-violet/guide/tips-and-tricks/items/where-to-get-all-hold-items ; https://psypokes.com/sv/items.php (search excerpts). Existing Compass spelling retained.

Validation: JSON round trip, sorted unique names, seven new base-game held items present, selected DLC-only and legacy items absent. Full engine suite not run because this standalone list is not wired into runtime yet.
