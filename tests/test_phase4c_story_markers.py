"""Badge-related printed map hotspots and the combined League popup."""
import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from engine.paldea_progress import BADGES
from engine.paldea_readiness import Progress
from engine.paldea_objectives import ObjectiveCatalog
from engine.paldea_story_markers import story_markers


class StoryMarkerTests(unittest.TestCase):
    def test_badge_coverage_and_unique_league(self):
        for game in ("Scarlet", "Violet"):
            markers = story_markers(game)
            self.assertEqual(len(markers), 19)
            self.assertEqual({m.badge_id for m in markers if m.category != "league"}, set(BADGES))
            self.assertEqual(len({m.point for m in markers}), 19)

    def test_gym_and_star_aces(self):
        markers = {m.badge_id:m for m in story_markers("Violet")}
        self.assertEqual((markers["cortondo"].names, markers["cortondo"].specialization,
                          markers["cortondo"].level_value), (("Katy",), "Bug", "15/66"))
        self.assertEqual((markers["medali"].specialization, markers["medali"].level_value), ("Normal", "36/66"))
        self.assertEqual((markers["segin"].level_value, markers["segin"].starmobile_level), ("21/66", 20))
        self.assertEqual(markers["caph"].specialization, "Fighting")

    def test_version_and_false_dragon(self):
        scarlet = {m.badge_id:m for m in story_markers("Scarlet")}
        violet = {m.badge_id:m for m in story_markers("Violet")}
        self.assertEqual(scarlet["quaking_earth"].names, ("Great Tusk",))
        self.assertEqual(scarlet["quaking_earth"].specialization, "Ground / Fighting")
        self.assertEqual(violet["quaking_earth"].names, ("Iron Treads",))
        self.assertEqual(violet["quaking_earth"].specialization, "Ground / Steel")
        self.assertEqual(violet["quaking_earth"].level_value, "45")
        self.assertEqual(violet["false_dragon"].names, ("Dondozo", "Tatsugiri"))
        self.assertEqual(violet["false_dragon"].level_value, "Dondozo 56 / Tatsugiri 57")

    def test_league_and_badge_status(self):
        league = story_markers("Violet")[-1]
        self.assertEqual([m.name for m in league.league_members], ["Rika", "Poppy", "Larry", "Hassel", "Geeta"])
        self.assertEqual([m.ace_level for m in league.league_members], [58,59,60,61,62])
        self.assertEqual([m.specialization for m in league.league_members],
                         ["Ground", "Steel", "Flying", "Dragon", "Mixed types (ace Tera: Rock)"])
        self.assertEqual(league.badge_status(frozenset(BADGES)), "Not tracked")
        katy = story_markers("Violet")[0]
        self.assertEqual(katy.badge_status(frozenset()), "Not Yet Earned")
        self.assertEqual(katy.badge_status(frozenset({"cortondo"})), "Earned")

    def test_hotspot_geometry_filter_and_dialog_status(self):
        from ui.components.paldea_map import PaldeaMap
        async def exercise():
            page = Mock(width=1100, height=900)
            catalog = ObjectiveCatalog("Violet")
            view = PaldeaMap(page, catalog=catalog, previews=(catalog.preview("pawmot"),),
                             progress=Progress())
            self.assertTrue(all(not h.visible for h in view.story_hotspots.values()))
            await view._size_changed(SimpleNamespace(width=600, height=600))
            self.assertEqual(len(view.story_hotspots), 19)
            katy = view.story_hotspots["cortondo"]
            self.assertAlmostEqual(katy.left + katy.width/2, 563/1960*600)
            self.assertAlmostEqual(katy.top + katy.height/2, 1461/1960*600)
            self.assertEqual(len(view.visible_marker_controls), 2)
            before = (view.selected_point, view.selected_ids, view.zoom_factor)
            await katy.on_click(None)
            d = view.detail_layer.controls[1].content
            self.assertEqual(d.content.controls[0].value, "Cortondo Gym")
            self.assertIn("Ace Level: 15/66", [getattr(x,"value",None) for x in d.content.controls[1].controls])
            self.assertEqual(d.content.controls[1].controls[-1].value, "Badge: Not Yet Earned")
            self.assertEqual(before, (view.selected_point, view.selected_ids, view.zoom_factor))
            view.update_progress(Progress(frozenset({"cortondo"}),1))
            await view.story_hotspots["cortondo"].on_click(None)
            self.assertEqual(view.detail_layer.controls[1].content.content.controls[1].controls[-1].value, "Badge: Earned")
            view.update_progress(Progress())
            await view.story_hotspots["cortondo"].on_click(None)
            self.assertEqual(view.detail_layer.controls[1].content.content.controls[1].controls[-1].value, "Badge: Not Yet Earned")
            view.filter_id="items"; view._refresh()
            self.assertFalse(view.visible_marker_controls)
            self.assertEqual(len(view.story_hotspots),19)
            await view.story_hotspots["pokemon_league"].on_click(None)
            d = view.detail_layer.controls[1].content
            self.assertEqual(d.content.controls[0].value, "Pokémon League")
            self.assertEqual([x.controls[1].controls[0].value for x in d.content.controls[1].controls[:-1]],
                             ["Rika", "Poppy", "Larry", "Hassel", "Geeta"])
            await view._expand(None)
            large = page.show_dialog.call_args.args[0].content.content.controls[0].controls[-1].on_click.__self__
            self.assertTrue(large.expanded)
            self.assertEqual(large.story_game,"Violet")
            self.assertEqual(len(large.story_hotspots),19)
        asyncio.run(exercise())

    def test_versioned_art_and_fallback(self):
        from ui.components.paldea_map import PaldeaMap
        from ui.constants import ASSETS_DIR
        view = PaldeaMap(Mock(), story_game="Scarlet")
        markers = {m.badge_id:m for m in view.story_opponents}
        expected = ASSETS_DIR / "raw/pokesprite/pokemon-gen9/giacomo-scarlet-texture.png"
        with patch("ui.components.paldea_map.asset_exists", side_effect=lambda p: Path(p)==expected):
            art = view._story_art(markers["segin"], "Giacomo")
            self.assertTrue(art.src.endswith("giacomo-scarlet-texture.png"))
            # A missing texture yields a neutral fallback, not a wrong-version image.
            fallback = view._story_art(markers["cortondo"], "Katy")
            self.assertFalse(hasattr(fallback,"src"))


if __name__ == "__main__":
    unittest.main()
