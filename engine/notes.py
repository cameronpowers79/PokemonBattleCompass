from engine.battle_context import BATTLE_GAME_KEY, context_for_pair
from engine.status_protection import priority_block_reason, status_block_reason, is_sv
from engine.mechanics import (
    WEATHER_SETTING_ABILITIES,
    get_ability_multiplier,
    get_applicable_ability_rules,
    get_guaranteed_weather,
    get_type_multiplier,
    get_battle_types,
    get_effective_move_type,
    get_weather_damage_multiplier,
    get_weather_defense_stat_multiplier,
    move_is_wind, resolve_item_contact, move_is_punching, move_has_variable_two_to_five_hits,
    accuracy_dependent_strikes, modeled_hit_count,
)
NOTE_INFO = "info"
NOTE_OPPORTUNITY = "opportunity"
NOTE_CAUTION = "caution"
NOTE_WARNING = "warning"
# ---------- General helpers ----------


def note(category, text):
    return {
        "category": category,
        "text": text
    }


def note_text(notes):
    return "; ".join(item["text"] for item in dedupe_notes(notes))


def move_makes_contact(move):
    return move.get("MakesContact") in [True, "TRUE", "True", "Yes", "Y", 1]


def move_has_priority(move):
    return move.get("Priority") is not None and move.get("Priority") > 0


def pokemon_knows_move(pokemon, move_name):
    return move_name in [
        pokemon.get("Move1"),
        pokemon.get("Move2"),
        pokemon.get("Move3"),
        pokemon.get("Move4"),
    ]


def unique_text_list(values):
    cleaned = []
    for value in values:
        if value and value not in cleaned:
            cleaned.append(value)
    if len(cleaned) == 0:
        return ""
    if len(cleaned) == 1:
        return cleaned[0]
    if len(cleaned) == 2:
        return f"{cleaned[0]} and {cleaned[1]}"
    return f"{', '.join(cleaned[:-1])} and {cleaned[-1]}"


def dedupe_notes(notes):
    seen = set()
    cleaned = []
    for item in notes:
        text = item.get("text")
        if not text or text in seen:
            continue
        seen.add(text)
        cleaned.append(item)
    return cleaned


def get_aegislash_stance_note(attacker):
    """Explain the mixed-form defensive assumption used for Aegislash."""
    pokemon_name = str(attacker.get("Pokemon") or "").strip().casefold()
    if pokemon_name != "aegislash":
        return None
    return note(
        NOTE_CAUTION,
        (
            "Aegislash is evaluated defensively using Shield Forme. "
            "Taking a hit while in Blade Forme can result in much higher "
            "incoming damage. Use King's Shield when needed to return to "
            "Shield Forme before taking an attack."
        ),
    )
# ---------- Damage-changing ability notes ----------


def format_percent_change(modifier):
    return round(abs(1 - modifier) * 100)


def build_damage_ability_note(
    *,
    defender,
    move,
    rule,
    perspective,
):
    ability = str(rule.get("Ability") or "The Ability")
    effect = rule.get("Effect")
    modifier = float(rule.get("Modifier", 1))
    move_name = str(move.get("Move") or "this move")
    defender_name = str(
        defender.get("Pokemon")
        or "The defending Pokémon"
    )
    if effect == "Immunity":
        if perspective == "outgoing":
            return note(
                NOTE_WARNING,
                f"{ability} makes {move_name} ineffective",
            )
        return note(
            NOTE_INFO,
            f"{defender_name}'s {ability} makes {move_name} ineffective",
        )
    if effect == "Reduction" and modifier < 1:
        percent = format_percent_change(modifier)
        if perspective == "outgoing":
            return note(
                NOTE_CAUTION,
                f"{ability} reduces damage from {move_name} by {percent}%",
            )
        return note(
            NOTE_INFO,
            (
                f"{defender_name}'s {ability} reduces damage "
                f"from {move_name} by {percent}%"
            ),
        )
    if effect == "Vulnerability" and modifier > 1:
        if modifier == 2:
            change_text = "doubles damage"
        else:
            percent = round((modifier - 1) * 100)
            change_text = f"increases damage by {percent}%"
        if perspective == "outgoing":
            return note(
                NOTE_OPPORTUNITY,
                f"{ability} {change_text} from {move_name}",
            )
        return note(
            NOTE_WARNING,
            f"{defender_name}'s {ability} {change_text} from {move_name}",
        )
    return None


def get_damage_ability_notes(
    *,
    defender,
    attacker,
    move,
    ability_rules,
    perspective,
):
    defender_types = get_battle_types(defender)
    type_multiplier = get_type_multiplier(
        move.get("Type"),
        defender_types,
    )
    # If typing already makes the move ineffective, do not credit the
    # defender's Ability for the immunity.
    if type_multiplier == 0:
        return []
    notes = []
    for rule in get_applicable_ability_rules(
        defender,
        move,
        ability_rules,
        type_multiplier,
        attacker,
    ):
        built_note = build_damage_ability_note(
            defender=defender,
            move=move,
            rule=rule,
            perspective=perspective,
        )
        if built_note:
            notes.append(built_note)
    return notes


