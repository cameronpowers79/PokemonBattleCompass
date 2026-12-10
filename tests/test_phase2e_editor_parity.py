"""Phase 2E headless behavior tests: real catalog + actual view callbacks.

Flet is optional for CI. The small fake UI below captures dialog controls and
callbacks without implying that desktop/mobile rendering was exercised.
"""
import asyncio
import importlib.util
import json
import sys
from copy import deepcopy
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

import pytest

from engine.gen9_editor_validation import move_verified, unverified_changes
from engine.gen9_evolution_info import evolution_steps
from engine.gen9_team_fields import load_species_types
from engine.party_box_identity import reordered_party

# Retain the exact imported module instances when the optional dependency is absent.
from contextlib import nullcontext
context = (patch.dict(sys.modules, {'flet': ModuleType('flet'), 'flet_datatable2': ModuleType('flet_datatable2')})
           if importlib.util.find_spec('flet') is None else nullcontext())
with context:
    from ui.views.gen9_team_view import Gen9TeamView
    from ui.views.my_team_view import MyTeamView
    from ui.components import party_box_actions, move_override_dialog, item_recommendation_dialogs, evolution_dialogs
    from ui.views import gen9_team_view

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'

@pytest.fixture(scope='module')
def catalog():
    return json.loads((DATA / 'learnsets_sv.json').read_text(encoding='utf-8'))['pokemon']

@pytest.fixture(scope='module')
def families():
    return json.loads((DATA / 'journey_pokemon.json').read_text(encoding='utf-8'))


def record(name, id, **fields):
    return {'Pokemon': name, 'MemberID': id, 'Gender': 'Male', 'Nature': 'Hardy',
            'Level': 30, 'TeraType': 'Fire', **fields}


def test_move_routes_exclusions_and_form_specific_lookup(catalog):
    assert move_verified(record('Meowscarada','m'), 'Flower Trick', catalog)
    assert move_verified(record('Abomasnow','a'), 'Ice Punch', catalog)
    assert not move_verified(record('Abomasnow','a'), 'Grassy Glide', catalog)
    assert not move_verified(record('Alomomola','a'), 'Mirror Coat', catalog)
    assert move_verified(record('Alomomola','a'), 'Endure', catalog)  # egg + TM
    assert move_verified(record('Rotom Heat','r'), 'Overheat', catalog)
    assert not move_verified(record('Rotom Wash','r'), 'Overheat', catalog)
    assert not move_verified(record('Galarian Weezing','w'), 'Strange Steam', catalog)
    male, female = catalog['indeedee-male'], catalog['indeedee-female']
    distinct = next(m for m in male['moves'] if move_verified(record('Indeedee Male','m'),m,catalog)
                    and not move_verified(record('Indeedee Female','f', Gender='Female'),m,catalog))
    assert move_verified(record('Indeedee','m'), distinct, catalog)
    assert not move_verified(record('Indeedee','f',Gender='Female'), distinct, catalog)


def test_warning_identity_survives_reorder_and_unbox(catalog):
    a = record('Galarian Weezing','a',Move1='Strange Steam')
    b = record('Goodra','b',Move1='Splash')
    c = record('Goodra','c',Move1='Dragon Pulse')
    assert unverified_changes([c,b,a],[a,b],[c],catalog) == []
    edited = deepcopy(a); edited['Move1'] = 'Toxic'
    assert unverified_changes([c,b,edited],[a,b],[c],catalog) == [(2,'Galarian Weezing','Toxic')]
    renamed = deepcopy(b); renamed['Pokemon'] = 'Salazzle'
    assert unverified_changes([renamed],[b],[],catalog) == [(0,'Salazzle','Splash')]


class Control:
    def __init__(self, *args, **kwargs):
        if args:
            self.value = args[0]
            self.content = args[0]
            self.controls = args[0] if isinstance(args[0],list) else []
        self.__dict__.update(kwargs)
    def update(self): pass

class Enum:
    def __getattr__(self, key): return key

FAKE_FT = SimpleNamespace(**{name: Control for name in ('Text','Row','Column','Container','Button','IconButton','AlertDialog','Icon','Image','Control','Stack','Animation')},
    **{name: Enum() for name in ('Icons','FontWeight','MainAxisAlignment','CrossAxisAlignment','ScrollMode','AnimationCurve','Colors','Alignment','ClipBehavior','BoxFit','TextAlign')},
    Border=SimpleNamespace(all=lambda *args: args), Padding=SimpleNamespace(symmetric=lambda **kwargs:kwargs))

