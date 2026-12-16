"""Cross-generation immunity and real-opponent combined mechanics audit."""
from copy import deepcopy
import math
import pytest
from engine.battle_context import BattleContext
from engine.calculations import (calculate_damage_range, calculate_move_score,
    calculate_incoming_multiplier, calculate_matchup_ratio, evaluate_team_matchups,
    find_best_team_member, get_moves, get_stat, incoming_damage_profile, resolve_move_for_matchup)
from engine.notes import note_text
from engine.status_protection import status_block_reason
from engine.strategy_capabilities import _opener_safety_profile, _safety_score
from engine.tera_selection import battle_snapshot
from ui.viewmodels.battle_compass_vm import (build_battle_compass_view_model,
    load_reference_data, _screen_damage_max, _setup_sweep_continuation)
from tests.test_gen9_terastallization import mon, move
from tests.test_phase3b1_tera_integration import equipped

@pytest.fixture(scope='module', params=['Sword','Shield','Scarlet','Violet'])
def reference(request):
    game = request.param
    refs = load_reference_data(game)
    return game, refs, {m['Move']:m for m in refs['moves_data']}

@pytest.fixture(scope='module', params=['Scarlet','Violet'])
def sv(request):
    game = request.param
    refs = load_reference_data(game)
    return game, refs, {m['Move']:m for m in refs['moves_data']}

def snapshot(member, game, active=False):
    return battle_snapshot(member,game,active=active)

def rows(ref, player, foe, **kwargs):
    game, data, lookup = ref
    return evaluate_team_matchups([player],foe,data['items'],data['ability_rules'],data['moves_data'],**kwargs)

def score(ref, a,b,m,**kw):
    return calculate_move_score(a,b,m,ref[1]['items'],ref[1]['ability_rules'],**kw)

def damage(ref,a,b,m,**kw):
    return calculate_damage_range(a,b,m,ref[1]['items'],ref[1]['ability_rules'],**kw)

def actual(ref,trainer,pokemon,**kw):
    r=next(r for r in ref[1]['opponents'] if r['Trainer']==trainer and r['Pokemon']==pokemon and all(r.get(k)==v for k,v in kw.items()))
    return snapshot(r,ref[0],bool(r.get('TeraType')) and ref[0] in ('Scarlet','Violet'))

def texts(row):
    return [n['text'] for n in row['Battle Notes']]

@pytest.mark.parametrize('name,power,conditional', [('Endeavor',0,False),('Endeavor',1,False),('Counter',1,True)])
def test_unknown_only_and_genuine_ghost_immunity(reference,name,power,conditional):
    game,data,l=reference
    unknown=dict(l[name],Power=power)
    foe=snapshot(equipped(mon('Opponent','Normal'),unknown),game)
    target=snapshot(equipped(mon('Toxapex','Water'),l['Surf']),game)
    target['SPE']=1
    target['SPA']=1000
    target['MemberID']='t'
    row=rows(reference,target,foe)[0]
    assert row['Incoming Worst Score']==0 and row['Ratio']==1
    assert not row['Is Immune'] and row['Unmodeled Incoming Damage']
    assert damage(reference,foe,target,unknown)==(None,None)
    assert score(reference,foe,target,unknown)==0
    expected=f'{name} can hit Toxapex'+(' if triggered' if conditional else '')+', but its damage is not modeled.'
    assert expected in texts(row)
    assert not any('OHKO' in t for t in texts(row))
    assert 'Immune to opponent\'s attacks' not in texts(row)
    assert _safety_score(row,set())<0
    ghost=dict(target,Type1='Ghost')
    immune=rows(reference,ghost,foe)[0]
    assert immune['Is Immune'] and not immune['Unmodeled Incoming Damage']
    assert immune['Ratio']==99 and damage(reference,foe,ghost,unknown)==(0,0)
    assert not any('can hit' in t and name in t for t in texts(immune))

@pytest.mark.parametrize('name,conditional',[('Ruination',False),('Comeuppance',True)])
def test_mixed_known_and_unknown(sv,name,conditional):
    game,data,l=sv
    player=snapshot(equipped(mon('Toxapex','Water',spa=1000),l['Surf']),game)
    player.update(MemberID='a',SPE=1,HP=1000)
    foe=snapshot(equipped(mon('Opponent','Dark'),l['Tackle'],l[name]),game)
    row=rows(sv,player,foe)[0]
    assert row['Worst Incoming Move']=='Tackle' and row['Incoming Worst Score']>0
    assert row['Unmodeled Incoming Damage'] and not row['Is Immune']
    assert row['Ratio']==pytest.approx(round(row['Best MoveScore']/row['Incoming Worst Score'],2),abs=.02)
    expected=f'{name} can hit Toxapex'+(' if triggered' if conditional else '')+', but its damage is not modeled.'
    assert expected in texts(row)
    assert not any('Survival OHKO' in t for t in texts(row))
    assert row['Notes']==note_text(row['Battle Notes'])
    safety,*_=_opener_safety_profile(player,foe,'Toxic',l,data['moves_data'],data['items'],data['ability_rules'],set())
    assert safety<0


