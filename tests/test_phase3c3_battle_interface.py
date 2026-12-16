"""Saved tracker -> shared battle UI integration (headless controls)."""
from copy import deepcopy
from types import SimpleNamespace as NS
from unittest.mock import Mock, AsyncMock
import asyncio
import pytest
from tests.test_phase3c2_opponent_presentation import view, refs
from tests.test_phase3c1_battle_selection import BattleCompassView
FullAnalysis = BattleCompassView._build_full_analysis.__globals__["FullAnalysis"]
from ui.viewmodels.battle_compass_vm import build_battle_compass_view_model, prepare_sv_battle_party
from engine.tera_selection import BattleTeraSelection
from engine.battle_context import is_tera_active
from engine.strategy_definitions import RECOMMENDER_STRATEGY_IDS


@pytest.fixture
def party():
    common=dict(Level=58,HP=160,ATK=90,DEF=85,SPA=150,SPD=95,SPE=165)
    return [dict(common,Pokemon='Salazzle',Type1='Poison',Type2='Fire',MemberID='sal',TeraType='Fire',Ability='Corrosion',Move1='Flamethrower',Move2='Toxic',Move3='Venoshock',Move4='Nasty Plot'),
            dict(common,Pokemon='Toxapex',Type1='Poison',Type2='Water',MemberID='tox',TeraType='Water',Ability='Merciless',Move1='Liquidation',Move2='Recover',Move3='Toxic Spikes',Move4='Venoshock',DEF=180,SPD=170,SPE=60)]