def get_blocked_move_ability_notes(
    *,
    attacker,
    defender,
    attacker_moves,
    ability_rules,
):
    """Explain damaging moves completely blocked by the defender's Ability."""
    notes = []
    defender_types = get_battle_types(defender)
    for move in attacker_moves:
        if (
            move.get("Category") == "Status"
            or not move.get("Power")
        ):
            continue
        type_multiplier = get_type_multiplier(
            move.get("Type"),
            defender_types,
        )
        # A type immunity already blocks this move, so the Ability is not
        # the cause and should not receive a separate blocking note.
        if type_multiplier == 0:
            continue
        applicable_rules = get_applicable_ability_rules(
            defender,
            move,
            ability_rules,
            type_multiplier,
            attacker,
        )
        immunity_rule = next(
            (
                rule
                for rule in applicable_rules
                if rule.get("Effect") == "Immunity"
            ),
            None,
        )
        if immunity_rule is None:
            continue
        ability_name = str(
            immunity_rule.get("Ability")
            or defender.get("Ability")
            or "The opponent's Ability"
        )
        move_name = str(
            move.get("Move")
            or "This move"
        )
        notes.append(
            note(
                NOTE_WARNING,
                f"{ability_name} blocks {move_name}",
            )
        )
    return dedupe_notes(notes)


def get_ability_bypass_note(
    *,
    attacker,
    defender,
    move,
    ability_rules,
):
    """Explain when an attacking Ability bypasses a defensive immunity."""
    if not move or not move.get("Power"):
        return None
    attacker_ability = attacker.get("Ability")
    defender_ability = defender.get("Ability")
    if not attacker_ability or not defender_ability:
        return None
    bypasses_defender_ability = any(
        rule.get("Ability") == attacker_ability
        and rule.get("Effect") == "AbilityBypass"
        and rule.get("TargetType") == "DefenderAbility"
        for rule in ability_rules
    )
    if not bypasses_defender_ability:
        return None
    defender_types = get_battle_types(defender)
    type_multiplier = get_type_multiplier(
        move.get("Type"),
        defender_types,
    )
    # Ability bypass does not override an ordinary type immunity.
    if type_multiplier == 0:
        return None
    would_block_move = any(
        rule.get("Effect") == "Immunity"
        for rule in get_applicable_ability_rules(
            defender, move, ability_rules, type_multiplier,
            context=context_for_pair(attacker, defender),
        )
    )
    if not would_block_move:
        return None
    attacker_name = attacker.get("Pokemon", "The opponent")
    return note(
        NOTE_WARNING,
        (
            f"{attacker_name}'s {attacker_ability} bypasses "
            f"{defender_ability}"
        ),
    )
# ---------- Deterministic weather notes ----------


def get_weather_source_ability(attacker, defender, weather):
    """Return the Ability name responsible for guaranteed modeled weather."""
    if not weather:
        return None
    source_abilities = []
    for pokemon in (attacker, defender):
        ability = pokemon.get("Ability")
        if (
            WEATHER_SETTING_ABILITIES.get(ability) == weather
            and ability not in source_abilities
        ):
            source_abilities.append(ability)
    if len(source_abilities) == 1:
        return source_abilities[0]
    return None


def get_weather_effect_note(
    *,
    attacker,
    defender,
    move,
    perspective,
    modeled_weather=None,
    context=None,
):
    """Explain only the weather actually modeled for this move in SV."""
    if not move or move.get("Category") == "Status":
        return None
    context = context_for_pair(attacker, defender, context)
    sv = context.mechanics_family == "sv"
    weather = modeled_weather if sv else get_guaranteed_weather(attacker, defender)
    if not weather:
        return None
    source_ability = None if sv else get_weather_source_ability(attacker, defender, weather)
    damage_multiplier = get_weather_damage_multiplier(move, weather, context=context)
    if damage_multiplier != 1:
        move_type = str(move.get("Type") or "move")
        if weather == "Sun":
            weather_text = "harsh sunlight"
        elif weather == "Rain":
            weather_text = "rain"
        else:
            weather_text = weather.lower()
        source_text = (
            f"{source_ability}'s {weather_text}"
            if source_ability
            else weather_text.capitalize()
        )
        if damage_multiplier > 1:
            category = (
                NOTE_OPPORTUNITY
                if perspective == "outgoing"
                else NOTE_WARNING
            )
            effect_text = "boosts"
        else:
            category = (
                NOTE_CAUTION
                if perspective == "outgoing"
                else NOTE_INFO
            )
            effect_text = "weakens"
        percent = format_percent_change(damage_multiplier)
        return note(
            category,
            (
                f"{source_text} {effect_text} "
                f"{move.get('Move') if sv and move.get('Move') in {'Hydro Steam', 'Solar Beam', 'Solar Blade'} else move_type + '-type'} "
                f"damage by {percent}%"
            ),
        )
    defense_multiplier = get_weather_defense_stat_multiplier(defender, move, weather, context=context)
    if defense_multiplier > 1:
        defender_name = str(
            defender.get("Pokemon")
            or "The defending Pokémon"
        )
        source_text = (
            f"{source_ability}'s sandstorm"
            if source_ability
            else weather
        )
        percent = round((defense_multiplier - 1) * 100)
        category = (
            NOTE_CAUTION
            if perspective == "outgoing"
            else NOTE_INFO
        )
        return note(
            category,
            (
                f"{source_text} raises {defender_name}'s "
                f"{'Defense' if weather == 'Snow' else 'Sp. Def'} by {percent}%"
            ),
        )
    return None
# ---------- Tactical ability notes ----------


def build_tactical_note(rule, best_move, move_name, has_ohko_note):
    target_type = rule.get("TargetType")
    ability = rule.get("Ability")
    if target_type == "OHKO" and has_ohko_note:
        return note(NOTE_WARNING, "Sturdy may prevent OHKO")
    if target_type == "Contact" and move_makes_contact(best_move):
        return note(NOTE_CAUTION, f"{move_name} will trigger {ability}")
    if target_type == "Faint" and has_ohko_note:
        return note(NOTE_CAUTION, f"{ability} may trigger if the target faints")
    return None