def test_status_only_is_not_immunity(reference):
    game,data,l=reference
    player=snapshot(equipped(mon('Target','Normal'),l['Tackle']),game)
    foe=snapshot(equipped(mon('Opponent','Normal'),l['Growl']),game)
    row=rows(reference,player,foe)[0]
    assert not row['Is Immune'] and not row['Unmodeled Incoming Damage']
    assert 'The opponent has no known direct damaging moves.' in texts(row)


def test_air_balloon_immunity_and_ability_bypass(reference):
    game,data,l=reference
    target=snapshot(equipped(mon('Target','Electric'),l['Surf']),game)
    foe=snapshot(equipped(mon('Opponent','Ground',ability='Mold Breaker'),l['Earthquake']),game)
    balloon=dict(target,**{'Held Item':'Air Balloon'})
    assert score(reference,foe,target,l['Earthquake'])>0
    assert score(reference,foe,balloon,l['Earthquake'])==0
    assert damage(reference,foe,balloon,l['Earthquake'])==(0,0)
    assert calculate_incoming_multiplier(foe,balloon,l['Earthquake'],data['items'],data['ability_rules'])==0
    row=rows(reference,balloon,foe)[0]
    assert row['Is Immune'] and not row['Unmodeled Incoming Damage']
    assert any('balloon is intact' in t for t in texts(row))
    levitate=dict(target,Ability='Levitate')
    assert not rows(reference,levitate,foe)[0]['Is Immune']
    assert rows(reference,levitate,dict(foe,Ability=''))[0]['Is Immune']


def test_deterministic_fixed_damage_still_modeled(reference):
    game,data,l=reference
    a=snapshot(mon('User','Ghost'),game); b=snapshot(mon('Target','Psychic'),game)
    m=l['Night Shade']
    assert damage(reference,a,b,m)==(50,50)
    assert score(reference,a,b,m)>0
    assert damage(reference,a,dict(b,Type1='Normal'),m)==(0,0)


def test_unavailable_double_shock_does_not_prove_immunity(sv):
    game,data,l=sv
    a=snapshot(equipped(mon('Pawmot','Electric','Fighting',tera='Fighting'),l['Double Shock']),game,True)
    b=snapshot(equipped(mon('Target','Water'),l['Surf']),game)
    r=rows(sv,b,a)[0]
    assert r['Incoming Worst Score']==0 and not r['Is Immune'] and not r['Unmodeled Incoming Damage']
    assert 'No incoming damage is modeled under the current battle conditions.' in texts(r)
    assert damage(sv,a,b,l['Double Shock'])==(None,None)


def test_clavell_snow_tera_iron_fist_glove(sv):
    game,data,l=sv
    foe=actual(sv,'Clavell','Abomasnow')
    assert foe['Ability']=='Snow Warning'
    a=snapshot(mon('Infernape','Fire','Fighting',tera='Fire',ability='Iron Fist'),game,True)
    a['Held Item']='Punching Glove'
    neutral=snapshot(dict(a,Ability='',**{'Held Item':None}),game,False)
    m=l['Fire Punch']
    expected=score(sv,neutral,foe,m,weather_override='')*1.2*1.1*(2/1.5)*(2/3)
    assert score(sv,a,foe,m,weather_override="Snow")==pytest.approx(expected)
    assert damage(sv,a,foe,m)[1]>0
    assert not resolve_move_for_matchup(a,foe,m)['MakesContact']
    assert score(sv,a,foe,m,weather_override='')==pytest.approx(score(sv,a,foe,m,weather_override="Snow")*1.5)
    assert score(sv,a,foe,m)==score(sv,a,foe,m,weather_override="")