class Page:
    def __init__(self): self.dialog = None; self.tasks = []; self.closed = 0
    def show_dialog(self, dialog): self.dialog = dialog
    def pop_dialog(self): self.dialog = None; self.closed += 1
    def update(self): pass
    def run_task(self, fn, *args): self.tasks.append((fn,args))


def test_shared_popup_methods_and_exact_override_text(monkeypatch):
    for name in ('_show_evolution_choice_dialog','_request_evolution_option','_show_evolution_celebration',
                 '_show_next_save_evolution_prompt','_show_everstone_evolution_reminder',
                 '_open_item_recommendations','_build_item_recommendation_card',
                 '_request_add_recommended_item_to_pokemon','_show_held_item_added_dialog',
                 '_show_reorder_party_dialog','_show_party_management_dialog'):
        assert getattr(Gen9TeamView,name) is getattr(MyTeamView,name), name
    monkeypatch.setattr(move_override_dialog,'ft',FAKE_FT)
    page = Page()
    def keep(event): pass
    move_override_dialog.show_unverified_move_dialog(page,[(0,'Goodra','Splash')],keep)
    assert page.dialog.title.value == 'Move Could Not Be Verified'
    assert [x.content for x in page.dialog.actions] == ['Go Back','Keep Move']
    assert page.dialog.actions[-1].on_click is keep
    assert page.dialog.content.controls[1].value == '• Goodra: Splash'


def test_reorder_dialog_apply_and_cancel(monkeypatch):
    monkeypatch.setattr(party_box_actions,'ft',FAKE_FT)
    class Harness(party_box_actions.PartyBoxActions):
        def __init__(self):
            self.page = Page(); self.working_team = [record('Goodra','1'),record('Goodra','2'),record('Goodra','3')]; self.refreshes=0
        def _party_management_artwork(self, pokemon): return Control(pokemon['MemberID'])
        def _refresh_after_box_action(self): self.refreshes += 1
    view = Harness()
    original = view.working_team[:]
    view._show_reorder_party_dialog()
    dialog = view.page.dialog
    host = dialog.content.content
    host.content.controls[1].content.controls[-1].on_click(None)  # first Down
    assert view.working_team == original
    dialog.actions[0].on_click(None)
    assert view.working_team == original and view.refreshes == 0
    view._show_reorder_party_dialog()
    dialog = view.page.dialog
    dialog.content.content.content.controls[1].content.controls[-1].on_click(None)
    dialog.actions[-1].on_click(None)
    assert [r['MemberID'] for r in view.working_team] == ['2','1','3']
    assert view.working_team[1] is original[0] and view.refreshes == 1
    with pytest.raises(ValueError): reordered_party(original,[0,0,1])


def test_unboxing_invokes_scroll_only_after_success():
    class Harness(party_box_actions.PartyBoxActions):
        def __init__(self):
            self.working_team = [record('Goodra','1')]; self.working_box=[record('Goodra','2')]
            self.pending_box_index=0; self.pending_swap_party_index=None; self.page=Page(); self.events=[]
        def _refresh_after_box_action(self): self.events.append('refresh')
        def _after_box_retrieval(self): self.events.append('scroll')
    view=Harness(); view._confirm_move_to_open_slot(None)
    assert view.events == ['refresh','scroll']
    view._confirm_move_to_open_slot(None)
    assert view.events == ['refresh','scroll']
    assert [r['MemberID'] for r in view.working_team]==['1','2']
    view=Harness(); view.working_team=[record('Goodra',str(i)) for i in range(6)]
    view.pending_swap_party_index=2; view._confirm_box_party_swap(None)
    assert view.events == ['refresh','scroll']


def build_view(catalog, families):
    view=Gen9TeamView.__new__(Gen9TeamView)
    view.page=Page(); view.status=Control(''); view.selected=0; view.show_box=False
    view.learnsets=catalog; view.evolution_families=families
    view.species_types=load_species_types(DATA)
    view.item_options=['None','Charcoal','Leftovers']; view.ability_options=['Hydration','Corrosion']
    view.move_options=['Dragon Pulse','Splash','Toxic','Strange Steam']
    view.party=[record('Goodra','a',Move1='Dragon Pulse',Ability='Hydration')]; view.box=[]
    view.saved_party=deepcopy(view.party); view.saved_box=[]
    view._render=lambda:None; view._pending_save_evolution_prompts=[]
    class State:
        calls=0
        async def save_gen9_tracker(self,team,box):
            self.calls+=1; self.team_data=deepcopy(team); self.box_data=deepcopy(box); return True
    view.app_state=State()
    return view


