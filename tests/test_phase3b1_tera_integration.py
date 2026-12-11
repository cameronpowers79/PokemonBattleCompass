"""3B.1 integration: participant flags, live strategies, and ephemeral selection."""
from copy import deepcopy
import unittest
from engine.battle_context import BattleContext, is_tera_active
from engine.calculations import calculate_move_score, calculate_damage_range
from engine.tera_selection import BattleTeraSelection, battle_snapshot
from engine.mechanics import get_effective_pokemon_types
from ui.viewmodels.battle_compass_vm import build_battle_compass_view_model, load_reference_data
from tests.test_gen9_terastallization import mon, move


def equipped(member, *attacks):
    for i, attack in enumerate(attacks, 1):
        for key in ('Type','Power','Category','Accuracy'):
            member[f'Move{i}{key}'] = attack.get(key,100 if key=='Accuracy' else None)
        member[f'Move{i}'] = attack['Move']
    return member


class TestTeraIntegration(unittest.TestCase):
    def setUp(self):
        self.dragon = move('Dragon Pulse','Dragon',85,'Special')
        self.fairy = move('Dazzling Gleam','Fairy',80,'Special')
        self.rock = move('Power Gem','Rock',80,'Special')
        self.earth = move('Earthquake','Ground',100)
        self.blast = move('Tera Blast','Normal',80,'Special')
        self.moves = [self.dragon,self.fairy,self.rock,self.earth,self.blast]
        self.enemy = equipped(mon('Dragon','Dragon',atk=100,spa=120),self.dragon)
        self.a = equipped(mon('First','Steel',tera='Fire',spa=140),self.rock)
        self.b = equipped(mon('Second','Rock','Poison',tera='Fairy',spa=120),self.fairy)
        self.a['MemberID']='a';self.b['MemberID']='b'
        self.team = [self.a,self.b]

    def build(self, **kwargs):
        return build_battle_compass_view_model(team_data=self.team,opponent=self.enemy,items=[],ability_rules=[],moves_data=self.moves,game='Violet',**kwargs)

    def test_default_and_hypothetical_note_do_not_activate(self):
        before=deepcopy((self.team,self.enemy))
        model=self.build()
        self.assertEqual(model.recommendation.pokemon['MemberID'],'a')
        self.assertEqual(model.tera_opportunity_member_id,'b')
        self.assertIn('Full Analysis',model.tera_opportunity_note.text)
        self.assertTrue(all(not is_tera_active(m.pokemon) for m in model.all_matchups))
        active=self.build(terastallized_member_id='b')
        self.assertEqual(active.recommendation.pokemon['MemberID'],'b')
        self.assertTrue(active.recommendation.is_immune)
        self.assertIsNone(active.tera_opportunity_note)
        self.assertEqual((self.team,self.enemy),before)
        self.assertEqual({m.pokemon['MemberID'] for m in active.all_matchups if is_tera_active(m.pokemon)},{'b'})

    def test_duplicate_species_and_nonrecommended_selection(self):
        self.a['Pokemon']=self.b['Pokemon']='Duplicate'
        active=self.build(terastallized_member_id='a')
        self.assertEqual(active.terastallized_member_id,'a')
        self.assertEqual({m.pokemon['MemberID'] for m in active.all_matchups if is_tera_active(m.pokemon)},{'a'})
        self.assertIsNone(active.tera_opportunity_note)
        self.assertEqual(active.recommendation.pokemon["MemberID"], "b")

    def test_automatic_ace_type_and_dynamic_move(self):
        self.enemy['TeraType']='Ghost'
        equipped(self.enemy,self.blast)
        model=self.build()
        self.assertEqual(get_effective_pokemon_types(model.opponent),['Ghost',''])
        self.assertEqual(model.recommendation.worst_move['Type'],'Ghost')
        self.assertEqual(self.enemy['Type1'],'Dragon')
        self.assertEqual(self.enemy['Move1Type'],'Normal')
        self.enemy['TeraType']=None
        self.assertEqual(self.build().recommendation.worst_move['Type'],'Normal')

    def test_context_retained_in_copies_both_directions(self):
        p=battle_snapshot(self.b,'Violet',active=True)
        f=battle_snapshot(self.enemy,'Violet')
        self.assertEqual(calculate_move_score(f,dict(p),self.dragon),0)
        self.assertEqual(calculate_damage_range(f,dict(p),self.dragon),(0,0))
        self.assertAlmostEqual(calculate_move_score(p,f,self.fairy),calculate_move_score(self.b,self.enemy,self.fairy,context=BattleContext('Violet',attacker_terastallized=True)))
        self.assertEqual(calculate_move_score(p,f,self.rock),calculate_move_score(self.b,self.enemy,self.rock))

    def test_explicit_context_multipliers_and_fixed_damage(self):
        target=mon('Target','Normal',tera='Ghost')
        attacker=equipped(mon('User','Fighting'),move('Seismic Toss','Fighting',0,DamageMethod='Fixed',FixedDamageMethod='UserLevel'))
        m=move('Seismic Toss','Fighting',0,DamageMethod='Fixed',FixedDamageMethod='UserLevel')
        self.assertEqual(calculate_damage_range(attacker,target,m,context=BattleContext('Violet',defender_terastallized=True)),(0,0))
        self.assertEqual(calculate_move_score(attacker,target,m,context=BattleContext('Violet',defender_terastallized=True)),0)

    def test_selection_lifecycle(self):
        state=BattleTeraSelection()
        state.sync('Violet','Katy','Cortondo Gym',self.team,battle_order=1)
        self.assertEqual(state.toggle('b',self.team),'b')
        self.assertEqual(state.sync('Violet','Katy','Cortondo Gym',self.team[::-1],battle_order=1),'b')
        self.assertEqual(state.toggle('a',self.team),'a')
        self.assertIsNone(state.toggle('a',self.team))
        state.toggle('b',self.team)
        self.assertIsNone(state.sync('Violet','Katy','Cortondo Gym',[self.a],battle_order=1))
        state.toggle('a',self.team)
        self.assertIsNone(state.sync('Violet','Katy','Cortondo Gym',self.team,battle_order=2))
        state.toggle('a',self.team)
        self.assertIsNone(state.sync('Sword','Katy','Cortondo Gym',self.team,battle_order=2))

    def test_all_strategy_entry_points_use_selected_member(self):
        for strategy in ('strongest_matchup','poison_offensive_pressure','poison_attrition','screen_control','setup_offense','status_control_punish','weather_control','defensive_attrition'):
            with self.subTest(strategy=strategy):
                model=self.build(team_strategy=strategy,terastallized_member_id='b')
                b=next(m for m in model.all_matchups if m.pokemon['MemberID']=='b')
                self.assertEqual(b.incoming_multiplier,0)
                self.assertTrue(is_tera_active(b.pokemon))
                self.assertIsNone(model.tera_opportunity_note)

    def test_status_and_poison_strategy_immunities_follow_tera(self):
        from ui.viewmodels.battle_compass_vm import _status_applicable
        from engine.strategy_capabilities import _poison_block_reason, _toxic_spikes_can_poison
        steel = battle_snapshot(mon('Target','Dragon',tera='Steel'),'Violet',active=True)
        self.assertFalse(_status_applicable(steel,'Toxic','poison'))
        self.assertIsNotNone(_poison_block_reason(steel,False))
        self.assertIsNone(_poison_block_reason(steel,True))
        self.assertFalse(_toxic_spikes_can_poison(steel))
        grass = battle_snapshot(mon('Target','Steel',tera='Grass'),'Violet',active=True)
        self.assertTrue(_status_applicable(grass,'Toxic','poison'))
        self.assertFalse(_status_applicable(grass,'Spore','sleep'))
        self.assertIsNone(_poison_block_reason(grass,False))
        self.assertTrue(_toxic_spikes_can_poison(grass))

    def test_no_extra_tera_for_secure_ohko(self):
        self.a['SPA']=800
        self.a['SPE']=200
        model=self.build()
        self.assertEqual(model.recommendation.pokemon['MemberID'],'a')
        self.assertIn('Likely OHKO',[n.text for n in model.recommendation.battle_notes])
        self.assertIsNone(model.tera_opportunity_note)

    def test_all_party_members_exposed_even_if_natural_attack_is_blocked(self):
        self.team=[equipped(mon('User','Normal',tera='Ghost'),self.blast)]
        self.team[0]['MemberID']='blocked'
        self.enemy['Type1']='Ghost'
        model=self.build()
        self.assertIsNone(model.recommendation)
        self.assertEqual(model.tera_eligible_member_ids,('blocked',))
        self.assertEqual(model.tera_opportunity_member_id,'blocked')
        self.assertEqual(self.build(terastallized_member_id='blocked').recommendation.best_move['Type'],'Ghost')

    def test_real_katy_ace_and_gen8_legacy(self):
        refs=load_reference_data('Violet')
        opponent=next(p for p in refs['opponents'] if p['Trainer']=='Katy' and p['BattleOrder']==1 and p.get('TeraType'))
        player=equipped(mon('Fire','Fire',tera='Fire'),move('Flamethrower','Fire',90,'Special'))
        player['MemberID']='fire'
        model=build_battle_compass_view_model(team_data=[player],opponent=opponent,items=refs['items'],ability_rules=refs['ability_rules'],moves_data=refs['moves_data'],game='Violet')
        self.assertEqual(model.recommendation.best_move_type_multiplier,2)
        self.assertEqual(opponent['Type1'],'Normal')
        self.assertEqual(get_effective_pokemon_types(model.opponent),['Bug',''])
        legacy=build_battle_compass_view_model(team_data=self.team,opponent=self.enemy,items=[],ability_rules=[],moves_data=self.moves)
        legacy_selected=build_battle_compass_view_model(team_data=self.team,opponent=self.enemy,items=[],ability_rules=[],moves_data=self.moves,game='Sword',terastallized_member_id='b')
        self.assertEqual(legacy,legacy_selected)