def get_tactical_ability_notes(defender, best_move, ability_rules, has_ohko_note):
    notes = []
    defender_ability = defender.get("Ability")
    move_name = best_move.get("Move", "This move")
    if not defender_ability:
        return notes
    for rule in ability_rules:
        if rule.get("Ability") != defender_ability:
            continue
        if rule.get("Effect") != "Tactical":
            continue
        built_note = build_tactical_note(
            rule,
            best_move,
            move_name,
            has_ohko_note
        )
        if built_note:
            notes.append(built_note)
    return notes
def get_conditional_ability_notes(attacker, defender, attacker_moves, opponent_moves, ability_rules):
    """Presentation only: never infer a trigger, status, hazard or stat stage."""
    if not is_sv(attacker, defender):
        return []
    notes = []
    def damaging(moves):
        return [m for m in moves if m.get("Category") in {"Physical", "Special"}]
    for holder, other, own_moves, opposing_moves, own in (
        (attacker, defender, attacker_moves, opponent_moves, True),
        (defender, attacker, opponent_moves, attacker_moves, False),
    ):
        ability = holder.get("Ability")
        name = holder.get("Nickname") or holder.get("Pokemon") or "The Pokémon"
        category = NOTE_OPPORTUNITY if own else NOTE_CAUTION
        prefix = f"{name}'s {ability}"
        attacks = damaging(opposing_moves)
        own_attacks = damaging(own_moves)
        text = None
        if ability == "Guard Dog" and other.get("Ability") == "Intimidate":
            text = f"{prefix} reverses Intimidate into a one-stage Attack increase."
        elif ability == "Toxic Debris" and any(m.get("Category") == "Physical" for m in attacks):
            text = f"{prefix} may establish Toxic Spikes when hit by physical attacks, potentially poisoning subsequent opponents on entry."
        elif ability == "Toxic Chain" and own_attacks and not status_block_reason(holder, other, own_attacks[0], "poison", targeted=False, ability_rules=ability_rules):
            text = f"{prefix} may badly poison the target with a damaging move."
        elif ability == "Anger Shell" and attacks:
            text = f"{prefix} can raise Attack, Special Attack and Speed while lowering Defense and Special Defense when an attack reduces its HP to half or below."
        elif ability == "Electromorphosis" and attacks and any(get_effective_move_type(holder, m) == "Electric" for m in own_attacks):
            text = f"{prefix} can charge its next Electric attack after taking damage."
        elif ability == "Wind Power" and any(move_is_wind(m) for m in attacks) and any(get_effective_move_type(holder, m) == "Electric" for m in own_attacks):
            text = f"{prefix} can charge its next Electric attack if hit by a wind move."
        elif ability == "Wind Rider" and any(move_is_wind(m) for m in opposing_moves):
            if any(any(r.get("Ability") == ability and r.get("Effect") == "Immunity"
                       for r in get_applicable_ability_rules(holder, m, ability_rules, 1, other))
                   for m in opposing_moves if move_is_wind(m)):
                text = f"{prefix} can raise Attack when it blocks a wind move."
        elif ability in {"Thermal Exchange", "Well-Baked Body"}:
            fire = [m for m in attacks if get_effective_move_type(other, m) == "Fire"]
            if ability == "Well-Baked Body":
                fire = [m for m in fire if any(r.get("Ability") == ability and r.get("Effect") == "Immunity" for r in get_applicable_ability_rules(holder, dict(m, Type="Fire"), ability_rules, 1, other))]
            if fire:
                stat = "Attack" if ability == "Thermal Exchange" else "Defense"
                text = f"{prefix} can raise {stat} in response to a qualifying Fire attack."
        elif ability == "Supreme Overlord" and own_attacks:
            text = f"{prefix} may increase damage based on previously defeated allies."
        if text:
            notes.append(note(category, text))
    return notes


def get_opportunist_setup_note(attacker, defender, setup_move):
    """Warn only for the actual selected setup move, without copying stages."""
    if (not is_sv(attacker, defender) or defender.get("Ability") != "Opportunist"
            or setup_move.get("StageChangeTarget") != "User"
            or not any((setup_move.get(key) or 0) > 0 for key in
                       ("AtkStageChange", "DefStageChange", "SpAStageChange", "SpDStageChange", "SpeStageChange"))):
        return None
    return note(NOTE_CAUTION, f"{defender.get('Pokemon') or 'The opponent'}'s Opportunist can copy the stat increases from {setup_move.get('Move')}; copied boosts are not modeled.")

# ---------- Tactical item notes ----------


def pokemon_has_status_move(pokemon):
    return any(
        pokemon.get(f"Move{slot}Category") == "Status"
        for slot in range(1, 5)
    )


def get_tactical_item_notes(
    attacker,
    defender,
    best_move,
    worst_move,
    has_ohko_note,
):
    notes = []
    attacker_item = attacker.get("Held Item")
    defender_item = defender.get("Held Item")
    best_move_name = best_move.get(
        "Move",
        "This move",
    )
    if attacker_item == "Life Orb":
        notes.append(
            note(
                NOTE_CAUTION,
                "Life Orb recoil follows successful damaging attacks",
            )
        )
    if attacker_item in {
        "Choice Band",
        "Choice Specs",
        "Choice Scarf",
    }:
        notes.append(
            note(
                NOTE_INFO,
                f"{attacker_item} locks the user into its first selected move",
            )
        )
    if (
        attacker_item == "Assault Vest"
        and pokemon_has_status_move(attacker)
    ):
        notes.append(
            note(
                NOTE_WARNING,
                "Assault Vest prevents the use of status moves",
            )
        )
    if (
        defender_item == "Rocky Helmet"
        and move_makes_contact(best_move)
    ):
        notes.append(
            note(
                NOTE_CAUTION,
                f"{best_move_name} will trigger Rocky Helmet",
            )
        )
    if (
        defender_item == "Focus Sash"
        and has_ohko_note
    ):
        notes.append(
            note(
                NOTE_WARNING,
                "Focus Sash may prevent an OHKO at full HP",
            )
        )
    if (
        attacker_item == "Focus Sash"
        and worst_move
    ):
        notes.append(
            note(
                NOTE_INFO,
                "Focus Sash may preserve 1 HP from a lethal hit at full HP",
            )
        )
    return notes