def test_arven_cloyster_tera_and_multistrike(sv):
    game,data,l=sv
    foe=actual(sv,'Arven','Cloyster')
    assert foe['Ability']=='Skill Link'
    a=snapshot(equipped(mon('Baxcalibur','Dragon','Ice',tera='Steel'),l['Rock Blast']),game,True)
    a['Held Item']='Loaded Dice'
    incoming=next(m for m in get_moves(foe,data['moves_data']) if m['Move']=='Rock Blast')
    assert score(sv,foe,a,incoming)==pytest.approx(score(sv,dict(foe,Ability=''),a,incoming)*5/3)
    assert damage(sv,foe,a,incoming)[1]==pytest.approx(damage(sv,dict(foe,Ability=''),a,incoming)[1]*5/3)
    assert score(sv,a,foe,l['Rock Blast'])==pytest.approx(score(sv,dict(a,**{'Held Item':None}),foe,l['Rock Blast'])*1.5)
    r=rows(sv,a,foe)[0]
    assert r['Best Move']=='Rock Blast' and r['Item Boosted']
    assert r['Item Multiplier']==1.5


def test_orthworm_earth_eater_mold_breaker_tera_titan(sv):
    game,data,l=sv
    titans=[snapshot(r,game) for r in data['opponents'] if r['Trainer']=='Orthworm']
    assert len(titans)==2 and titans[0]['HPMultiplier']!=titans[1]['HPMultiplier']
    a=snapshot(mon('Haxorus','Dragon',tera='Ground',ability='Mold Breaker'),game,True)
    m=l['Earthquake']
    for foe in titans:
        assert foe['Ability']=='Earth Eater' and score(sv,dict(a,Ability=''),foe,m)==0
        assert damage(sv,dict(a,Ability=''),foe,m)==(0,0)
        assert score(sv,a,foe,m)>0 and damage(sv,a,foe,m)[1]>0
        assert get_stat(foe,'HP')>0
    assert get_stat(titans[0],'HP')!=get_stat(titans[1],'HP')


def test_atticus_starmobile_fixed_stats_tera_status(sv):
    game,data,l=sv
    foe=actual(sv,'Atticus','Navi Starmobile')
    assert foe['FixedStats'] and foe['StatusImmune']
    a=snapshot(equipped(mon('Corviknight','Flying','Steel',tera='Steel'),l['Iron Head'],l['Toxic']),game,True)
    toxic=next(m for m in get_moves(foe,data['moves_data']) if m['Move']=='Noxious Torque')
    assert score(sv,foe,a,toxic)==0 and damage(sv,foe,a,toxic)==(0,0)
    assert status_block_reason(a,foe,l['Toxic'],'poison')
    for stat in ('HP','ATK','DEF','SPA','SPD','SPE'):
        assert get_stat(foe,stat)==foe[stat]
    assert rows(sv,a,foe)[0]['Best Move']=='Iron Head'


def test_dendra_dynamic_typing_screens_ability(sv):
    game,data,l=sv
    foe=actual(sv,'Dendra','Tauros (Paldea Blaze)')
    m=next(m for m in get_moves(foe,data['moves_data']) if m['Move']=='Raging Bull')
    a=snapshot(mon('Dachsbun','Fairy',tera='Grass',ability='Well-Baked Body'),game,True)
    assert m['Type']=='Fire' and score(sv,foe,a,m)==0
    assert damage(sv,foe,a,m)==(0,0)
    plain=dict(a,Ability='')
    assert score(sv,foe,plain,m)>0
    assert _screen_damage_max(foe,plain,m,{'Reflect'},data['items'],data['ability_rules'])==damage(sv,foe,plain,m)[1]


def test_geeta_tera_ace_and_weather(sv):
    game,data,l=sv
    foe=actual(sv,'Geeta','Glimmora')
    a=equipped(mon('Pelipper','Water','Flying',tera='Water',ability='Drizzle'),l['Surf'],l['Air Slash'])
    a['MemberID']='a'
    model=build_battle_compass_view_model(team_data=[a],opponent=foe,game=game,terastallized_member_id='a',items=data['items'],ability_rules=data['ability_rules'],moves_data=data['moves_data'])
    assert model.recommendation.best_move['Move']=='Surf'
    assert model.recommendation.best_move_type_multiplier==2
    snap=snapshot(a,game,True)
    assert model.recommendation.best_move_score==pytest.approx(round(score(sv,snap,foe,l['Surf']),2))
    assert score(sv,snap,foe,l['Surf'],weather_override="Rain")==pytest.approx(score(sv,snap,foe,l['Surf'],weather_override='')*1.5)


