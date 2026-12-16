'''calculations.py'''
from engine.battle_reference_cache import move_reference_lookup
from engine.mechanics import (
    get_stab_multiplier,
    get_type_multiplier,
    get_item_multiplier,
    get_item_damage_multiplier,
    get_item_attack_stat_multiplier,
    get_item_defense_stat_multiplier,
    get_item_speed_multiplier,
    get_item_immunity_multiplier,
    get_ability_multiplier,
    get_applicable_ability_rules,
    get_attack_stat_multiplier,
    get_attack_reduction_multiplier,
    get_move_power_multiplier,
    get_guaranteed_weather,
    get_weather_damage_multiplier,
    get_weather_defense_stat_multiplier,
    get_effective_pokemon_types,
    get_effective_move_type,
    get_active_tera_type,
    get_battle_types,
    galvanize_applies,
    get_ruin_stat_multiplier,
    resolve_item_contact, modeled_hit_count, get_item_hit_multiplier, move_has_variable_two_to_five_hits,
    accuracy_dependent_strikes,
    get_item_power_multiplier, move_is_punching,
)
from engine.battle_context import BattleContext, context_for_pair, BATTLE_GAME_KEY, resolve_battle_context
from engine.notes import note_text, build_battle_notes, build_why_explanation
from engine.status_protection import status_block_reason, is_sv


def is_opponent_record(pokemon):
    return pokemon.get("Trainer") is not None and pokemon.get("Battle") is not None
CONSERVATIVE_OPPONENT_IV = 31
AVERAGE_OPPONENT_IV = 16
OHKO_RECOMMENDATION_CONFIDENCE = 1.10


def approximate_stat(base_stat, level, iv=CONSERVATIVE_OPPONENT_IV):
    return ((2 * base_stat + iv) * level / 100) + 5


def approximate_hp(base_hp, level, iv=CONSERVATIVE_OPPONENT_IV):
    return ((2 * base_hp + iv) * level / 100) + level + 10


def get_stat(pokemon, stat_name, opponent_iv_override=None):
    """Resolve actual player/boss stats or estimate ordinary opponent stats.

    FixedStats bypasses level and IV estimation; HPMultiplier applies only
    to estimated opponent HP, never to the species base stat or player HP.
    """
    if is_opponent_record(pokemon) and pokemon.get("FixedStats") is not True:
        iv = (
            CONSERVATIVE_OPPONENT_IV
            if opponent_iv_override is None
            else opponent_iv_override
        )
        if stat_name == "HP":
            return approximate_hp(
                pokemon[stat_name],
                pokemon["Level"],
                iv,
            ) * pokemon.get("HPMultiplier", 1)
        return approximate_stat(
            pokemon[stat_name],
            pokemon["Level"],
            iv,
        )
    value = pokemon.get(stat_name, 1)
    if stat_name in {"HP", "ATK", "DEF", "SPA", "SPD", "SPE"}:
        return max(float(value or 0), 1.0)
    return value


def get_move_type_multiplier(move, defender_types):
    """Return matchup-aware type effectiveness for special move rules."""
    multiplier = get_type_multiplier(
        move.get("Type"),
        defender_types,
    )
    damage_method = move.get("DamageMethod")
    if (
        damage_method == "WaterSuperEffective"
        and "Water" in defender_types
    ):
        # Ordinary Ice vs Water contributes 0.5x. Freeze-Dry replaces that
        # component with 2x, a net 4x adjustment before the second type.
        multiplier *= 4
    if damage_method == "DualTypeEffectiveness":
        secondary_type = move.get("SecondaryDamageType")
        if secondary_type:
            multiplier *= get_type_multiplier(
                secondary_type,
                defender_types,
            )
    return multiplier


def resolve_move_for_matchup(
    attacker,
    defender,
    move,
    attacker_opponent_iv_override=None,
    defender_opponent_iv_override=None,
    *,
    context: BattleContext | None = None,
):
    """Return a matchup-specific move copy for deterministic custom rules."""
    context = context_for_pair(attacker, defender, context)
    resolved = dict(move)
    # A move can be resolved repeatedly by the VM and calculation helpers.
    # Keep its original type so conversion stays idempotent and reversible.
    if "_galvanize_original_type" in resolved:
        resolved["Type"] = resolved.pop("_galvanize_original_type")
    resolved.pop("_galvanized", None)
    if str(resolved.get("Move") or "").casefold() == "tera blast":
        resolved["Type"] = get_active_tera_type(attacker, context, attacker=True) or "Normal"
    if context.mechanics_family == "sv" and resolved.get("Move") in {"Raging Bull", "Revelation Dance"}:
        resolved["Type"] = get_effective_move_type(dict(attacker, Ability=None), resolved, context=context)
    if galvanize_applies(attacker, resolved, context):
        resolved["_galvanize_original_type"] = resolved["Type"]
        resolved["_galvanized"] = True
    damage_method = move.get("DamageMethod")
    effective_move_type = get_effective_move_type(
        attacker,
        resolved,
        context=context,
    )
    if effective_move_type:
        resolved["Type"] = effective_move_type
    tera_blast_active = (
        str(move.get("Move") or "").casefold() == "tera blast"
        and get_active_tera_type(attacker, context, attacker=True) is not None
    )
    if damage_method == "HigherOffensiveStat" or tera_blast_active:
        attack = get_stat(
            attacker,
            "ATK",
            attacker_opponent_iv_override,
        )
        special_attack = get_stat(
            attacker,
            "SPA",
            attacker_opponent_iv_override,
        )
        resolved["Category"] = (
            "Physical"
            if attack > special_attack
            else "Special"
        )
    elif str(move.get("Move") or "").casefold() == "tera blast":
        # Tera Blast is Special until its user Terastallizes.
        resolved["Category"] = "Special"
    elif damage_method == "BestRawDamageCategory":
        attack = get_stat(
            attacker,
            "ATK",
            attacker_opponent_iv_override,
        )
        special_attack = get_stat(
            attacker,
            "SPA",
            attacker_opponent_iv_override,
        )
        defense = max(
            get_stat(
                defender,
                "DEF",
                defender_opponent_iv_override,
            ),
            1,
        )
        special_defense = max(
            get_stat(
                defender,
                "SPD",
                defender_opponent_iv_override,
            ),
            1,
        )
        physical_forecast = attack / defense
        special_forecast = special_attack / special_defense
        # In-game ties are random. The Compass uses the move's listed
        # Special category as the deterministic tie-break approximation.
        resolved["Category"] = (
            "Physical"
            if physical_forecast > special_forecast
            else "Special"
        )
        # Shell Side Arm makes contact only when it resolves as Physical.
        resolved["MakesContact"] = (
            resolved["Category"] == "Physical"
        )
    if move_has_variable_two_to_five_hits(resolved):
        resolved["Hits"] = 3
    return resolve_item_contact(attacker, resolved, context=context)


def get_relevant_attack_stat(
    attacker,
    move,
    opponent_iv_override=None,
    target=None,
    target_opponent_iv_override=None,
    *, context=None,
):
    damage_method = move.get("DamageMethod")
    owner, iv = attacker, opponent_iv_override
    if damage_method == "UseDEF":
        stat = "DEF"
    elif damage_method == "TargetATK" and target is not None:
        owner, iv = target, target_opponent_iv_override
        stat = "ATK"
    elif move.get("Category") == "Physical":
        stat = "ATK"
    elif move.get("Category") == "Special":
        stat = "SPA"
    else:
        return 0
    # Body Press and Foul Play borrow a raw stat (and its stages), but
    # damage still uses the move user's Attack modifiers. In particular,
    # Sword of Ruin does not reduce Body Press's offensive stat, and Wo-Chien
    # does not reduce its own Foul Play via Tablets of Ruin.
    modifier_stat = "ATK" if damage_method in {"UseDEF", "TargetATK"} else stat
    return get_stat(owner, stat, iv) * get_ruin_stat_multiplier(
        attacker, target or {}, modifier_stat, context,
    )