# ---------- Move mechanics notes ----------


def get_priority_notes(best_move, worst_move, opponent):
    notes = []
    opponent_name = opponent.get("Pokemon", "The opponent")
    opponent_move_name = worst_move.get("Move", "its move")
    best_move_name = best_move.get("Move", "Your move")
    player_has_priority = move_has_priority(best_move)
    opponent_has_priority = move_has_priority(worst_move)
    if player_has_priority and opponent_has_priority:
        notes.append(note(NOTE_INFO, "Both sides have priority"))
    elif player_has_priority:
        notes.append(note(NOTE_INFO, f"{best_move_name} has priority"))
    elif opponent_has_priority:
        if worst_move.get("Power", 0) >= 70:
            notes.append(note(NOTE_WARNING, f"{opponent_name}'s {opponent_move_name} is powerful and has priority"))
        else:
            notes.append(note(NOTE_CAUTION, f"{opponent_name}'s {opponent_move_name} has priority"))
    return notes


def get_activation_condition_notes(defender, best_move, opponent_moves):
    notes = []
    opponent_name = defender.get("Pokemon", "The opponent")
    best_move_name = best_move.get("Move", "This move")
    best_move_category = best_move.get("Category")
    best_move_power = best_move.get("Power", 0)
    for opponent_move in opponent_moves:
        move_name = opponent_move.get("Move")
        condition = opponent_move.get("ActivationCondition")
        if not move_name or not condition:
            continue
        if condition == "RequiresTargetContactMove" and move_makes_contact(best_move):
            notes.append(note(NOTE_WARNING, f"{best_move_name} may trigger {opponent_name}'s {move_name}"))
        if condition == "RequiresTargetPhysicalMove" and best_move_category == "Physical":
            notes.append(note(NOTE_WARNING, f"Physical attacks may trigger {opponent_name}'s {move_name}"))
        if condition == "RequiresTargetSpecialMove" and best_move_category == "Special":
            notes.append(note(NOTE_WARNING, f"Special attacks may trigger {opponent_name}'s {move_name}"))
        if condition == "RequiresTargetDamagingMove" and best_move_power and best_move_power > 0:
            notes.append(note(NOTE_WARNING, f"{opponent_name}'s {move_name} can punish damaging attacks"))
        if (
            condition == "RequiresFirstTurn"
            and opponent_move.get("Power", 0) >= 70
            and move_has_priority(opponent_move)
        ):
            notes.append(note(NOTE_WARNING, f"{opponent_name}'s {move_name} is powerful and has priority"))
    return notes


def get_move_mechanics_notes(defender, best_move, worst_move, opponent_moves):
    notes = []
    notes.extend(get_priority_notes(best_move, worst_move, defender))
    notes.extend(get_activation_condition_notes(defender, best_move, opponent_moves))
    return dedupe_notes(notes)
# ---------- Incoming move helpers ----------


def get_move_type_list(pokemon):
    moves = []
    for slot in range(1, 5):
        move_name = pokemon.get(f"Move{slot}")
        move_type = pokemon.get(f"Move{slot}Type")
        if pokemon.get(BATTLE_GAME_KEY) in ("Scarlet", "Violet"):
            move_type = get_effective_move_type(pokemon, {"Move": move_name, "Type": move_type, "Category": pokemon.get(f"Move{slot}Category")})
        move_power = pokemon.get(f"Move{slot}Power")
        move_category = pokemon.get(f"Move{slot}Category")
        if not move_name or not move_type:
            continue
        # Defensive resistance/immunity language should only consider
        # moves that can actually deal damage.
        if move_category not in {"Physical", "Special"}:
            continue
        moves.append({
            "Move": move_name,
            "Type": move_type,
            "Power": move_power,
            "Category": move_category,
            "MakesContact": pokemon.get(
                f"Move{slot}MakesContact"
            ),
            "MechanicsTags": pokemon.get(
                f"Move{slot}MechanicsTags",
                [],
            ),
        })
    return moves


def get_immune_and_resisted_types(
    pokemon,
    opponent,
    ability_rules,
    opponent_moves=None,
):
    pokemon_types = get_battle_types(pokemon)
    immune_types = []
    resisted_types = []
    moves = (
        opponent_moves
        if opponent_moves is not None
        else get_move_type_list(opponent)
    )
    for move in moves:
        move_type = move.get("Type")
        if not move_type:
            continue
        type_multiplier = get_type_multiplier(
            move_type,
            pokemon_types,
        )
        ability_multiplier = get_ability_multiplier(
            pokemon,
            move,
            ability_rules,
            type_multiplier,
            opponent,
        )
        final_multiplier = (
            type_multiplier
            * ability_multiplier
        )
        if final_multiplier == 0:
            if type_multiplier != 0 and priority_block_reason(opponent, pokemon, move, ability_rules=ability_rules):
                continue  # individual moves, not the entire type
            immune_types.append(move_type)
        elif 0 < final_multiplier < 1:
            resisted_types.append(move_type)
    return (
        unique_text_list(immune_types),
        unique_text_list(resisted_types),
    )