def test_sv_save_blocks_typos_and_requires_override(monkeypatch,catalog,families):
    view=build_view(catalog,families); warnings=[]
    monkeypatch.setattr(gen9_team_view,'show_unverified_move_dialog',lambda page,rows,keep:warnings.append((rows,keep)))
    view.party[0]['Move1']='Dragon Pluse'
    asyncio.run(view._save()); assert view.app_state.calls==0 and 'Invalid move selection' in view.status.value
    view.party[0]['Move1']='Splash'; view.party[0]['Ability']='Hydratoin'
    asyncio.run(view._save()); assert view.app_state.calls==0 and 'Invalid Ability selection' in view.status.value
    view.party[0]['Ability']='Hydration'
    asyncio.run(view._save()); assert view.app_state.calls==0 and warnings[-1][0]==[(0,'Goodra','Splash')]
    asyncio.run(warnings[-1][1]()); assert view.app_state.calls==1 and view.saved_party[0]['Move1']=='Splash'
    view.party[0]['Level']=31; asyncio.run(view._save()); assert view.app_state.calls==2 and len(warnings)==1


def test_sv_evolution_only_prompts_pure_level_thresholds_and_preserves_tera(catalog,families):
    known,steps=evolution_steps(families,'Hoppip')
    assert known and steps[0]['method']=='level' and steps[0]['level']==18
    assert evolution_steps(families,'Finizen')[1][0]['method']=='union_circle_level'
    assert not evolution_steps(families,'Salandit','Male')[1]
    assert evolution_steps(families,'Salandit','Female')[1][0]['level']==33
    view=build_view(catalog,families)
    view.saved_party=[record('Varoom','a',Level=39),record('Goodra','b')]
    view.party=[deepcopy(view.saved_party[1]),record('Varoom','a',Level=40)]
    prompts=view._collect_save_evolution_prompts(); assert len(prompts)==1 and prompts[0]['row_index']==1
    view._refresh_after_box_action=lambda:None; events=[]
    view._show_evolution_celebration=lambda *args:events.append(args)
    view._apply_evolution_to_editor(1,'Varoom','Revavroom',deepcopy(view.party[1]))
    assert view.party[1]['Pokemon']=='Revavroom' and view.party[1]['TeraType']=='Fire'
    assert view.party[1]['MemberID']=='a' and view.party[1]['Type1']=='Steel' and len(events)==1
    assert view.saved_party[0]['Pokemon']=='Varoom'


def test_item_target_tracks_member_id_and_boxed_records_are_read_only(catalog,families):
    view=build_view(catalog,families)
    view.saved_party=[record('Goodra','a',**{'Held Item':'Charcoal'}),record('Goodra','b')]
    view.saved_box=[record('Goodra','c')]
    view.party=[deepcopy(view.saved_party[1]),deepcopy(view.saved_party[0])]; view.box=deepcopy(view.saved_box)
    view._recommendation_target_source='party'; view._recommendation_target_index=0
    assert view._recommendation_target_record()['MemberID']=='a'
    view._refresh_after_box_action=lambda:None; view._show_held_item_added_dialog=lambda *a:None
    view._apply_recommended_item_to_working_record('Leftovers')
    assert view.party[1]['Held Item']=='Leftovers' and view.saved_party[0]['Held Item']=='Charcoal'
    view._recommendation_target_source='box'; view._recommendation_target_index=0
    assert view._recommendation_target_record() is None