def get_relevant_defense_stat(defender, move, opponent_iv_override=None, *, attacker=None, context=None):
    damage_method = move.get("DamageMethod")
    if damage_method == "TargetDEFasSPD" or move.get("Category") == "Physical":
        stat = "DEF"
    elif move.get("Category") == "Special":
        stat = "SPD"
    else:
        return 1
    return get_stat(defender, stat, opponent_iv_override) * get_ruin_stat_multiplier(defender, attacker or {}, stat, context)


def get_effective_move_power(
    attacker,
    defender,
    move,
    items=None,
    attacker_opponent_iv_override=None,
    defender_opponent_iv_override=None,
    *, context=None,
):
    """Return the modeled base power for the current matchup.
    Most moves use the stored Power value directly. Damage methods that can
    be derived from information the Compass already has may calculate their
    power here without requiring additional battle-state input.
    """
    if items is None:
        items = []
    context = context_for_pair(attacker, defender, context)
    if context.mechanics_family == "sv" and move.get("Move") == "Double Shock":
        active_type = get_active_tera_type(attacker, context, attacker=True)
        if "Electric" not in ([active_type] if active_type else [attacker.get("Type1"), attacker.get("Type2")]):
            return 0
    damage_method = move.get("DamageMethod")
    if damage_method == "SpeedRatioInverse":
        user_speed = (
            get_stat(
                attacker,
                "SPE",
                attacker_opponent_iv_override,
            )
            * get_item_speed_multiplier(attacker, items)
        )
        target_speed = (
            get_stat(
                defender,
                "SPE",
                defender_opponent_iv_override,
            )
            * get_item_speed_multiplier(defender, items)
        )
        # Generation VI onward sets Gyro Ball to 1 BP if the user's
        # effective Speed rounds down to 0. get_stat() normally keeps
        # modeled Speed positive, but retain the guard for completeness.
        if user_speed <= 0:
            return 1
        return min(
            150,
            max(
                1,
                int(25 * target_speed / user_speed) + 1,
            ),
        )
    if damage_method == "SpeedRatioDirect":
        user_speed = (
            get_stat(
                attacker,
                "SPE",
                attacker_opponent_iv_override,
            )
            * get_item_speed_multiplier(attacker, items)
        )
        target_speed = (
            get_stat(
                defender,
                "SPE",
                defender_opponent_iv_override,
            )
            * get_item_speed_multiplier(defender, items)
        )
        # Electro Ball uses discrete power brackets based on the target's
        # effective Speed as a proportion of the user's effective Speed.
        # Battle-state Speed changes are intentionally outside the Compass's
        # limited-input model, but modeled held-item Speed multipliers apply.
        if user_speed <= 0:
            return 40
        speed_ratio = target_speed / user_speed
        if speed_ratio >= 1:
            return 40
        if speed_ratio > 0.5:
            return 60
        if speed_ratio > (1 / 3):
            return 80
        if speed_ratio > 0.25:
            return 120
        return 150
    try:
        power = float(move.get("Power") or 0)
        if is_sv(attacker, defender, context) and defender.get("Ability") == "Comatose" and move.get("Move") in {"Hex", "Wake-Up Slap"}:
            return power * 2
        return power
    except (TypeError, ValueError):
        return 0


def apply_tera_power_floor(attacker, move, effective_power, power_multiplier, context):
    """Apply Gen IX's conditional 60-BP floor after power-boosting abilities.

    Only ordinary fixed-base-power, single-hit, non-priority attacks qualify.
    Returns (base_power, power_multiplier) to avoid doubling an ability boost.
    """
    tera_type = get_active_tera_type(attacker, context, attacker=True)
    if not tera_type or move.get("Type") != tera_type:
        return effective_power, power_multiplier
    if move.get("Category") == "Status" or move.get("DamageMethod") not in (None, "Standard"):
        return effective_power, power_multiplier
    if (float(move.get("Priority") or 0) > 0 or float(move.get("Hits") or 1) != 1
            or move_has_variable_two_to_five_hits(move) or accuracy_dependent_strikes(attacker, move)):
        return effective_power, power_multiplier
    # Effects with altered power are excluded; only a fixed stored base power
    # lower than 60 can receive the Tera minimum.
    try:
        stored_power = float(move.get("Power") or 0)
    except (ValueError, TypeError):
        return effective_power, power_multiplier
    if not 0 < stored_power < 60:
        return effective_power, power_multiplier
    adjusted_power = effective_power * power_multiplier
    if adjusted_power < 60:
        return 60, 1
    return effective_power, power_multiplier


def get_deterministic_fixed_damage(attacker, move):
    """Return modeled fixed HP damage, or None when damage remains tactical-only."""
    if move.get("DamageMethod") != "Fixed":
        return None
    fixed_method = move.get("FixedDamageMethod")
    if fixed_method == "UserLevel":
        return max(float(attacker.get("Level") or 1), 1.0)
    if fixed_method == "Constant":
        try:
            return max(float(move.get("FixedDamage") or 0), 0.0)
        except (TypeError, ValueError):
            return None
    return None


def damage_is_unmodeled(attacker, move):
    """Zero/one-power placeholders are not literal base power or immunity."""
    if move.get("Category") not in {"Physical", "Special"}:
        return False
    if get_deterministic_fixed_damage(attacker, move) is not None:
        return False
    return (move.get("DamageMethod") in {"Fixed", "Variable"}
            and float(move.get("Power") or 0) <= 1)


def incoming_damage_profile(opponent, defender, moves, items=None, ability_rules=None,
                            *, weather_override=None, context=None):
    """Return confirmed all-attack immunity and the unmodeled attacks that can hit.

    Context is oriented opponent -> defender. Status moves do not prove immunity;
    unavailable moves and weather nullification do not establish type immunity.
    """
    context = context_for_pair(opponent, defender, context)
    weather = _weather_for_calculation(opponent, defender, weather_override, context)
    attacks = []
    unknown = []
    for raw in moves:
        if raw.get("Category") not in {"Physical", "Special"}:
            continue
        move = resolve_move_for_matchup(opponent, defender, raw, context=context)
        move = _weather_resolved_move(opponent, defender, move,
                 weather if context.mechanics_family == "sv" else weather_override, context=context)
        blocked = not fixed_damage_can_hit(opponent, defender, move, items, ability_rules, context=context)
        attacks.append(blocked)
        if not blocked and (damage_is_unmodeled(opponent, move) or
                (get_deterministic_fixed_damage(opponent, move) is None
                 and get_effective_move_power(opponent, defender, move, items, context=context) <= 0
                 and not (context.mechanics_family == "sv" and move.get("Move") == "Double Shock"))):
            unknown.append(move)
    return bool(attacks) and all(attacks), unknown


