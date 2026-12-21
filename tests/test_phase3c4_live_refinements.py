"""Live-test regressions using actual opponents and representative party stats."""
from types import SimpleNamespace
import pytest
from tests.test_phase3c3a_weather_parity import member, stub_cards, view, refs
from ui.viewmodels.recommendation_explanations import build_recommendation_why
from ui.viewmodels.battle_compass_vm import load_reference_data,build_battle_compass_view_model
r=load_reference_data("Violet")
def mon(name,secondary,tera,stats,ability,*moves):
    return dict(Pokemon=name,MemberID=name,Level=62,Type1='Poison',Type2=secondary,TeraType=tera,Ability=ability,**dict(zip(('HP','ATK','DEF','SPA','SPD','SPE'),stats)),**{f'Move{i}':m for i,m in enumerate(moves,1)})
team=[
mon("Toxapex","Water","Poison",(169,110,203,84,193,62),"Merciless","Baneful Bunker","Liquidation","Venoshock","Recover"),
mon("Salazzle","Fire","Fire",(175,90,91,170,97,191),"Corrosion","Toxic","Flamethrower","Venoshock"),
mon("Galarian Weezing","Fairy","Fairy",(184,131,168,122,105,110),"Levitate","Toxic","Play Rough","Venoshock"),
mon("Skuntank","Dark","Poison",(240,145,102,112,108,156),"Aftermath","Toxic","Poison Jab","Night Slash"),
mon("Glimmora","Rock","Rock",(190,98,135,197,133,145),"Toxic Debris","Power Gem","Venoshock","Earth Power"),
mon("Revavroom","Steel","Steel",(205,185,149,78,103,144),"Overcoat","Zen Headbutt","Iron Head","Poison Jab")]
def build(name,party=team,branch="poison_offensive_pressure",active=None):
    foe=next(x for x in r["opponents"] if x["Trainer"] in {"Penny","Grusha","Eri"} and x["BattleOrder"]==1 and x["Pokemon"]==name)
    roster=[x for x in r["opponents"] if x["Trainer"]==foe["Trainer"] and x['Battle']==foe['Battle']]
    return build_battle_compass_view_model(team_data=party,opponent=foe,items=r["items"],ability_rules=r["ability_rules"],moves_data=r["moves_data"],game="Violet",team_strategy=branch,terastallized_member_id=active,battle_roster=roster)


def test_pressure_setup_and_score_evidence():
    result = build("Umbreon")
    p = result.selected_strategy_plan
    assert (p.setter_member_id, p.lead_move, p.payoff_member_id) == ("Skuntank", "Toxic", "Glimmora")
    assert p.conditional_move_name == "Venoshock"
    assert "Power Gem" in p.payoff_comparison and "Venoshock" in p.payoff_comparison
    assert f"{p.conditional_move_score:.2f}" in p.payoff_comparison
    assert "Psychic" in p.payoff_risk and "HP" in p.payoff_risk
    assert result.all_matchups == build("Umbreon", branch="strongest_matchup").all_matchups


def test_attrition_keeps_durable_setter():
    p = build("Umbreon", branch="poison_attrition").selected_strategy_plan
    assert p.lead_move == "Toxic" and "stay in" in p.action
    assert p.member_id == p.payoff_member_id == "Skuntank"


@pytest.mark.parametrize("name", ["Jolteon", "Beartic", "Sylveon", "Umbreon"])
def test_one_weak_contact_is_insufficient(name):
    result = build(name, [team[0]])
    assert result.selected_strategy_plan is None
    assert "contact" in result.why_text


def test_contact_conditional_positive_and_toxic_preference():
    foe = member(r, "Test", "Normal", ["Tackle"], HP=500)
    for party, expected in [([team[0]], "Baneful Bunker"), (team[:2], "Toxic")]:
        p = custom(party, foe, "poison_attrition").selected_strategy_plan
        assert p.lead_move == expected
        if expected == "Baneful Bunker":
            assert "If contact" in p.action_detail and p.fit == "Viable"


