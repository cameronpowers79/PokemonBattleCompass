"""Headless presentation contract tests; no native Flet render claimed."""
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from tests.test_phase3c1_battle_selection import BattleCompassView
mod = BattleCompassView._build_opponent_card.__globals__
from ui.viewmodels.battle_compass_vm import load_reference_data
from engine.tera_selection import BattleTeraSelection, battle_snapshot
from ui.gen9_battle_art import battle_art_candidates

@pytest.fixture(scope='module')
def refs():
    return load_reference_data('Violet')

@pytest.fixture
def view(refs):
    v=BattleCompassView.__new__(BattleCompassView)
    v.app_state=SimpleNamespace(game='Violet',team_strategy='strongest_matchup')
    v.page=Mock();v.opponents=refs['opponents'];v.selected_starter='Fuecoco';v._refresh_starter_filter()
    v.moves_data=refs['moves_data'];v.move_lookup={m['Move']:m for m in v.moves_data}
    v.ability_rules=refs['ability_rules'];v.ability_descriptions={}
    v.items=refs['items'];v.team_data=[];v.tera_selection=BattleTeraSelection()
    v._pokemon_asset=Mock(return_value='');v._trainer_asset=Mock(return_value='')
    return v

def test_all_postgame_labels_and_story_disambiguation(view):
    trainers=['Katy','Brassius','Iono','Kofu','Larry','Ryme','Tulip','Grusha','Giacomo','Mela','Atticus','Ortega','Eri']
    for trainer in trainers:
        view.selected_trainer=trainer
        labels=view._battle_names()
        assert any(x.endswith(' (PG)') for x in labels)
        assert all('(Battle ' not in x for x in labels)
    view.selected_trainer='Arven'
    assert {'Poco Path (Battle 1)','Poco Path (Battle 2)'} <= set(view._battle_names())

@pytest.mark.parametrize('old,new',[('Artazon Gym (Battle 1)','Artazon Gym'),('Artazon Gym (Battle 2)','Artazon Gym (PG)')])
def test_saved_preview_labels_migrate(view,old,new):
    view.selected_trainer='Brassius';view.selected_battle=old;view.selected_opponent_name='Sudowoodo';view._sync_dropdowns=Mock()
    view._initialize_selections()
    assert view.selected_battle==new
    assert view._selected_opponent()['BattleOrder']==(2 if new.endswith('(PG)') else 1)

def test_ace_card_displays_actual_level_active_type_and_no_fake_threat(view, monkeypatch):
    view.selected_trainer='Brassius'; view.selected_battle='Artazon Gym';view._refresh_battle_opponents();view.selected_opponent_name='Sudowoodo'
    raw=view._selected_opponent(); foe=battle_snapshot(raw,'Violet',active=True)
    card=Mock();monkeypatch.setitem(mod,'OpponentCard',card)
    view._build_opponent_card(foe,show_threat=False)
    args=card.call_args.kwargs
    assert args['pokemon_name']=='Sudowoodo' and args['level']==raw['Level']==17
    assert args['type_badges']==[('Grass','gen9_type_badges/grass-tera.png')]
    assert args['show_threat'] is False and args['gen9'] is True
    assert raw['Type1']=='Rock'
    assert all(m['BadgeSrc'].startswith('gen9_type_badges/') for m in args['opponent_moves'])

def test_dynamic_opponent_moves(view,monkeypatch):
    card=Mock();monkeypatch.setitem(mod,'OpponentCard',card)
    for trainer, name, move, type_ in [('Dendra','Tauros (Paldea Blaze)','Raging Bull','Fire'),('Larry','Oricorio (Pom-Pom)','Revelation Dance','Electric')]:
        view.selected_trainer=trainer
        raw=next(x for x in view.filtered_opponents if x['Trainer']==trainer and x['Pokemon']==name)
        view._build_opponent_card(battle_snapshot(raw,'Violet',active=bool(raw.get('TeraType'))),show_threat=False)
        assert next(m for m in card.call_args.kwargs['opponent_moves'] if m['Move']==move)['Type']==type_

def test_tera_callbacks_select_one_member_and_recompute(view):
    view.team_data=[{'MemberID':'a','Pokemon':'Pikachu','TeraType':'Water'}, {'MemberID':'b','Pokemon':'Pikachu','TeraType':'Grass'}]
    view.tera_selection.sync('Violet','Brassius','Artazon Gym',view.team_data,battle_order=1)
    view._refresh_results=Mock()
    view._handle_tera_change('a',True); assert view.tera_selection.member_id=='a'
    view._handle_tera_change('b',True); assert view.tera_selection.member_id=='b'
    view._handle_tera_change('a',False); assert view.tera_selection.member_id=='b'
    view._handle_tera_change('b',False); assert view.tera_selection.member_id is None
    assert view._refresh_results.call_count==4

@pytest.mark.parametrize('name,filename',[('Tauros (Paldea Aqua)','tauros_paldea_aqua-texture.png'),('Oricorio (Pom-Pom)','oricorio_pom_pom-texture.png'),('Segin Starmobile','segin_starmobile-texture.png'),('Iron Treads','iron_treads-texture.png'),('Lycanroc (Midnight)','lycanroc-midnight-texture.png'),('Oinkologne (Female)','oinkologne-female-texture.png')])
def test_form_art_candidates(name,filename):
    assert filename in battle_art_candidates(name)

def test_no_recommendation_keeps_opponent_card(view, monkeypatch):
    view.selected_trainer='Brassius'; view.selected_battle='Artazon Gym';view._refresh_battle_opponents();view.selected_opponent_name='Sudowoodo'
    view._weather_state_battle=(view.selected_trainer,view.selected_battle);view.current_weather=None
    view.results_host=SimpleNamespace(content=None)
    view._build_opponent_card=Mock(return_value='opponent')
    view._build_no_recommendation_state=Mock(return_value='empty')
    view._build_full_analysis=Mock(return_value='analysis')
    monkeypatch.setitem(mod,'ft',SimpleNamespace(Column=lambda controls,**kw:controls))
    view._refresh_results()
    assert view.results_host.content==['opponent','empty','analysis']
    assert view._build_opponent_card.call_args.kwargs=={'show_threat':False}
    assert view._build_opponent_card.call_args.args[0]['Level']==17