def fixed_damage_can_hit(
    attacker,
    defender,
    move,
    items=None,
    ability_rules=None,
    *, context=None,
):
    """Return whether a deterministic fixed-damage move can affect the target.
    Fixed-damage moves ignore resistance/weakness multipliers for their damage
    amount, but Gen VIII type, Ability, and held-item immunities still matter.
    """
    if items is None:
        items = []
    if ability_rules is None:
        ability_rules = []
    defender_types = get_effective_pokemon_types(
        defender, context=context_for_pair(attacker, defender, context)
    )
    type_multiplier = get_move_type_multiplier(
        move,
        defender_types,
    )
    if type_multiplier == 0:
        return False
    ability_multiplier = get_ability_multiplier(
        defender,
        move,
        ability_rules,
        type_multiplier,
        attacker,
        context=context,
    )
    if ability_multiplier == 0:
        return False
    item_multiplier = get_item_immunity_multiplier(
        defender,
        move,
        items,
    )
    return item_multiplier != 0


def fixed_damage_to_move_score(attacker, fixed_damage):
    """Convert fixed HP loss to the comparable internal Move Score scale.
    Normal damage range estimation is based on:
        floor((level_factor * MoveScore) / 50) + 2
    before the random modifier. Inverting that shape gives fixed-damage moves
    a score that can be ranked alongside ordinary moves without inventing BP.
    """
    level = max(int(attacker.get("Level") or 1), 1)
    level_factor = (2 * level) // 5 + 2
    if fixed_damage <= 0 or level_factor <= 0:
        return 0
    return max(
        ((float(fixed_damage) - 2.0) * 50.0) / level_factor,
        0.01,
    )


def _weather_resolved_move(attacker, defender, move, weather_override, *, context=None):
    """Apply active weather only to move mechanics that alter move identity.

    Uses real entry weather for normal scoring, or projected weather for
    conditional tactical scores. Does not fabricate manually activated weather.
    """
    weather = weather_override
    result = move
    if str(move.get('Move') or '') == 'Weather Ball' and weather in {'Sun', 'Rain', 'Sandstorm', 'Hail', 'Snow'}:
        weather_type = {'Sun': 'Fire', 'Rain': 'Water', 'Sandstorm': 'Rock', 'Hail': 'Ice', 'Snow': 'Ice'}[weather]
        result = dict(move, Type=weather_type, Power=100)
        result.pop('_galvanized', None)
        result.pop('_galvanize_original_type', None)
    # Accuracy remains informational, not a damage multiplier. Weather Control
    # can use these resolved values without rewriting the reference catalog.
    if context_for_pair(attacker, defender, context).mechanics_family == 'sv':
        name = move.get('Move')
        if (weather == 'Snow' and name == 'Blizzard') or (weather == 'Rain' and name in {'Thunder', 'Hurricane'}):
            result = dict(result, Accuracy=100, _weather_guaranteed_hit=True)
        elif weather == 'Sun' and name in {'Thunder', 'Hurricane'}:
            result = dict(result, Accuracy=50)
    return result


def get_weather_ability_power_multiplier(attacker, move, weather):
    """Gen VIII Sand Force boosts the damage of Rock/Ground/Steel attacks by 30%."""
    if (weather == "Sandstorm"
            and str(attacker.get("Ability") or "").strip().casefold() == "sand force"
            and str(move.get("Type") or "").strip().casefold() in {"rock", "ground", "steel"}):
        return 1.3
    return 1.0


def weather_stat_multiplier(pokemon, stat, weather, *, context=None, iv=None):
    """Sun-triggered stat bonuses; no Booster Energy or activation history."""
    if weather != "Sun" or not is_sv(pokemon, {}, context):
        return 1.0
    ability = pokemon.get("Ability")
    if ability == "Orichalcum Pulse" and stat == "ATK":
        return 5461 / 4096
    if ability == "Solar Power" and stat == "SPA":
        return 1.5
    if ability == "Protosynthesis":
        highest = max(("ATK", "DEF", "SPA", "SPD", "SPE"),
                      key=lambda key: get_stat(pokemon, key, iv))
        if stat == highest:
            return 1.5 if stat == "SPE" else 1.3
    return 1.0


def get_weather_speed_multiplier(pokemon, weather, *, opponent=None, context=None):
    """Weather-dependent Speed abilities, using the actual equipped Ability."""
    sv = is_sv(pokemon, opponent or {}, context)
    if sv and any(p.get("Ability") in {"Cloud Nine", "Air Lock"} for p in (pokemon, opponent or {})):
        return 1.0
    required = {"swift swim": "Rain", "chlorophyll": "Sun",
                "sand rush": "Sandstorm", "slush rush": "Snow" if sv else "Hail"}
    required_weather = required.get(str(pokemon.get("Ability") or "").strip().casefold())
    # Preserve the legacy selector's neutral-weather behavior in Galar.
    if required_weather == weather and (weather or not sv):
        return 2.0
    return weather_stat_multiplier(pokemon, "SPE", weather, context=context_for_pair(pokemon, opponent or {}, context))


def _weather_for_calculation(attacker, defender, override, context):
    # Preserve automatic Galar entry weather. Gen IX live/projected weather
    # is supplied by Weather Control only, not inferred in other strategies.
    weather = override if override is not None else (
        None if context.mechanics_family == "sv" else get_guaranteed_weather(attacker, defender))
    if context.mechanics_family == "sv":
        if weather == "Hail":
            weather = None
        if any(p.get("Ability") in {"Cloud Nine", "Air Lock"} for p in (attacker, defender)):
            weather = None
    elif weather == "Snow":
        weather = None
    return weather


def resolve_scored_move(attacker, defender, move, weather_override=None, *, context=None):
    """Resolve the type/category/contact used by a score or display projection."""
    context = context_for_pair(attacker, defender, context)
    move = resolve_move_for_matchup(attacker, defender, move, context=context)
    weather = _weather_for_calculation(attacker, defender, weather_override, context)
    return _weather_resolved_move(attacker, defender, move,
        weather if context.mechanics_family == "sv" else weather_override, context=context)


def move_item_score_multiplier(attacker, defender, move, items, ability_rules=None,
                               weather_override=None, *, context=None, actual_score=None):
    """Attribute the modeled item contribution, with identical type/category in UI and engine."""
    context = context_for_pair(attacker, defender, context)
    move = resolve_scored_move(attacker, defender, move, weather_override, context=context)
    if get_deterministic_fixed_damage(attacker, move) is not None or damage_is_unmodeled(attacker, move):
        return 1.0
    effectiveness = get_move_type_multiplier(move, get_effective_pokemon_types(defender, context=context))
    power = get_effective_move_power(attacker, defender, move, items, context=context)
    return (get_item_damage_multiplier(attacker, defender, move, items, effectiveness, effective_power=power)
            * get_item_attack_stat_multiplier(attacker, move, items)
            * get_item_hit_multiplier(attacker, move, items, context=context)
            * punching_glove_score_multiplier(attacker, defender, move, items, ability_rules,
                weather_override=weather_override, context=context, actual_score=actual_score))


def _weather_attack_stat_bonus(attacker, defender, move, weather, context, a_iv=None, d_iv=None):
    # Like Ruin and item modifiers, attack modifiers belong to the user.
    # Body Press and Foul Play borrow a stat, not the owner's Ability bonus.
    stat = "ATK" if move.get("Category") == "Physical" else "SPA"
    return weather_stat_multiplier(attacker, stat, weather, context=context, iv=a_iv)


def _weather_target_stat_bonus(defender, move, weather, context, iv=None):
    stat = "DEF" if move.get("Category") == "Physical" or move.get("DamageMethod") == "TargetDEFasSPD" else "SPD"
    return weather_stat_multiplier(defender, stat, weather, context=context, iv=iv)