def custom(party, foe, strategy, game="Violet"):
    data = r if game == "Violet" else load_reference_data(game)
    return build_battle_compass_view_model(team_data=party, opponent=foe, items=data["items"],
        moves_data=data["moves_data"], ability_rules=data["ability_rules"], game=game, team_strategy=strategy)


def test_eri_corrosion_and_direct_attack():
    result = build("Toxicroak")
    assert result.recommendation.pokemon["Pokemon"] == "Revavroom"
    assert "Zen Headbutt" in result.why_text
    notes = next(x.battle_notes for x in result.all_matchups if x.pokemon["Pokemon"] == "Toxapex")
    assert any("teammate" in x.text and "Venoshock" in x.text for x in notes)


def test_sucker_punch_card(view, refs, monkeypatch):
    result = build("Toxicroak", team[:2])
    assert result.selected_strategy_plan.lead_move == "Toxic"
    assert any("Sucker Punch fails against Toxic" in n.text for n in result.recommendation.battle_notes)
    stub_cards(view, monkeypatch)
    view.current_weather = None
    view._build_results(result)
    assert view._build_opponent_card.call_args.kwargs["threat_move_name"] == "Poison Jab"


def test_direct_override_explanation():
    text = build_recommendation_why(strategy="poison_offensive_pressure",
        plan=SimpleNamespace(lead_move="Play Rough", plan_kind="low_value_direct_override"),
        selected_name="Galarian Weezing", direct_name="Galarian Weezing",
        direct_move="Play Rough", direct_why="", fallback_reason=None,
        previous_why="", opponent_name="Tatsugiri")
    assert "Play Rough" in text and "without spending" in text


def test_beartic_tera_and_selection():
    party = [dict(x, Level=50, **{k:round(x[k]*50/62) for k in ("HP","ATK","DEF","SPA","SPD","SPE")})
             for x in team]
    result = build("Beartic", party)
    assert result.tera_opportunity_member_id == "Revavroom"
    assert "Iron Head" in result.tera_opportunity_note.text and "4× to 2×" in result.tera_opportunity_note.text
    active = build("Beartic", party, active="Revavroom")
    assert active.recommendation.pokemon["Pokemon"] == "Revavroom"
    assert active.tera_opportunity_note is None


def test_sylveon_compares_all_natural_alternatives():
    result = build("Sylveon")
    assert result.tera_opportunity_member_id == "Revavroom"
    assert build("Sylveon", active="Skuntank").recommendation.pokemon["Pokemon"] == "Revavroom"


def test_jolteon_direct_survival_line():
    party = [dict(x, SPA=245) if x["Pokemon"] == "Glimmora" else x for x in team]
    result = build("Jolteon", party)
    assert result.recommendation.best_move["Move"] == "Earth Power"
    assert any("Possible Survival OHKO" in n.text for n in result.recommendation.battle_notes)
    assert result.tera_opportunity_member_id != "Toxapex"


@pytest.mark.parametrize("game", ["Sword", "Violet"])
def test_hex_projection(game):
    data = load_reference_data(game)
    user = member(data, "Gengar", "Ghost", ["Will-O-Wisp", "Hex"], HP=260, SPA=135, SPE=160)
    foe = member(data, "Target", "Water", ["Water Gun"], HP=350, SPA=50)
    plan = custom([user], foe, "status_control_punish", game).selected_strategy_plan
    assert "Hex" in plan.payoff_comparison and "HP" in plan.payoff_risk


@pytest.mark.parametrize("trainer", ["Giacomo", "Mela", "Atticus", "Ortega", "Eri"])
def test_starmobile_warning_only_on_story_regular_opponents(trainer):
    for order, mobile in [(1, False), (1, True), (2, False)]:
        foe = next(x for x in r["opponents"] if x["Trainer"] == trainer and x["BattleOrder"] == order
                   and x["Pokemon"].endswith(" Starmobile") == mobile)
        result = custom(team, foe, "strongest_matchup")
        assert any("free switch" in n.text for n in result.recommendation.battle_notes) == (order == 1 and not mobile)