def has_ability_immunity(
    pokemon,
    opponent,
    ability_rules,
    opponent_moves=None,
):
    pokemon_types = get_battle_types(pokemon)
    moves = (
        opponent_moves
        if opponent_moves is not None
        else get_move_type_list(opponent)
    )
    for move in moves:
        move_type = move.get("Type")
        if not move_type:
            continue
        type_multiplier = get_type_multiplier(
            move_type,
            pokemon_types,
        )
        # Ability immunity only counts here when the Ability independently
        # changes a move that typing would otherwise allow to hit.
        if type_multiplier == 0:
            continue
        ability_multiplier = get_ability_multiplier(
            pokemon,
            move,
            ability_rules,
            type_multiplier,
            opponent,
        )
        if ability_multiplier == 0:
            return True
    return False


def has_type_immunity(pokemon, opponent):
    pokemon_types = get_battle_types(pokemon)
    for move in get_move_type_list(opponent):
        if get_type_multiplier(move["Type"], pokemon_types) == 0:
            return True
    return False
# ---------- Opportunity notes ----------


def get_status_boosted_move_notes(attacker, team_status_effects, defender=None, attacker_moves=()):
    notes = []
    for attack, statuses in (("Hex", {"Burn", "Paralysis", "Poison", "Sleep", "Freeze"}),
                             ("Venoshock", {"Poison"})):
        available = statuses.intersection(team_status_effects)
        if not available or not pokemon_knows_move(attacker, attack):
            continue
        own = any(m.get("StatusEffect") in available and m.get("Move") != "Toxic Spikes"
                  and not status_block_reason(attacker, defender or {}, m, m["StatusEffect"])
                  for m in attacker_moves)
        condition = "poison" if attack == "Venoshock" else "a major status"
        source = "This Pokémon" if own else "A teammate"
        notes.append(note(NOTE_OPPORTUNITY, f"{source} can enable {attack} by inflicting {condition}."))
    return notes
# ---------- OHKO notes ----------


def build_offensive_ohko_note(
    minimum_damage,
    maximum_damage,
    target_hp,
    possible_minimum_damage,
    possible_maximum_damage,
    possible_target_hp,
    team_moves_second,
    likely_survives_first_hit,
    has_incoming_damage,
):
    """Build an OHKO note from a modeled damage range.
    "Likely" remains conservative: the minimum modeled roll must reach the
    target's modeled HP using the opponent record's full 31-IV approximation.
    "Possible" is intentionally a little less strict so high-HP targets do
    not suppress every useful KO note. For that branch, the Compass checks the
    maximum modeled roll against an average-IV bulk estimate (16 IVs).
    The language remains intentionally non-promissory because the Compass
    cannot know every live battle-state choice, including defensive boosts.
    """
    if (
        minimum_damage is None
        or maximum_damage is None
        or target_hp is None
        or target_hp <= 0
    ):
        return None
    meets_likely_ohko = minimum_damage >= target_hp
    if (
        possible_minimum_damage is None
        or possible_maximum_damage is None
        or possible_target_hp is None
        or possible_target_hp <= 0
    ):
        meets_possible_ohko = (
            not meets_likely_ohko
            and maximum_damage >= target_hp
        )
    else:
        meets_possible_ohko = (
            not meets_likely_ohko
            and possible_maximum_damage >= possible_target_hp
        )
    if (
        team_moves_second
        and has_incoming_damage
        and likely_survives_first_hit
        and meets_likely_ohko
    ):
        return note(NOTE_INFO, "Likely Survival OHKO")
    if (
        team_moves_second
        and has_incoming_damage
        and likely_survives_first_hit
        and meets_possible_ohko
    ):
        return note(NOTE_INFO, "Possible Survival OHKO")
    if (not team_moves_second) or (not has_incoming_damage):
        if meets_likely_ohko:
            return note(NOTE_INFO, "Likely OHKO")
        if meets_possible_ohko:
            return note(NOTE_INFO, "Possible OHKO")
    return None


def build_incoming_ohko_note(
    is_immune,
    minimum_damage,
    maximum_damage,
    target_hp,
):
    """Build an incoming OHKO note from modeled minimum and maximum damage."""
    if (
        is_immune
        or minimum_damage is None
        or maximum_damage is None
        or target_hp is None
        or target_hp <= 0
    ):
        return None
    if minimum_damage >= target_hp:
        return note(NOTE_WARNING, "Likely Incoming OHKO")
    if maximum_damage >= target_hp:
        return note(NOTE_CAUTION, "Possible Incoming OHKO")
    return None
# ---------- Battle Notes ----------


def build_unmodeled_incoming_damage_note(attacker, defender, move, worst_score=None):
    """Caller confirms that an unmodeled damaging move is not blocked."""
    name = move.get("Move", "This move")
    target = attacker.get("Pokemon", "this Pokémon")
    conditional = move.get("ActivationCondition") not in (None, "Always") or name == "Comeuppance"
    qualifier = " if triggered" if conditional else ""
    return note(NOTE_CAUTION, f"{name} can hit {target}{qualifier}, but its damage is not modeled.")