def calculate_move_score(
    attacker,
    defender,
    move,
    items=None,
    ability_rules=None,
    weather_override=None,
    *,
    context: BattleContext | None = None,
):
    context = context_for_pair(attacker, defender, context)
    move = resolve_move_for_matchup(
        attacker,
        defender,
        move,
        context=context,
    )
    weather = _weather_for_calculation(attacker, defender, weather_override, context)
    move = _weather_resolved_move(attacker, defender, move, weather if context.mechanics_family == "sv" else weather_override, context=context)
    if move["Category"] == "Status":
        return 0
    if items is None:
        items = []
    if ability_rules is None:
        ability_rules = []
    if damage_is_unmodeled(attacker, move):
        return 0
    fixed_damage = get_deterministic_fixed_damage(
        attacker,
        move,
    )
    if fixed_damage is not None:
        if not fixed_damage_can_hit(
            attacker,
            defender,
            move,
            items,
            ability_rules,
            context=context,
        ):
            return 0
        return fixed_damage_to_move_score(
            attacker,
            fixed_damage,
        )
    effective_power = get_effective_move_power(
        attacker,
        defender,
        move,
        items,
        context=context,
    )
    if effective_power <= 0:
        return 0
    attacker_types = [
        attacker.get("Type1"),
        attacker.get("Type2"),
    ]
    defender_types = get_effective_pokemon_types(
        defender, context=context,
    )
    effectiveness = get_move_type_multiplier(
        move,
        defender_types,
    )
    ability_multiplier = get_ability_multiplier(
        defender,
        move,
        ability_rules,
        effectiveness,
        attacker,
        context=context,
    )
    effectiveness *= ability_multiplier
    effectiveness *= get_item_immunity_multiplier(defender, move, items)
    stab = get_stab_multiplier(
        move["Type"],
        attacker_types,
        attacker,
        ability_rules,
        context=context,
    )
    item_attack_multiplier = get_item_attack_stat_multiplier(
        attacker,
        move,
        items,
    )
    power_multiplier = get_move_power_multiplier(
        attacker,
        move,
        ability_rules,
        context=context,
    )
    power_multiplier *= get_item_power_multiplier(attacker, move, items, context=context)
    if (context.mechanics_family == "sv" and move.get("Move") in {"Collision Course", "Electro Drift"}
            and get_move_type_multiplier(move, defender_types) > 1):
        power_multiplier *= 5461 / 4096
    effective_power, power_multiplier = apply_tera_power_floor(
        attacker, move, effective_power, power_multiplier, context,
    )
    item_damage_multiplier = get_item_damage_multiplier(
        attacker,
        defender,
        move,
        items,
        get_move_type_multiplier(move, defender_types),
        effective_power=effective_power,
    )
    weather_damage_multiplier = get_weather_damage_multiplier(
        move,
        weather, context=context,
    )
    weather_damage_multiplier *= get_weather_ability_power_multiplier(attacker, move, weather)
    attack_stat = get_relevant_attack_stat(
        attacker,
        move,
        target=defender,
        context=context,
    )
    attack_stat *= get_attack_stat_multiplier(
        attacker,
        move,
        ability_rules,
    )
    attack_stat *= item_attack_multiplier
    attack_stat *= _weather_attack_stat_bonus(attacker, defender, move, weather, context)
    # Foul Play-style moves use the target's Attack stat. Defender-side
    # AttackReduction rules such as Intimidate represent lowering the user's
    # own Attack, so they do not reduce a TargetATK calculation.
    if move.get("DamageMethod") != "TargetATK":
        attack_stat *= get_attack_reduction_multiplier(
            attacker,
            defender,
            move,
            ability_rules,
            context=context,
        )
    defense_stat = get_relevant_defense_stat(
        defender,
        move,
        attacker=attacker, context=context,
    )
    defense_stat *= get_item_defense_stat_multiplier(
        defender,
        move,
        items,
    )
    defense_stat *= _weather_target_stat_bonus(defender, move, weather, context)
    defense_stat *= get_weather_defense_stat_multiplier(
        defender,
        move,
        weather, context=context,
    )
    strikes = accuracy_dependent_strikes(attacker, move, defender)
    hits = sum(factor * weight for factor, weight in strikes) if strikes else modeled_hit_count(attacker, move, items, context=context)
    return (
        effective_power
        * hits
        * power_multiplier
        * weather_damage_multiplier
        * effectiveness
        * stab
        * item_damage_multiplier
        * attack_stat
        / defense_stat
    )


def punching_glove_score_multiplier(attacker, defender, move, items, ability_rules=None,
                                     weather_override=None, *, context=None, actual_score=None):
    """Actual net score contribution, including contact and the Tera floor.

    This is for score attribution, never a second multiplier on damage.
    """
    context = context_for_pair(attacker, defender, context)
    if (attacker.get("Held Item") != "Punching Glove"
            or not move_is_punching(move)
            or get_item_power_multiplier(attacker, move, items, context=context) == 1):
        return 1.0
    if actual_score is None:
        actual_score = calculate_move_score(attacker, defender, move, items, ability_rules,
                                           weather_override=weather_override, context=context)
    baseline = calculate_move_score(dict(attacker, **{"Held Item": None}), defender, move,
                                    items, ability_rules, weather_override=weather_override, context=context)
    ratio = actual_score / baseline if baseline > 0 else 1.0
    return 1.0 if abs(ratio - 1.0) < 1e-9 else ratio


