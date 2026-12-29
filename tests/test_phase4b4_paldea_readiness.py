"""Targeted Gen IX access, risk, catching, and map progression contract."""
import asyncio
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from engine.paldea_objectives import ObjectiveCatalog
from engine.paldea_progress import BADGES, TITANS, SQUADS
from engine.paldea_readiness import Progress, SourceRequirements, access_status, assess


class ReadinessTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = ObjectiveCatalog("Violet")
        cls.glimmet = cls.catalog.preview("glimmora").markers[0]

    def test_risk_thresholds(self):
        for level, expected in [(21,"high"),(22,"caution"),(27,"caution"),(28,"low"),(100,"low")]:
            with self.subTest(level=level):
                self.assertEqual(assess(self.glimmet, Progress(party_levels=(level,))).risk, expected)
        self.assertEqual(assess(self.glimmet,Progress()).risk,"unknown")
        pachi=self.catalog.preview("pachirisu_sv").markers[0]
        self.assertEqual(assess(pachi,Progress(party_levels=(100,))).risk,"low")
        self.assertEqual(assess(replace(pachi,encounter_levels=None),Progress(party_levels=(100,))).risk,"low")
        self.assertEqual(assess(replace(pachi,location_id="south_province",encounter_levels=None),
                                Progress(party_levels=(100,))).risk,"unknown")

    def test_party_source(self):
        state=SimpleNamespace(paldea_badges=frozenset({"open_sky"}), earned_badges=1,
                              team_data=[{"Level":18},{"Level":22},{"Level":True},{"Level":None}],
                              box_data=[{"Level":100}])
        p=Progress.from_state(state)
        self.assertEqual(p.average_level,20)
        self.assertEqual(p.catch_cap,25)

    def test_access_independent_of_risk(self):
        req=SourceRequirements(True,("swim",))
        m=replace(self.glimmet, requirements=req)
        p=Progress(party_levels=(100,))
        self.assertEqual(assess(m,p).access,"unavailable")
        self.assertEqual(assess(m,p).risk,"low")
        self.assertEqual(assess(m,replace(p,badges=frozenset({"open_sky"}))).access,"available")
        self.assertEqual(assess(self.glimmet,p).access,"unverified")
        self.assertEqual(assess(self.glimmet,replace(p,badges=frozenset(TITANS))).access,"available")

    def test_catch_not_lock(self):
        for badges, word in [(0,"All"),(1,"Some"),(8,"")]:
            p=Progress(frozenset(TITANS),badges,(100,))
            result=assess(self.glimmet,p)
            self.assertEqual(result.access,"available")
            self.assertTrue(result.catch_note.startswith(word))
            if badges==8:self.assertEqual(result.catch_note,"")
        # Legacy required_badge metadata for Pokémon is not an access lock.
        m=self.catalog.preview("baxcalibur").markers[0]
        self.assertEqual(m.requirements.gym_badges,0)

    def test_story_flags(self):
        orth=self.catalog.preview("orthworm").markers[0]
        self.assertEqual(assess(orth,Progress()).access,"unavailable")
        self.assertEqual(assess(orth,Progress(frozenset({"lurking_steel"}))).access,"unverified")
        req=SourceRequirements(True,story_flags=("area_zero_unlocked",))
        self.assertEqual(access_status(req,Progress())[0],"unavailable")
        self.assertEqual(access_status(req,Progress(frozenset(BADGES),8))[0],"unverified")
        self.assertEqual(access_status(req,Progress(frozenset(TITANS.keys() | SQUADS.keys()),8))[0],"unverified")
        self.assertEqual(access_status(req,Progress(frozenset(BADGES),8,story_flags=frozenset({"area_zero_unlocked"})))[0],"available")
        shrine=SourceRequirements(True,story_flags=("shrine_wo-chien_eight_stakes",))
        self.assertEqual(access_status(shrine,Progress(frozenset(BADGES),8))[0],"unverified")

    def test_item_requirements_and_source_specific_encounters(self):
        item={"id":"sample","name":"Sample item","Game":["Violet"],"sources":[
            {"method":"shop","map_locations":["cascarrafa"],"required_gym_badges":4,"traversal_verified":True},
            {"method":"fixed_pickup","map_locations":["asado_desert"],"traversal_verified":True,"required_traversal":["climb"]}]}
        c=ObjectiveCatalog("Violet",item_rows=[item])
        state={"item_objectives":[{"id":"sample","quantity_required":1,"quantity_obtained":0}]}
        m,n=c.pending(state)[0].markers
        self.assertEqual(assess(m,Progress(gym_badges=3)).access,"unavailable")
        self.assertEqual(assess(m,Progress(gym_badges=4)).access,"available")
        self.assertEqual(assess(n,Progress(gym_badges=8)).access,"unavailable")
        self.assertEqual(assess(n,Progress(frozenset({"false_dragon"}))).access,"available")
        a,b=self.catalog.preview("farigiraf").markers
        self.assertEqual(a.encounter_levels,(22,29))
        self.assertEqual(b.encounter_levels,(25,25))

    def test_map_in_place_progress_filters_and_expansion(self):
        import flet as ft
        from ui.components.paldea_map import PaldeaMap
        async def exercise():
            page=Mock(width=1100,height=900)
            view=PaldeaMap(page,previews=(self.catalog.preview("orthworm"),self.catalog.preview("glimmora")),
                           progress=Progress(party_levels=(20,)))
            with patch.object(ft.InteractiveViewer,"_invoke_method",new_callable=AsyncMock):
                await view._size_changed(SimpleNamespace(width=600,height=600))
                view.filter_id="unavailable";view._refresh()
                self.assertEqual({m.title for ms in view.groups.values() for m in ms},{"Orthworm"})
                view.update_progress(Progress(frozenset(TITANS),2,(30,)))
                self.assertFalse(view.groups)
                view.filter_id="available";view._refresh()
                self.assertEqual({m.title for ms in view.groups.values() for m in ms},{"Orthworm","Glimmora"})
                self.assertEqual(len(view.previews),2)
                self.assertTrue("30.0" in view.progress_summary.value)
                self.assertEqual(view.zoom_slider.value,1)
                self.assertEqual(view.viewport.controls[1].content.controls[0].value,"Zoom")
                await view._expand(None)
                dialog=page.show_dialog.call_args.args[0]
                large=dialog.content.content.controls[0].controls[-1].on_click.__self__
                self.assertEqual(large.progress,view.progress)
                self.assertEqual(large.filter_id,"available")
        asyncio.run(exercise())

    def test_badge_callback_tracks_earn_and_undo(self):
        from ui.views.gen9_journey_view import build_paldea_journey
        state=SimpleNamespace(game="Violet",paldea_badges=frozenset(),earned_badges=0,team_data=[{"Level":22}])
        async def save(badge,earned):
            state.paldea_badges=(state.paldea_badges|{badge}) if earned else (state.paldea_badges-{badge})
            return True
        state.set_paldea_badge=save
        seen=[]
        page=Mock()
        root=build_paldea_journey(page,state,[],on_progress_changed=lambda:seen.append(Progress.from_state(state)))
        tiles=[tile.controls[0].controls for card in root.content.controls[3].controls for tile in card.content.controls[2].controls]
        _, button, undo=next(t for t in tiles if t[1].data[0]=="lurking_steel")
        async def exercise():
            await button.on_click(SimpleNamespace(control=button))
            self.assertFalse(seen)
            dialog=page.show_dialog.call_args.args[0]
            await dialog.on_dismiss(None)
            self.assertIn("lurking_steel",seen[-1].badges)
            await undo.on_click(SimpleNamespace(control=undo))
            self.assertNotIn("lurking_steel",seen[-1].badges)
        asyncio.run(exercise())