def build_battle_notes(
    attacker,
    defender,
    best_move,
    best_score,
    worst_move,
    worst_score,
    ratio,
    ability_rules=None,
    boosted_body_press_score=None,
    team_status_effects=None,
    opponent_moves=None,
    best_hp_ratio=None,
    incoming_hp_ratio=None,
    team_moves_second=False,
    likely_survives_first_hit=False,
    dmax_note="",
    items=None,
    attacker_moves=None,
    offensive_min_damage=None,
    offensive_max_damage=None,
    offensive_target_hp=None,
    offensive_possible_min_damage=None,
    offensive_possible_max_damage=None,
    offensive_possible_target_hp=None,
    incoming_min_damage=None,
    incoming_max_damage=None,
    incoming_target_hp=None,
    *, modeled_weather=None, context=None,
):
    if ability_rules is None:
        ability_rules = []
    if team_status_effects is None:
        team_status_effects = set()
    if opponent_moves is None:
        opponent_moves = []
    if items is None:
        items = []
    if attacker_moves is None:
        attacker_moves = []
    context = context_for_pair(attacker, defender, context)
    best_move = resolve_item_contact(attacker, best_move, context=context)
    if worst_move:
        worst_move = resolve_item_contact(defender, worst_move, context=context.reversed())
    notes = []
    if context.mechanics_family == "sv":
        if attacker.get("Held Item") == "Punching Glove" and move_is_punching(best_move):
            notes.append(note(NOTE_INFO, f"Punching Glove prevents {best_move.get('Move')} from making contact and provides a 10% base-power modifier."))
            if attacker.get("Ability") == "Tough Claws":
                notes.append(note(NOTE_CAUTION, "Punching Glove removes the Tough Claws bonus for punching moves."))
        if attacker.get("Held Item") == "Loaded Dice" and attacker.get("Ability") != "Skill Link" and move_has_variable_two_to_five_hits(best_move):
            notes.append(note(NOTE_INFO, "Loaded Dice damage estimates assume 4.5 hits; the actual move hits four or five times if it connects."))
    # Explain average-hit projections where the player might otherwise read
    # the random damage band as a guarantee about the number of strikes.
    for user, target, selected_move, ctx, label in (
        (attacker, defender, best_move, context, "Outgoing"),
        (defender, attacker, worst_move, context.reversed(), "Incoming"),
    ):
        if not selected_move:
            continue
        name = selected_move.get("Move")
        if accuracy_dependent_strikes(user, selected_move, target):
            notes.append(note(NOTE_INFO, f"{label} {name} damage assumes the first strike connects and averages subsequent strikes; actual damage varies with the number of hits."))
            if ctx.mechanics_family == "sv" and user.get("Held Item") == "Loaded Dice":
                notes.append(note(NOTE_CAUTION, f"Loaded Dice's special interaction with {name} is not included in the estimate."))
        elif move_has_variable_two_to_five_hits(selected_move):
            hits = modeled_hit_count(user, selected_move, items, context=ctx)
            if hits == 5:
                notes.append(note(NOTE_INFO, f"{label} {name}: Skill Link guarantees five hits if the move connects."))
            elif not (label == "Outgoing" and hits == 4.5):
                notes.append(note(NOTE_INFO, f"{label} {name} estimates assume {hits:g} hits; the actual strike count may vary."))
        if name == "Surging Strikes":
            notes.append(note(NOTE_CAUTION, f"{label} Surging Strikes always lands critical hits when possible; critical-hit damage is not included in the estimate."))
    if context.mechanics_family == "sv":
        caveats = {
            "Rage Fist": "uses its initial 50 power; prior hits are not tracked.",
            "Last Respects": "uses its initial 50 power; fainted allies are not tracked.",
            "Ruination": "depends on remaining target HP; damage is not estimated.",
            "Comeuppance": "depends on previously received damage; damage is not estimated.",
            "Glaive Rush": "exposes its user to double damage until its next turn; follow-up damage is not simulated.",
            "Double Shock": "requires active Electric typing; without Electric Terastallization, repeat use after losing that type is not simulated.",
            "Flower Trick": "always critically hits when possible; critical-hit damage is not estimated.",
            "Gigaton Hammer": "cannot be used on consecutive turns; turn history is not tracked.",
            "Fillet Away": "costs half the user's maximum HP; not used in automatic setup projections.",
            "Shed Tail": "costs half the user's maximum HP to create a substitute; the HP cost and substitute are not simulated.",
            "Salt Cure": "ongoing damage is not included in the estimate.",
        }
        for user, target, selected, ctx, label in ((attacker, defender, best_move, context, "Outgoing"), (defender, attacker, worst_move, context.reversed(), "Incoming")):
            if selected and selected.get("Move") in {"Collision Course", "Electro Drift"}:
                from engine.mechanics import get_effective_pokemon_types
                if get_type_multiplier(selected.get("Type"), get_effective_pokemon_types(target, context=ctx)) > 1:
                    notes.append(note(NOTE_INFO, f"{label} {selected['Move']} includes its additional super-effective power bonus."))
        for label, selected, equipped in (("Outgoing", best_move, attacker_moves), ("Incoming", worst_move, opponent_moves)):
            for name in dict.fromkeys(m.get("Move") for m in [selected, *equipped] if m):
                if name in caveats:
                    notes.append(note(NOTE_CAUTION, f"{label} {name}: {caveats[name]}"))
    from engine.calculations import incoming_damage_profile
    is_immune, unknown_incoming = incoming_damage_profile(defender, attacker,
        opponent_moves or ([worst_move] if worst_move else []), items, ability_rules,
        weather_override=modeled_weather, context=context.reversed())
    has_incoming_damage = worst_score > 0 or bool(unknown_incoming)
    if unknown_incoming:
        likely_survives_first_hit = False
    offensive_ohko_note = build_offensive_ohko_note(
        offensive_min_damage,
        offensive_max_damage,
        offensive_target_hp,
        offensive_possible_min_damage,
        offensive_possible_max_damage,
        offensive_possible_target_hp,
        team_moves_second,
        likely_survives_first_hit,
        has_incoming_damage,
    )
    incoming_ohko_note = build_incoming_ohko_note(
        is_immune,
        incoming_min_damage,
        incoming_max_damage,
        incoming_target_hp,
    )
    has_ohko_note = offensive_ohko_note is not None
    aegislash_stance_note = get_aegislash_stance_note(attacker)
    if aegislash_stance_note:
        notes.append(aegislash_stance_note)
    if dmax_note:
        notes.append(note(NOTE_INFO, dmax_note))
    if is_immune:
        notes.append(note(NOTE_INFO, "Immune to opponent's attacks"))
        if attacker.get("Held Item") == "Air Balloon":
            notes.append(note(NOTE_CAUTION, "Air Balloon's Ground immunity lasts only while the balloon is intact."))
    elif worst_score == 0 and not unknown_incoming:
        if not any(m.get("Category") in {"Physical", "Special"} for m in opponent_moves):
            notes.append(note(NOTE_INFO, "The opponent has no known direct damaging moves."))
        else:
            notes.append(note(NOTE_INFO, "No incoming damage is modeled under the current battle conditions."))
    for move in unknown_incoming:
        notes.append(build_unmodeled_incoming_damage_note(attacker, defender, move))
    if unknown_incoming:
        notes.append(note(NOTE_CAUTION, "Matchup Strength is approximate; incoming damage and survival cannot be fully evaluated."))
        if worst_score == 0:
            notes.append(note(NOTE_INFO, "No incoming damage estimate is available; the neutral matchup ratio is a ranking fallback only."))
    if offensive_ohko_note:
        notes.append(offensive_ohko_note)
    if incoming_ohko_note:
        notes.append(incoming_ohko_note)
    notes.extend(
        get_damage_ability_notes(
            defender=defender,
            attacker=attacker,
            move=best_move,
            ability_rules=ability_rules,
            perspective="outgoing",
        )
    )
    outgoing_weather_note = get_weather_effect_note(
        attacker=attacker,
        defender=defender,
        move=best_move,
        perspective="outgoing",
        modeled_weather=modeled_weather, context=context,
    )
    if outgoing_weather_note:
        notes.append(outgoing_weather_note)
    notes.extend(
        get_blocked_move_ability_notes(
            attacker=attacker,
            defender=defender,
            attacker_moves=attacker_moves,
            ability_rules=ability_rules,
        )
    )
    if is_sv(attacker, defender):
        for move in attacker_moves:
            name = str(move.get("Move") or "")
            effect = move.get("StatusEffect") or ({"Leech Seed": "seed", "Yawn": "sleep", "Confuse Ray": "confusion", "Salt Cure": "salt cure", "Baneful Bunker": "poison"}.get(name))
            if not effect and name not in {"Strength Sap", "Screech", "Taunt", "Encore"}:
                continue
            reason = status_block_reason(attacker, defender, move, effect, targeted=name not in {"Toxic Spikes", "Baneful Bunker"}, ability_rules=ability_rules)
            if reason:
                scope = "secondary effect" if move.get("Category") != "Status" else "effect" if name == "Baneful Bunker" else "effect on this target" if name == "Toxic Spikes" else "setup"
                notes.append(note(NOTE_CAUTION, f"{name} {scope}: {reason}"))
    if worst_move:
        notes.extend(
            get_damage_ability_notes(
                defender=attacker,
                attacker=defender,
                move=worst_move,
                ability_rules=ability_rules,
                perspective="incoming",
            )
        )
        bypass_note = get_ability_bypass_note(
            attacker=defender,
            defender=attacker,
            move=worst_move,
            ability_rules=ability_rules,
        )
        if bypass_note:
            notes.append(bypass_note)
        incoming_weather_note = get_weather_effect_note(
            attacker=defender,
            defender=attacker,
            move=worst_move,
            perspective="incoming",
            modeled_weather=modeled_weather,
            context=context.reversed() if context is not None else None,
        )
        if incoming_weather_note:
            notes.append(incoming_weather_note)
    if (
        not (incoming_ohko_note and incoming_ohko_note["text"].startswith("Likely"))
        and boosted_body_press_score
        and best_move.get("Move") != "Body Press"
        and boosted_body_press_score > best_score
    ):
        notes.append(note(NOTE_OPPORTUNITY, "One Iron Defense makes Body Press the strongest move"))
    if not (incoming_ohko_note and incoming_ohko_note["text"].startswith("Likely")):
        notes.extend(get_status_boosted_move_notes(attacker, team_status_effects, defender, attacker_moves))
    notes.extend(
        get_tactical_ability_notes(
            defender,
            best_move,
            ability_rules,
            has_ohko_note
        )
    )
    notes.extend(get_conditional_ability_notes(
        attacker, defender, attacker_moves, opponent_moves, ability_rules,
    ))
    notes.extend(
        get_tactical_item_notes(
            attacker,
            defender,
            best_move,
            worst_move,
            has_ohko_note,
        )
    )
    notes.extend(
        get_move_mechanics_notes(
            defender,
            best_move,
            worst_move,
            opponent_moves
        )
    )
    return dedupe_notes(notes)