def calculate_damage_range(
    attacker,
    defender,
    move,
    items=None,
    ability_rules=None,
    attacker_opponent_iv_override=None,
    defender_opponent_iv_override=None,
    weather_override=None,
    *,
    context: BattleContext | None = None,
):
    """Estimate minimum and maximum damage using the in-game formula shape.
    The estimate uses the same modeled stats and multipliers as Move Score,
    then applies the Gen VIII random damage range. It intentionally assumes
    the defender's currently modeled, unboosted defensive stat.
    """
    context = context_for_pair(attacker, defender, context)
    move = resolve_move_for_matchup(
        attacker,
        defender,
        move,
        attacker_opponent_iv_override,
        defender_opponent_iv_override,
        context=context,
    )
    weather = _weather_for_calculation(attacker, defender, weather_override, context)
    move = _weather_resolved_move(attacker, defender, move, weather if context.mechanics_family == "sv" else weather_override, context=context)
    if move["Category"] == "Status":
        return None, None
    if items is None:
        items = []
    if ability_rules is None:
        ability_rules = []
    if damage_is_unmodeled(attacker, move):
        return (None, None) if fixed_damage_can_hit(attacker, defender, move, items, ability_rules, context=context) else (0, 0)
    fixed_damage = get_deterministic_fixed_damage(
        attacker,
        move,
    )
    if fixed_damage is not None:
        if not fixed_damage_can_hit(
            attacker,
            defender,
            move,
            items,
            ability_rules,
            context=context,
        ):
            return 0, 0
        return fixed_damage, fixed_damage
    effective_power = get_effective_move_power(
        attacker,
        defender,
        move,
        items,
        attacker_opponent_iv_override,
        defender_opponent_iv_override,
        context=context,
    )
    if effective_power <= 0:
        return None, None
    attacker_types = [
        attacker.get("Type1"),
        attacker.get("Type2"),
    ]
    defender_types = get_effective_pokemon_types(
        defender, context=context,
    )
    effectiveness = get_move_type_multiplier(
        move,
        defender_types,
    )
    effectiveness *= get_ability_multiplier(
        defender,
        move,
        ability_rules,
        effectiveness,
        attacker,
        context=context,
    )
    effectiveness *= get_item_immunity_multiplier(defender, move, items)
    if effectiveness == 0:
        return 0, 0
    stab = get_stab_multiplier(
        move["Type"],
        attacker_types,
        attacker,
        ability_rules,
        context=context,
    )
    item_attack_multiplier = get_item_attack_stat_multiplier(
        attacker,
        move,
        items,
    )
    power_multiplier = get_move_power_multiplier(
        attacker,
        move,
        ability_rules,
        context=context,
    )
    power_multiplier *= get_item_power_multiplier(attacker, move, items, context=context)
    if (context.mechanics_family == "sv" and move.get("Move") in {"Collision Course", "Electro Drift"}
            and get_move_type_multiplier(move, defender_types) > 1):
        power_multiplier *= 5461 / 4096
    effective_power, power_multiplier = apply_tera_power_floor(
        attacker, move, effective_power, power_multiplier, context,
    )
    item_damage_multiplier = get_item_damage_multiplier(
        attacker,
        defender,
        move,
        items,
        get_move_type_multiplier(move, defender_types),
        effective_power=effective_power,
    )
    weather_damage_multiplier = get_weather_damage_multiplier(
        move,
        weather, context=context,
    )
    weather_damage_multiplier *= get_weather_ability_power_multiplier(attacker, move, weather)
    attack_stat = get_relevant_attack_stat(
        attacker,
        move,
        attacker_opponent_iv_override,
        target=defender,
        target_opponent_iv_override=defender_opponent_iv_override,
        context=context,
    )
    attack_stat *= get_attack_stat_multiplier(
        attacker,
        move,
        ability_rules,
    )
    attack_stat *= item_attack_multiplier
    attack_stat *= _weather_attack_stat_bonus(attacker, defender, move, weather, context, attacker_opponent_iv_override, defender_opponent_iv_override)
    if move.get("DamageMethod") != "TargetATK":
        attack_stat *= get_attack_reduction_multiplier(
            attacker,
            defender,
            move,
            ability_rules,
            context=context,
        )
    defense_stat = max(
        get_relevant_defense_stat(
            defender,
            move,
            defender_opponent_iv_override,
            attacker=attacker, context=context,
        )
        * get_item_defense_stat_multiplier(
            defender,
            move,
            items,
        )
        * _weather_target_stat_bonus(defender, move, weather, context, defender_opponent_iv_override)
        * get_weather_defense_stat_multiplier(
            defender,
            move,
            weather, context=context,
        ),
        1,
    )
    level = max(int(attacker.get("Level") or 1), 1)
    effective_power = max(
        effective_power * power_multiplier,
        1,
    )
    # Pokémon's damage formula floors repeatedly. Keeping those floors is
    # especially important at low levels, where one point is a large swing.
    level_factor = (2 * level) // 5 + 2
    fixed_modifier = (
        effectiveness * stab * item_damage_multiplier * weather_damage_multiplier
    )
    def per_hit(factor):
        scaled_damage = int(level_factor * effective_power * factor * attack_stat / defense_stat)
        base_damage = scaled_damage // 50 + 2
        return (max(int(base_damage * fixed_modifier * 0.85), 1),
                max(int(base_damage * fixed_modifier), 1))

    strikes = accuracy_dependent_strikes(attacker, move, defender)
    if not strikes:
        strikes = ((1, modeled_hit_count(attacker, move, items, context=context)),)
    damages = [(per_hit(factor), weight) for factor, weight in strikes]
    return tuple(sum(pair[i] * weight for pair, weight in damages) for i in range(2))



def get_moves(pokemon, moves_data=None):
    moves = []
    move_lookup = move_reference_lookup(moves_data)
    for slot in range(1, 5):
        move_name = pokemon.get(f"Move{slot}")
        if not move_name:
            continue
        move_info = move_lookup.get(move_name, {})
        moves.append({
            "Move": move_name,
            # Trust the battle/team sheet for scoring fields.
            "Type": pokemon.get(f"Move{slot}Type"),
            "Power": pokemon.get(f"Move{slot}Power"),
            "Category": pokemon.get(f"Move{slot}Category"),
            "Accuracy": pokemon.get(f"Move{slot}Accuracy"),
            # Use moves.json for mechanics metadata.
            "Hits": move_info.get("Hits", 1),
            "MinHits": move_info.get("MinHits"),
            "MaxHits": move_info.get("MaxHits"),
            "MakesContact": move_info.get("MakesContact"),
            "Priority": move_info.get("Priority"),
            "DamageMethod": move_info.get("DamageMethod"),
            "SecondaryDamageType": move_info.get("SecondaryDamageType"),
            "IgnoresDefenderAbility": move_info.get("IgnoresDefenderAbility", False),
            "FixedDamageMethod": move_info.get("FixedDamageMethod"),
            "FixedDamage": move_info.get("FixedDamage"),
            "MechanicsNotes": move_info.get("MechanicsNotes"),
            "ActivationCondition": move_info.get("ActivationCondition"),
            "StatusEffect": move_info.get("StatusEffect"),
            "ActivationPowerMultiplier": move_info.get("ActivationPowerMultiplier", 1),
            "MechanicsTags": move_info.get("MechanicsTags", []),
        })
    if pokemon.get(BATTLE_GAME_KEY) in ("Scarlet", "Violet"):
        # No terrain tracking: conditional Grassy Glide priority is inactive.
        moves = [dict(m, Priority=0) if m["Move"] == "Grassy Glide" else m for m in moves]
        moves = [resolve_move_for_matchup(pokemon, pokemon, m)
                 if m["Move"] in {"Tera Blast", "Raging Bull", "Revelation Dance"} or galvanize_applies(pokemon, m) else resolve_item_contact(pokemon, m) for m in moves]
    return moves


def get_team_status_effects(team, moves_data=None):
    move_lookup = move_reference_lookup(moves_data)
    status_effects = set()
    for pokemon in team:
        for slot in range(1, 5):
            move_name = pokemon.get(f"Move{slot}")
            if not move_name:
                continue
            move_info = move_lookup.get(move_name, {})
            status_effect = move_info.get("StatusEffect")
            if status_effect:
                status_effects.add(status_effect)
    return status_effects


def calculate_boosted_body_press_score(attacker, defender, items, ability_rules=None, moves_data=None):
    move_names = [
        attacker.get("Move1"),
        attacker.get("Move2"),
        attacker.get("Move3"),
        attacker.get("Move4"),
    ]
    if "Iron Defense" not in move_names or "Body Press" not in move_names:
        return None
    body_press = None
    for move in get_moves(attacker, moves_data):
        if move.get("Move") == "Body Press":
            body_press = move
            break
    if body_press is None:
        return None
    boosted_attacker = dict(attacker)
    boosted_attacker["DEF"] = attacker["DEF"] * 2
    return calculate_move_score(
        boosted_attacker,
        defender,
        body_press,
        items,
        ability_rules
    )


def get_opponent_dmax_note(opponent):
    move_names = [
        opponent.get("Move1"),
        opponent.get("Move2"),
        opponent.get("Move3"),
        opponent.get("Move4"),
    ]
    if any(move and str(move).startswith("G-Max") for move in move_names):
        return "G-Max"
    if any(move and str(move).startswith("Max ") for move in move_names):
        return "Dmax"
    return ""