def test_item_replace_dialog_and_evolution_dialog_callbacks(monkeypatch,catalog,families):
    monkeypatch.setattr(item_recommendation_dialogs,'ft',FAKE_FT)
    monkeypatch.setattr(evolution_dialogs,'ft',FAKE_FT)
    view=build_view(catalog,families)
    view.party=[record('Varoom','a',Level=40,**{'Held Item':'Charcoal'})]
    view.saved_party=deepcopy(view.party)
    view._recommendation_target_source='party'; view._recommendation_target_index=0
    view._pending_recommended_item=None; view._refresh_after_box_action=lambda:None
    view._request_add_recommended_item_to_pokemon(None,'Leftovers')
    dialog=view.page.dialog
    assert dialog.title.value=='Replace Charcoal?'
    assert [b.content for b in dialog.actions]==['Cancel','Replace Item']
    dialog.actions[0].on_click(None)
    assert view.party[0]['Held Item']=='Charcoal'
    view._request_add_recommended_item_to_pokemon(None,'Leftovers')
    view.page.dialog.actions[-1].on_click(None)
    assert view.party[0]['Held Item']=='Leftovers' and view.saved_party[0]['Held Item']=='Charcoal'
    assert view.page.dialog.title.value=='Held Item Added'
    view.page.pop_dialog()
    view._show_evolution_celebration=lambda *args: None
    view._request_detail_evolution()
    assert view.page.dialog.title.value=='Ready to evolve?'
    assert [b.content for b in view.page.dialog.actions]==['Not Yet','Evolve!']
    view.page.dialog.actions[-1].on_click(None)
    assert view.party[0]['Pokemon']=='Revavroom' and view.saved_party[0]['Pokemon']=='Varoom'


def test_changed_move_cannot_bypass_warning_by_boxing(monkeypatch,catalog,families):
    view=build_view(catalog,families)
    extra=record('Goodra','b',Move1='Dragon Pulse')
    view.party.append(deepcopy(extra)); view.saved_party.append(deepcopy(extra))
    view.party[0]['Move1']='Splash'; view.box.append(view.party.pop(0))
    warnings=[]
    monkeypatch.setattr(gen9_team_view,'show_unverified_move_dialog',lambda page,rows,keep:warnings.append((rows,keep)))
    asyncio.run(view._save()); assert view.app_state.calls==0 and warnings[-1][0][0][1:] == ('Goodra','Splash')
    asyncio.run(warnings[-1][1]()); assert view.app_state.calls==1 and view.saved_box[0]['Move1']=='Splash'


# Phase 2E follow-up: shared action colors and live dirty state.
def test_shared_team_action_button_styles(monkeypatch):
    fake = SimpleNamespace(Button=Control, ButtonStyle=Control, Icons=Enum(), ControlState=Enum())
    monkeypatch.setattr(party_box_actions, 'ft', fake)
    assert Gen9TeamView._team_action_button is MyTeamView._team_action_button
    view = party_box_actions.PartyBoxActions()
    callback = lambda e: None
    for action, icon, active, inactive in (
        ('add', 'ADD_ROUNDED', '#4DA56A', '#315F42'),
        ('manage', 'ARCHIVE_OUTLINED', '#73508A', '#4B355A'),
        ('save', 'SAVE_OUTLINED', party_box_actions.PRIMARY_BLUE, '#355E99'),
        ('discard', 'UNDO_ROUNDED', '#8B5A5A', '#553A3A'),
    ):
        button = view._team_action_button(action, callback, disabled=True)
        assert button.disabled and button.on_click is callback and button.icon == icon
        assert button.style.bgcolor == {'DEFAULT':active, 'DISABLED':inactive}
        assert button.style.color == {'DEFAULT':party_box_actions.TEXT_PRIMARY, 'DISABLED':'#B8C1CF'}
        assert button.style.icon_color == button.style.color
        assert button.style.elevation == {'DEFAULT':1, 'DISABLED':0}


def test_gen9_editor_dirty_buttons_follow_edits_and_reverts(catalog, families, monkeypatch):
    view = build_view(catalog, families)
    view.save_button = Control(disabled=True)
    view.discard_button = Control(disabled=True)
    view._table_change(0, 'Level', '31')
    assert view.has_unsaved_changes
    assert not view.save_button.disabled and not view.discard_button.disabled
    view._table_change(0, 'Level', '30')
    assert not view.has_unsaved_changes
    assert view.save_button.disabled and view.discard_button.disabled
    monkeypatch.setattr(view, '_suggestions', lambda *args: [])
    view._reference_change('Move1', Control(value='Splash'), view.party[0], 0)
    assert not view.save_button.disabled and not view.discard_button.disabled
    view._reference_change('Move1', Control(value='Dragon Pulse'), view.party[0], 0)
    assert view.save_button.disabled and view.discard_button.disabled