def build_notes(*args, **kwargs):
    return note_text(build_battle_notes(*args, **kwargs))
# ---------- Recommendation text ----------


def get_second_largest(values):
    sorted_values = sorted(values, reverse=True)
    if len(sorted_values) < 2:
        return sorted_values[0] if sorted_values else 1
    return sorted_values[1]


def get_second_smallest(values):
    sorted_values = sorted(values)
    if len(sorted_values) < 2:
        return sorted_values[0] if sorted_values else 1
    return sorted_values[1]


def get_why_code(
    selected_result,
    all_results,
    opponent,
    ability_rules,
    opponent_moves=None,
):
    best_scores = [result["best_score"] for result in all_results]
    worst_scores = [result["worst_score"] for result in all_results]
    selected_best_score = selected_result["best_score"]
    selected_worst_score = selected_result["worst_score"]
    selected_ratio = selected_result["ratio"]
    selected_pokemon = selected_result["pokemon"]
    second_best_score = get_second_largest(best_scores)
    second_lowest_worst_score = get_second_smallest(worst_scores)
    off_adv_ratio = selected_best_score / second_best_score if second_best_score else selected_best_score
    def_adv_ratio = second_lowest_worst_score / selected_worst_score if selected_worst_score else 999
    overwhelming_results = [
        result
        for result in all_results
        if result["best_score"] > 300 and result["ratio"] > 10
    ]
    has_overwhelming_offense = (
        selected_best_score > 300
        and selected_ratio > 10
    )
    any_overwhelming = len(overwhelming_results) > 0
    best_overwhelming_ratio = max(
        [result["ratio"] for result in overwhelming_results],
        default=None
    )
    ability_immunity = has_ability_immunity(
        selected_pokemon,
        opponent,
        ability_rules,
        opponent_moves,
    )
    type_immunity = has_type_immunity(
        selected_pokemon,
        opponent
    )
    if (
        any_overwhelming
        and selected_ratio == best_overwhelming_ratio
        and has_overwhelming_offense
    ):
        return 0
    if ability_immunity:
        return 1
    if type_immunity and selected_worst_score == min(worst_scores):
        return 2
    if off_adv_ratio > 1.3 and def_adv_ratio > 1.3:
        return 3
    if off_adv_ratio >= def_adv_ratio * 0.9 and off_adv_ratio > 1.2:
        return 4
    if def_adv_ratio > off_adv_ratio * 1.1 and def_adv_ratio > 1.2:
        return 5
    if selected_ratio >= 0.8:
        return 6
    return 7