def get_best_move(
    attacker,
    defender,
    items,
    ability_rules=None,
    moves_data=None,
    weather_override=None,
    *,
    context: BattleContext | None = None,
):
    context = context_for_pair(attacker, defender, context)
    best_move = None
    best_score = 0
    for move in get_moves(
        attacker,
        moves_data,
    ):
        score = calculate_move_score(
            attacker,
            defender,
            move,
            items,
            ability_rules,
            weather_override=weather_override,
            context=context,
        )
        if score > best_score:
            best_score = score
            best_move = move
    return best_move, best_score


def get_worst_incoming_move(opponent, defender, items, ability_rules=None, moves_data=None, weather_override=None, *, context: BattleContext | None = None):
    # Historical explicit context is oriented player -> opponent.
    context = context_for_pair(defender, opponent, context)
    worst_move = None
    worst_score = -1
    for move in get_moves(opponent, moves_data):
        score = calculate_move_score(
            opponent,
            defender,
            move,
            items,
            ability_rules,
            weather_override=weather_override,
            context=context.reversed(),
        )
        if score > worst_score:
            worst_score = score
            worst_move = move
    if worst_score == 0:
        _, unknown = incoming_damage_profile(opponent, defender, get_moves(opponent, moves_data),
            items, ability_rules, weather_override=weather_override, context=context.reversed())
        if unknown:
            worst_move = unknown[0]
        elif worst_move and worst_move.get("Category") == "Status":
            worst_move = next((m for m in get_moves(opponent, moves_data)
                               if m.get("Category") in {"Physical", "Special"}), worst_move)
    return worst_move, worst_score


def calculate_matchup_ratio(
    attacker,
    defender,
    items,
    ability_rules=None,
    moves_data=None,
    weather_override=None,
    *,
    context: BattleContext | None = None,
):
    context = context_for_pair(attacker, defender, context)
    best_move, best_score = get_best_move(
        attacker,
        defender,
        items,
        ability_rules,
        moves_data,
        weather_override=weather_override,
        context=context,
    )
    # An empty or status-only moveset has no offensive matchup
    # to evaluate. Return immediately before calculating incoming
    # damage against potentially incomplete stats.
    if best_move is None:
        return None, 0, None, 0, 0
    worst_move, worst_score = get_worst_incoming_move(
        defender,
        attacker,
        items,
        ability_rules,
        moves_data,
        weather_override=weather_override,
        context=context,
    )
    _, unknown = incoming_damage_profile(defender, attacker, get_moves(defender, moves_data),
        items, ability_rules, weather_override=weather_override, context=context.reversed())
    ratio = best_score / worst_score if worst_score > 0 else 99
    if unknown and worst_score == 0:
        # Numeric consumers require a ratio; 1 is a neutral ranking fallback,
        # not a damage estimate. Keep actual known ratios for mixed movesets.
        ratio = 1.0
    return (
        best_move,
        best_score,
        worst_move,
        worst_score,
        ratio,
    )


def build_no_recommendation_reason(
    team,
    opponent,
    ability_rules=None,
    moves_data=None,
):
    """Explain when the opponent's Ability blocks every damaging option."""
    if ability_rules is None:
        ability_rules = []
    opponent_name = str(
        opponent.get("Pokemon")
        or "The opponent"
    )
    opponent_types = get_effective_pokemon_types(
        opponent
    )
    blocked_options = []
    for pokemon in team:
        pokemon_name = str(
            pokemon.get("Pokemon")
            or "A team member"
        )
        for move in get_moves(
            pokemon,
            moves_data,
        ):
            move = resolve_move_for_matchup(
                pokemon,
                opponent,
                move,
            )
            if move.get("Category") == "Status":
                continue
            effective_power = get_effective_move_power(
                pokemon,
                opponent,
                move,
            )
            if effective_power <= 0:
                continue
            type_multiplier = get_move_type_multiplier(
                move,
                opponent_types,
            )
            immunity_rule = next(
                (
                    rule
                    for rule in get_applicable_ability_rules(
                        opponent,
                        move,
                        ability_rules,
                        type_multiplier,
                        pokemon,
                    )
                    if rule.get("Effect") == "Immunity"
                ),
                None,
            )
            if immunity_rule is None:
                continue
            blocked_options.append(
                (
                    str(
                        immunity_rule.get("Ability")
                        or opponent.get("Ability")
                        or "Ability"
                    ),
                    pokemon_name,
                    str(
                        move.get("Move")
                        or "damaging move"
                    ),
                )
            )
    unique_options = []
    for option in blocked_options:
        if option not in unique_options:
            unique_options.append(option)
    if not unique_options:
        return ""
    blocked_descriptions = [
        f"{team_member_name}'s {move_name}"
        for _, team_member_name, move_name
        in unique_options
    ]
    if len(blocked_descriptions) == 1:
        blocked_moves_text = blocked_descriptions[0]
    elif len(blocked_descriptions) == 2:
        blocked_moves_text = (
            f"{blocked_descriptions[0]} and "
            f"{blocked_descriptions[1]}"
        )
    else:
        blocked_moves_text = (
            f"{', '.join(blocked_descriptions[:-1])}, "
            f"and {blocked_descriptions[-1]}"
        )
    ability_names = []
    for ability_name, _, _ in unique_options:
        if ability_name not in ability_names:
            ability_names.append(ability_name)
    if len(ability_names) == 1:
        blocker_text = (
            f"{opponent_name}'s {ability_names[0]}"
        )
    else:
        blocker_text = (
            f"{opponent_name}'s "
            f"{' and '.join(ability_names)}"
        )
    return (
        "No usable damaging move is available: "
        f"{blocker_text} blocks {blocked_moves_text}."
    )


def _opponent_burn_threat(opponent, moves_data=None):
    return next((move.get("Move") for move in get_moves(opponent, moves_data) if str(move.get("StatusEffect") or "").casefold() == "burn"), None)


def _physical_burn_risk(pokemon, move, opponent=None, moves_data=None):
    if not move or str(move.get("Category") or "") != "Physical":
        return False
    if "Fire" in get_battle_types(pokemon):
        return False
    if opponent is not None and is_sv(opponent, pokemon):
        return pokemon.get("Ability") != "Guts" and any(
            str(m.get("StatusEffect") or "").casefold() == "burn" and not status_block_reason(opponent, pokemon, m, "burn")
            for m in get_moves(opponent, moves_data))
    return str(pokemon.get("Ability") or "").strip().casefold() not in {"guts", "water veil", "water bubble", "comatose"}