def build(refs, party, strategy='strongest_matchup', active=None, foe=None):
    if foe is None:
        foe=next(x for x in refs['opponents'] if x['Trainer']=='Brassius' and x['Pokemon']=='Sudowoodo' and x['BattleOrder']==1)
    return build_battle_compass_view_model(team_data=party,opponent=foe,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet',team_strategy=strategy,terastallized_member_id=active)


@pytest.mark.parametrize('strategy', ['strongest_matchup','poison_offensive_pressure','poison_attrition','screen_control','setup_offense','status_control_punish','weather_control','defensive_attrition'])
def test_saved_name_only_moves_work_for_every_strategy(refs,party,strategy):
    original=deepcopy(party)
    result=build(refs,party,strategy)
    assert result.recommendation is not None
    assert len(result.all_matchups)==2
    assert result.recommendation.best_move_score>0
    assert party==original
    assert all(m.pokemon['Move1Power']>0 for m in result.all_matchups)


def test_hydration_refreshes_stale_fields_and_incomplete_rows(refs,party):
    party[0].update(Move1='Flamethrower',Move1Type='Water',Move1Power=1,Move1Category='Physical',Move1Accuracy=1,Move2='Unknown move',Move2Type='Poison',SPE='165')
    party[1]['HP']=None
    before=deepcopy(party)
    hydrated=prepare_sv_battle_party(party,refs['moves_data'])
    assert len(hydrated)==1
    assert hydrated[0]['Move1Type']=='Fire' and hydrated[0]['Move1Power']==90 and hydrated[0]['Move1Category']=='Special'
    assert hydrated[0]['Move2'] is None and hydrated[0]['Move2Type'] is None
    assert hydrated[0]['SPE']==165 and party==before
    result=build(refs,party)
    assert len(result.all_matchups)==1


def test_tera_recalculates_live_scores_without_mutating_journey(refs,party):
    before=deepcopy(party)
    natural=build(refs,party)
    active=build(refs,party,active='sal')
    n=next(x for x in natural.all_matchups if x.pokemon['MemberID']=='sal')
    a=next(x for x in active.all_matchups if x.pokemon['MemberID']=='sal')
    assert a.best_move_score>n.best_move_score
    assert is_tera_active(a.pokemon)
    assert not is_tera_active(next(x for x in active.all_matchups if x.pokemon['MemberID']=='tox').pokemon)
    assert party==before and build(refs,party).all_matchups==natural.all_matchups


def test_tera_can_rescue_no_recommendation(refs,party):
    foe=next(x for x in refs['opponents'] if x['Pokemon']=='Mismagius' and x.get('TeraType')=='Electric')
    # Ground move after Tera Blast changes from Normal; use a Ghost target without Tera.
    foe=dict(foe,TeraType=None)
    mon=dict(party[0],TeraType='Ghost',Move1='Tera Blast',Move2=None,Move3=None,Move4=None)
    assert build(refs,[mon],foe=foe).recommendation is None
    active=build(refs,[mon],active='sal',foe=foe)
    assert active.recommendation.best_move['Type']=='Ghost'


class Control:
    def __init__(self,*args,**kw):
        self.args=args
        self.__dict__.update(kw)


def test_table_keeps_existing_columns_and_adds_one_tera_checkbox(refs,party,monkeypatch):
    model=build(refs,party)
    glob=FullAnalysis._build_table_host.__globals__
    ft=NS(Text=Control,Container=Control,DataCell=Control,DataRow=Control,Checkbox=Control,
          FontWeight=NS(BOLD='bold',NORMAL='normal'),TextAlign=NS(RIGHT='right',CENTER='center'),
          Alignment=NS(CENTER='center',CENTER_RIGHT='right'),Padding=NS(symmetric=lambda **kw:kw),
          Border=NS(all=lambda *a:a))
    monkeypatch.setitem(glob,'ft',ft)
    monkeypatch.setitem(glob,'fdt',NS(DataTable2=Control,DataColumn2=Control))
    table=FullAnalysis.__new__(FullAnalysis)
    table.matchups=model.all_matchups;table.tera_members=None;table.tera_member_id=None;table.on_tera_change=None
    legacy=table._build_table_host()
    labels=[c.label.args[0] for c in legacy.columns]
    assert len(labels)==9 and all(len(r.cells)==9 for r in legacy.rows)
    table.tera_members=party;table.tera_member_id='tox';table.on_tera_change=Mock()
    sv=table._build_table_host()
    assert [c.label.args[0] for c in sv.columns]==labels[:1]+['Terastallized']+labels[1:]
    assert all(len(r.cells)==10 for r in sv.rows)
    for matchup,row in zip(model.all_matchups,sv.rows):
        box=row.cells[1].args[0].content
        assert box.value==(matchup.pokemon['MemberID']=='tox')
        box.on_change(NS(control=NS(value=True)))
        table.on_tera_change.assert_called_with(matchup.pokemon['MemberID'],True)
    table.matchups=[]
    empty=table._build_table_host()
    assert len(empty.rows)==2 and all(len(r.cells)==10 for r in empty.rows)
    assert empty.rows[0].cells[2].args[0].content.args[0]=='—'
    table.tera_members=[dict(party[0],TeraType=None)]
    assert table._build_table_host().rows[0].cells[1].args[0].content.disabled


def test_actual_refresh_uses_shared_result_components(view,party,monkeypatch):
    view.selected_trainer='Brassius';view.selected_battle='Artazon Gym';view._refresh_battle_opponents();view.selected_opponent_name='Sudowoodo'
    view._weather_state_battle=(view.selected_trainer,view.selected_battle);view.current_weather=None
    view.team_data=party;view.results_host=NS(content=None)
    glob=BattleCompassView._build_results.__globals__
    recommendation=Mock(return_value='recommendation');analysis=Mock(return_value='analysis');other=Mock(return_value='other')
    monkeypatch.setitem(glob,'RecommendationCard',recommendation)
    monkeypatch.setitem(glob,'FullAnalysis',analysis)
    monkeypatch.setitem(glob,'OtherStrongOptions',other)
    monkeypatch.setitem(glob,'ft',NS(Column=Control,Container=Control,ResponsiveRow=Control,CrossAxisAlignment=NS(START='start',CENTER='center')))
    view._build_opponent_card=Mock(return_value='opponent')
    view._refresh_results()
    assert recommendation.call_args.kwargs['best_move']=='Flamethrower'
    assert recommendation.call_args.kwargs['best_move_type_badge_src']=='gen9_type_badges/fire.png'
    score=recommendation.call_args.kwargs['move_score']
    assert len(analysis.call_args.kwargs['matchups'])==2 and analysis.call_args.kwargs['tera_members']==party
    analysis.call_args.kwargs['on_tera_change']('sal',True)
    assert recommendation.call_args.kwargs['move_score']>score
    assert recommendation.call_args.kwargs['type_badges']==[('Fire','gen9_type_badges/fire-tera.png')]
    assert analysis.call_args.kwargs['tera_member_id']=='sal'
    analysis.call_args.kwargs['on_tera_change']('sal',False)
    assert recommendation.call_args.kwargs['move_score']==score


def test_scroll_routes_to_shell(view):
    view.on_scroll_to=AsyncMock()
    # Minimal Flet curve stub (no installed native Flet needed).
    glob=BattleCompassView._scroll_to_full_analysis.__globals__
    from unittest.mock import patch
    with patch.dict(glob,ft=NS(AnimationCurve=NS(EASE_IN_OUT='ease'))):
        asyncio.run(view._scroll_to_full_analysis(None))
    assert view.on_scroll_to.call_args.kwargs['scroll_key']=='full-analysis'
    view.page.scroll_to.assert_not_called()


def test_strategy_recommender_uses_current_team_without_journey(view,refs,party,monkeypatch):
    view.team_data=party;view.learnsets_data=refs['learnsets'];view.type_chart=refs['type_chart']
    view._strategy_planned_snapshot=Mock(side_effect=AssertionError('Journey planner must not run'))
    view._strategy_candidate_pokemon_data=Mock(side_effect=AssertionError('Journey acquisition candidates must not run'))
    glob=BattleCompassView._show_strategy_recommender.__globals__
    controls=NS(Text=Control,Row=Control,Column=Control,Container=Control,AlertDialog=Control,Button=Control,
        FontWeight=NS(BOLD='bold',W_600='600'),Padding=NS(symmetric=lambda **kw:kw),
        Border=NS(all=lambda *args:args),CrossAxisAlignment=NS(CENTER='center'),
        Icons=NS(CHECK_CIRCLE_ROUNDED='check',ARROW_FORWARD_ROUNDED='forward'),
        ScrollMode=NS(AUTO='auto'),MainAxisAlignment=NS(END='end'))
    monkeypatch.setitem(glob,'ft',controls)
    coverage=Mock(return_value='coverage');monkeypatch.setitem(glob,'team_coverage_panel',coverage)
    view._show_strategy_recommender()
    assert set(view._strategy_recommender_results)==set(RECOMMENDER_STRATEGY_IDS)
    view._strategy_planned_snapshot.assert_not_called()
    view._strategy_candidate_pokemon_data.assert_not_called()
    assert coverage.call_args.kwargs['gen9'] is True
    assert coverage.call_args.kwargs['heading']=='Current Team Coverage'
    view.page.show_dialog.assert_called_once()