def build_durability_reason(
    pokemon,
    opponent,
    ability_rules,
    opponent_moves=None,
):
    # Wind Rider blocks individual wind moves, not every attack of their types.
    # Avoid describing (for example) Heat Wave immunity as Fire immunity.
    if is_sv(opponent, pokemon) and pokemon.get("Ability") in {"Armor Tail", "Dazzling", "Queenly Majesty"}:
        moves = opponent_moves if opponent_moves is not None else get_move_type_list(opponent)
        blocked = [m.get("Move") for m in moves if m.get("Category") in {"Physical", "Special"} and priority_block_reason(opponent, pokemon, m, ability_rules=ability_rules)]
        if blocked:
            return f"{pokemon.get('Pokemon') or 'This Pokémon'}'s {pokemon['Ability']} blocks {unique_text_list(blocked)}"
    if (context_for_pair(opponent, pokemon).mechanics_family == "sv"
            and pokemon.get("Ability") == "Wind Rider"):
        moves = opponent_moves if opponent_moves is not None else get_move_type_list(opponent)
        blocked = []
        for move in moves:
            if move.get("Category") not in {"Physical", "Special"} or not move_is_wind(move):
                continue
            effectiveness = get_type_multiplier(move.get("Type"), get_battle_types(pokemon))
            if effectiveness > 0 and get_ability_multiplier(
                    pokemon, move, ability_rules, effectiveness, opponent) == 0:
                blocked.append(move.get("Move"))
        if blocked:
            name = pokemon.get("Pokemon") or "This Pokémon"
            return f"{name}'s Wind Rider blocks {unique_text_list(blocked)}"
    immune_types, resisted_types = get_immune_and_resisted_types(
        pokemon,
        opponent,
        ability_rules,
        opponent_moves,
    )
    pokemon_name = pokemon.get("Pokemon", "This Pokémon")
    if immune_types and resisted_types:
        return (
            f"{pokemon_name} is immune to {immune_types} attacks "
            f"and resists {resisted_types} attacks"
        )
    if immune_types:
        return f"{pokemon_name} is immune to {immune_types} attacks"
    if resisted_types:
        return f"{pokemon_name} resists {resisted_types} attacks"
    return f"{pokemon_name} has the best durability against this opponent"


def build_why_explanation(
    all_results,
    selected_result,
    opponent,
    ability_rules=None,
    opponent_moves=None,
):
    if ability_rules is None:
        ability_rules = []
    if len(all_results) == 1:
        return "Only Pokemon available"
    selected_pokemon = selected_result["pokemon"]
    worst_score = selected_result["worst_score"]
    if selected_result.get("unknown_incoming"):
        return "Best available modeled matchup; incoming damage is not fully modeled"
    if worst_score == 0 and not selected_result.get("is_immune", True):
        return "No incoming damage is modeled under the current battle conditions"
    if worst_score == 0 and selected_result.get("is_immune", True):
        return build_durability_reason(
            selected_pokemon,
            opponent,
            ability_rules,
            opponent_moves,
        )
    why_code = get_why_code(
        selected_result,
        all_results,
        opponent,
        ability_rules,
        opponent_moves,
    )
    if why_code == 0:
        return "Overwhelming offensive advantage"
    if why_code == 1:
        return build_durability_reason(
            selected_pokemon,
            opponent,
            ability_rules,
            opponent_moves,
        )
    if why_code == 2:
        return build_durability_reason(
            selected_pokemon,
            opponent,
            ability_rules,
            opponent_moves,
        )
    if why_code == 3:
        return "Best overall matchup"
    if why_code == 4:
        return "Strongest attack against this opponent"
    if why_code == 5:
        return build_durability_reason(
            selected_pokemon,
            opponent,
            ability_rules
        )
    if why_code == 6:
        return "Best balance of damage and durability"
    return "Highest overall matchup rating"