def find_best_team_member(
    team,
    opponent,
    items,
    ability_rules=None,
    moves_data=None,
    weather_override=None,
    weather_by_member=None,
    *,
    context: BattleContext | None = None,
):
    explicit_context = resolve_battle_context(context) if context is not None else None
    all_results = []
    opponent_hp = get_stat(opponent, "HP")
    opponent_spe = get_stat(opponent, "SPE")
    opponent_is_dmax = get_opponent_dmax_note(opponent) != ""
    offensive_target_hp = (
        opponent_hp * 2
        if opponent_is_dmax
        else opponent_hp
    )
    for pokemon in team:
        context = context_for_pair(pokemon, opponent, explicit_context)
        member_weather = (weather_by_member.get(pokemon.get("MemberID"), weather_override)
                          if weather_by_member is not None else weather_override)
        (
            best_move,
            best_score,
            worst_move,
            worst_score,
            ratio,
        ) = calculate_matchup_ratio(
            pokemon,
            opponent,
            items,
            ability_rules,
            moves_data,
            weather_override=member_weather,
            context=context,
        )
        if best_move is None:
            continue
        minimum_damage, _ = calculate_damage_range(
            pokemon,
            opponent,
            best_move,
            items,
            ability_rules,
            weather_override=member_weather,
            context=context,
        )
        effective_team_speed = (
            pokemon.get("SPE", 0)
            * get_item_speed_multiplier(pokemon, items)
            * get_weather_speed_multiplier(pokemon, member_weather, opponent=opponent, context=context)
        )
        effective_opponent_speed = opponent_spe * get_weather_speed_multiplier(opponent, member_weather, opponent=pokemon, context=context.reversed())
        team_moves_second = effective_team_speed < effective_opponent_speed
        is_immune, unknown_incoming = incoming_damage_profile(opponent, pokemon, get_moves(opponent, moves_data),
            items, ability_rules, weather_override=member_weather, context=context.reversed())
        has_incoming_damage = worst_score > 0 or bool(unknown_incoming)
        likely_ohko = (
            minimum_damage is not None
            and offensive_target_hp > 0
            and minimum_damage >= offensive_target_hp
            and (
                not team_moves_second
                or not has_incoming_damage
            )
        )
        ohko_confidence = (
            minimum_damage / offensive_target_hp
            if (
                likely_ohko
                and minimum_damage is not None
            )
            else 0
        )
        all_results.append(
            {
                "pokemon": pokemon,
                "best_move": best_move,
                "best_score": best_score,
                "worst_move": worst_move,
                "worst_score": worst_score,
                "unknown_incoming": bool(unknown_incoming),
                "is_immune": is_immune,
                "ratio": ratio,
                "likely_ohko": likely_ohko,
                "ohko_confidence": ohko_confidence,
            }
        )
    if not all_results:
        return (
            None,
            None,
            build_no_recommendation_reason(
                team,
                opponent,
                ability_rules,
                moves_data,
            ),
        )
    raw_ratio_result = max(all_results, key=lambda result: result["ratio"])
    burn_move = _opponent_burn_threat(opponent, moves_data)

    def recommendation_ratio(result):
        burn_penalty = 0.72 if burn_move and not result["likely_ohko"] and _physical_burn_risk(result["pokemon"], result["best_move"], opponent, moves_data) else 1.0
        return result["ratio"] * burn_penalty
    ratio_result = max(all_results, key=lambda result: (recommendation_ratio(result), not result["unknown_incoming"], result["ratio"],
        result["best_score"] if result["unknown_incoming"] and result["worst_score"] == 0 else 0))
    qualifying_ohko_results = [
        result
        for result in all_results
        if (
            result["likely_ohko"]
            and result["ohko_confidence"]
            >= OHKO_RECOMMENDATION_CONFIDENCE
        )
    ]
    if qualifying_ohko_results:
        selected_result = max(
            qualifying_ohko_results,
            key=lambda result: (
                result["ohko_confidence"],
                result["ratio"],
            ),
        )
    else:
        selected_result = ratio_result
    opponent_moves = get_moves(
        opponent,
        moves_data,
    )
    ratio_why = build_why_explanation(
        all_results,
        ratio_result,
        opponent,
        ability_rules,
        opponent_moves=opponent_moves,
    )
    if burn_move and ratio_result is not raw_ratio_result and _physical_burn_risk(raw_ratio_result["pokemon"], raw_ratio_result["best_move"], opponent, moves_data):
        selected_name = ratio_result["pokemon"].get("Pokemon", "This Pokémon")
        passed_name = raw_ratio_result["pokemon"].get("Pokemon", "the raw ratio leader")
        ratio_why = f"{ratio_why.rstrip('.')}. {opponent.get('Pokemon', 'The opponent')} knows {burn_move}, so {passed_name}'s physical offense is devalued by burn risk; {selected_name} avoids that physical-damage penalty."
    if selected_result is not ratio_result:
        selected_name = selected_result["pokemon"].get(
            "Pokemon",
            "This Pokémon",
        )
        ratio_name = ratio_result["pokemon"].get(
            "Pokemon",
            "The ratio leader",
        )
        cleaned_ratio_why = ratio_why.rstrip(".")
        if cleaned_ratio_why.startswith(ratio_name):
            ratio_sentence = f"{cleaned_ratio_why}."
        else:
            ratio_sentence = (
                f"{ratio_name} has the "
                f"{cleaned_ratio_why[:1].lower()}"
                f"{cleaned_ratio_why[1:]}."
            )
        why = (
            f"{selected_name} is recommended due to high OHKO confidence. "
            f"{ratio_sentence}"
        )
    else:
        why = ratio_why
    best_result = (
        selected_result["best_move"],
        selected_result["best_score"],
        selected_result["worst_move"],
        selected_result["worst_score"],
        selected_result["ratio"],
    )
    return (
        selected_result["pokemon"],
        best_result,
        why,
    )


def calculate_offensive_multiplier(
    attacker,
    defender,
    move,
    items=None,
    ability_rules=None,
    *, context=None,
):
    context = context_for_pair(attacker, defender, context)
    if items is None:
        items = []
    if ability_rules is None:
        ability_rules = []
    move = resolve_move_for_matchup(
        attacker,
        defender,
        move,
        context=context,
    )
    defender_types = get_effective_pokemon_types(
        defender, context=context
    )
    type_multiplier = get_move_type_multiplier(
        move,
        defender_types,
    )
    ability_multiplier = get_ability_multiplier(
        defender,
        move,
        ability_rules,
        type_multiplier,
        attacker,
        context=context,
    )
    item_multiplier = get_item_immunity_multiplier(
        defender,
        move,
        items,
    )
    return (
        type_multiplier
        * ability_multiplier
        * item_multiplier
    )


def calculate_incoming_multiplier(
    opponent,
    defender,
    move,
    items=None,
    ability_rules=None,
    *, context=None,
):
    context = context_for_pair(opponent, defender, context)
    if items is None:
        items = []
    if ability_rules is None:
        ability_rules = []
    move = resolve_move_for_matchup(
        opponent,
        defender,
        move,
        context=context,
    )
    defender_types = get_effective_pokemon_types(
        defender, context=context
    )
    type_multiplier = get_move_type_multiplier(
        move,
        defender_types,
    )
    ability_multiplier = get_ability_multiplier(
        defender,
        move,
        ability_rules,
        type_multiplier,
        opponent,
        context=context,
    )
    item_multiplier = get_item_immunity_multiplier(
        defender,
        move,
        items,
    )
    return (
        type_multiplier
        * ability_multiplier
        * item_multiplier
    )