def test_full_catalog_calculation_smoke(reference):
    """All imported opponent rows, every damaging move, representative active Tera/items."""
    game,data,l=reference
    is_sv=game in ('Scarlet','Violet')
    a=snapshot(equipped(mon('Auditor A','Water','Flying',tera='Steel',ability='Drizzle'),l['Surf'],l['Air Slash']),game,is_sv)
    b=snapshot(equipped(mon('Auditor B','Fighting','Ghost',tera='Ghost',ability='Iron Fist'),l['Drain Punch'],l['Shadow Ball'],l['Rock Blast']),game)
    a.update(MemberID='a',HP=200); b.update(MemberID='b',HP=200)
    a['Held Item']='Air Balloon'; b['Held Item']='Punching Glove' if is_sv else 'Expert Belt'
    party=[a,b]
    assert len(data['opponents'])==(296 if is_sv else 192)
    before=deepcopy((party,data['opponents'],data['moves_data']))
    for record in data['opponents']:
        foe=snapshot(record,game,is_sv and bool(record.get('TeraType')))
        attacks=get_moves(foe,data['moves_data'])
        results=evaluate_team_matchups(party,foe,data['items'],data['ability_rules'],data['moves_data'])
        winner,_,_=find_best_team_member(party,foe,data['items'],data['ability_rules'],data['moves_data'])
        assert bool(results)==bool(winner), record
        for target in party:
            for attack in attacks:
                if attack['Category'] not in ('Physical','Special'): continue
                value=score(reference,foe,target,attack)
                low,high=damage(reference,foe,target,attack)
                assert math.isfinite(value) and value>=0,(record,attack)
                assert (low is None)==(high is None),(record,attack)
                if low is not None:
                    assert 0<=low<=high and math.isfinite(high),(record,attack)
                    assert (value==0)==(high==0),(record,attack,value,low,high)
                if value>0: assert high is not None and high>0,(record,attack)
        for r in results:
            target=next(p for p in party if p['MemberID']==r['MemberID'])
            confirmed,unknown=incoming_damage_profile(foe,target,attacks,data['items'],data['ability_rules'])
            assert r['Is Immune']==confirmed and r['Unmodeled Incoming Damage']==bool(unknown),(record,r)
            assert not (confirmed and unknown)
            assert r['Notes']==note_text(r['Battle Notes'])
            if confirmed: assert r['Incoming Worst Score']==0,(record,r)
    assert (party,data['opponents'],data['moves_data'])==before


def test_expert_belt_checks_type_not_ability_damage_modifier(reference):
    game,data,l=reference
    a=snapshot(mon('User','Fighting'),game); belt=dict(a,**{'Held Item':'Expert Belt'})
    # Neutral Fire hit against Fluffy receives its vulnerability but no belt bonus.
    fire=l['Flamethrower']; normal=snapshot(mon('Target','Normal',ability='Fluffy'),game)
    assert score(reference,belt,normal,fire)==score(reference,a,normal,fire)
    assert damage(reference,belt,normal,fire)==damage(reference,a,normal,fire)
    # Super-effective contact hit against Fluffy is still eligible even after halving.
    punch=l['Drain Punch']
    assert score(reference,belt,normal,punch)==pytest.approx(score(reference,a,normal,punch)*1.2)
    assert damage(reference,belt,normal,punch)[1]>=damage(reference,a,normal,punch)[1]
    from engine.calculations import move_item_score_multiplier
    assert move_item_score_multiplier(belt,normal,punch,data['items'],data['ability_rules'])==1.2
    assert move_item_score_multiplier(belt,normal,fire,data['items'],data['ability_rules'])==1


def test_dynamic_type_and_item_attribution_shared(sv):
    game,data,l=sv
    from engine.calculations import move_item_score_multiplier,resolve_scored_move
    foe=actual(sv,'Clavell','Abomasnow')
    a=snapshot(equipped(mon('Tauros (Paldea Blaze)','Fighting','Fire'),l['Raging Bull']),game)
    a['Held Item']='Charcoal'
    raw=l['Raging Bull']
    assert resolve_scored_move(a,foe,raw)['Type']=='Fire'
    assert move_item_score_multiplier(a,foe,raw,data['items'],data['ability_rules'])==1.2
    assert rows(sv,a,foe)[0]['Item Multiplier']==1.2
    a=snapshot(equipped(mon('User','Normal',tera='Fire',atk=180,spa=80),l['Tera Blast']),game,True)
    a['Held Item']='Choice Band'
    assert resolve_scored_move(a,foe,l['Tera Blast'])['Category']=='Physical'
    assert move_item_score_multiplier(a,foe,l['Tera Blast'],data['items'],data['ability_rules'])==1.5
    assert rows(sv,a,foe)[0]['Item Multiplier']==1.5
    assert resolve_scored_move(a,foe,l['Weather Ball'],'Rain')['Type']=='Water'