def evaluate_team_matchups(team, opponent, items, ability_rules=None, moves_data=None, *, weather_override=None, weather_by_member=None, context: BattleContext | None = None):
    explicit_context = resolve_battle_context(context) if context is not None else None
    results = []
    team_status_effects = get_team_status_effects(team, moves_data)
    if any(is_sv(member, opponent, explicit_context) for member in team):
        team_status_effects = {m["StatusEffect"] for member in team for m in get_moves(member, moves_data)
                               if m.get("StatusEffect") and not status_block_reason(member, opponent, m, m["StatusEffect"], targeted=m.get("Move") != "Toxic Spikes", context=explicit_context)}
    opponent_moves = get_moves(opponent, moves_data)
    dmax_note = get_opponent_dmax_note(opponent)
    opponent_hp = get_stat(opponent, "HP")
    opponent_spe = get_stat(opponent, "SPE")
    opponent_is_dmax = dmax_note != ""
    offensive_target_hp = (
        opponent_hp * 2
        if opponent_is_dmax
        else opponent_hp
    )
    for pokemon in team:
        context = context_for_pair(pokemon, opponent, explicit_context)
        member_weather = (weather_by_member.get(pokemon.get("MemberID"), weather_override)
                          if weather_by_member is not None else weather_override)
        effective_weather = _weather_for_calculation(pokemon, opponent, member_weather, context)
        best_move, best_score, worst_move, worst_score, ratio = calculate_matchup_ratio(
            pokemon,
            opponent,
            items,
            ability_rules,
            moves_data,
            weather_override=member_weather,
            context=context,
        )
        if best_move is None:
            continue
        if worst_move is None:
            raise RuntimeError(
                f"No valid incoming move found for "
                f"{opponent.get('Pokemon', 'Unknown opponent')}."
            )
        best_move = resolve_move_for_matchup(
            pokemon,
            opponent,
            best_move,
            context=context,
        )
        worst_move = resolve_move_for_matchup(
            opponent,
            pokemon,
            worst_move,
            context=context.reversed(),
        )
        # The scoring path resolves Weather Ball under the projected weather.
        # Use that same effective type for the displayed recommendation and
        # effectiveness badges. With no override, Full Analysis remains neutral.
        best_move = _weather_resolved_move(
            pokemon, opponent, best_move, effective_weather if context.mechanics_family == "sv" else member_weather, context=context,
        )
        worst_move = _weather_resolved_move(
            opponent, pokemon, worst_move, effective_weather if context.mechanics_family == "sv" else member_weather, context=context.reversed(),
        )
        item_multiplier = move_item_score_multiplier(pokemon, opponent, best_move, items, ability_rules,
            weather_override=member_weather, context=context, actual_score=best_score)
        item_boosted = item_multiplier > 1
        base_move_score = (
            best_score / item_multiplier
            if item_boosted
            else best_score
        )
        item_bonus_amount = best_score - base_move_score
        boosted_body_press_score = calculate_boosted_body_press_score(
            pokemon,
            opponent,
            items,
            ability_rules,
            moves_data
        )
        best_hp_ratio = best_score / opponent_hp if opponent_hp else None
        (
            offensive_min_damage,
            offensive_max_damage,
        ) = calculate_damage_range(
            pokemon,
            opponent,
            best_move,
            items,
            ability_rules,
            weather_override=member_weather,
            context=context,
        )
        offensive_possible_target_hp = get_stat(
            opponent,
            "HP",
            AVERAGE_OPPONENT_IV,
        )
        (
            offensive_possible_min_damage,
            offensive_possible_max_damage,
        ) = calculate_damage_range(
            pokemon,
            opponent,
            best_move,
            items,
            ability_rules,
            defender_opponent_iv_override=AVERAGE_OPPONENT_IV,
            weather_override=member_weather,
            context=context,
        )
        (
            incoming_min_damage,
            incoming_max_damage,
        ) = calculate_damage_range(
            opponent,
            pokemon,
            worst_move,
            items,
            ability_rules,
            weather_override=member_weather,
            context=context.reversed(),
        )
        team_member_hp = get_stat(pokemon, "HP")
        incoming_hp_ratio = (
            (
                incoming_min_damage + incoming_max_damage
            )
            / 2
            / team_member_hp
            if (
                incoming_min_damage is not None
                and incoming_max_damage is not None
                and team_member_hp > 0
            )
            else None
        )
        effective_team_speed = (
            pokemon.get("SPE", 0)
            * get_item_speed_multiplier(
                pokemon,
                items,
            )
        )
        effective_opponent_speed = opponent_spe
        if context.mechanics_family == "sv":
            effective_team_speed *= get_weather_speed_multiplier(pokemon, effective_weather, opponent=opponent, context=context)
            effective_opponent_speed *= get_weather_speed_multiplier(opponent, effective_weather, opponent=pokemon, context=context.reversed())
        team_moves_second = effective_team_speed < effective_opponent_speed
        # Survival OHKO only appears when the team member moves second
        # and the opponent's minimum modeled roll does not KO first.
        is_immune, unknown_incoming = incoming_damage_profile(opponent, pokemon, opponent_moves,
            items, ability_rules, weather_override=member_weather, context=context.reversed())
        likely_survives_first_hit = not unknown_incoming and (
            incoming_min_damage is None or incoming_min_damage < team_member_hp
        )
        attacker_moves = get_moves(
            pokemon,
            moves_data,
        )
        battle_notes = build_battle_notes(
            pokemon,
            opponent,
            best_move,
            best_score,
            worst_move,
            worst_score,
            ratio,
            ability_rules,
            boosted_body_press_score,
            team_status_effects,
            opponent_moves,
            best_hp_ratio,
            incoming_hp_ratio,
            team_moves_second,
            likely_survives_first_hit,
            dmax_note,
            items,
            attacker_moves,
            offensive_min_damage,
            offensive_max_damage,
            offensive_target_hp,
            offensive_possible_min_damage,
            offensive_possible_max_damage,
            offensive_possible_target_hp,
            incoming_min_damage,
            incoming_max_damage,
            team_member_hp,
            modeled_weather=effective_weather, context=context,
        )
        incoming_type_multiplier = get_move_type_multiplier(
            worst_move,
            get_effective_pokemon_types(
                pokemon, context=context.reversed()
            ),
        )
        incoming_multiplier = calculate_incoming_multiplier(
            opponent,
            pokemon,
            worst_move,
            items,
            ability_rules,
            context=context.reversed(),
        )
        offensive_type_multiplier = get_move_type_multiplier(
            best_move,
            get_effective_pokemon_types(
                opponent, context=context
            ),
        )
        offensive_multiplier = calculate_offensive_multiplier(
            pokemon,
            opponent,
            best_move,
            items,
            ability_rules,
            context=context,
        )
        results.append({
            "Pokemon": pokemon["Pokemon"],
            "MemberID": pokemon.get("MemberID"),
            "Gender": pokemon.get("Gender"),
            "Best Move": best_move["Move"],
            "Best MoveScore": round(best_score, 2),
            "Base MoveScore": round(base_move_score, 2),
            "Best Move Type": best_move.get("Type"),
            "Best Move Category": best_move.get("Category"),
            **({"Best Move Accuracy": best_move.get("Accuracy"), "Best Move Power": best_move.get("Power"),
                "Worst Incoming Move Accuracy": worst_move.get("Accuracy"), "Worst Incoming Move Power": worst_move.get("Power")}
               if context.mechanics_family == "sv" else {}),
            "Item Boosted": item_boosted,
            "Item Multiplier": round(item_multiplier, 4),
            "Item Bonus Amount": round(item_bonus_amount, 2),
            "Held Item": pokemon.get("Held Item"),
            "Best Move Type Multiplier": round(
                offensive_type_multiplier,
                2,
            ),
            "Best Move Multiplier": round(offensive_multiplier, 2),
            "Worst Incoming Move": worst_move["Move"],
            "Worst Incoming Move Type": worst_move.get("Type"),
            "Worst Incoming Move Category": worst_move.get("Category"),
            "Incoming Type Multiplier": round(
                incoming_type_multiplier,
                2,
            ),
            "Incoming Multiplier": round(incoming_multiplier, 2),
            "Incoming Worst Score": round(worst_score, 2),
            "Is Immune": is_immune,
            "Unmodeled Incoming Damage": bool(unknown_incoming),
            "Ratio": round(ratio, 2),
            "Battle Notes": battle_notes,
            "Notes": note_text(battle_notes),
        })
    if not results:
        return []
    return sorted(
        results,
        key=lambda row: row["Ratio"],
        reverse=True
    )
