from engine.data_loader import load_json
from engine.battle_reference_cache import reference_type_chart
from engine.battle_context import is_tera_active, context_for_pair


ABILITY_BYPASS_NAMES = {
    "Mold Breaker",
    "Teravolt",
    "Turboblaze",
}

NON_IGNORABLE_DEFENSIVE_ABILITIES = {
    "Prism Armor",
    "Full Metal Body",
    "Shadow Shield",
}

SOUND_TAGS = {
    "sound",
    "soundbased",
    "soundmove",
}

BULLET_TAGS = {
    "bullet",
    "ballbomb",
    "ballorb",
    "bomb",
    "bulletproof",
}


WEATHER_SETTING_ABILITIES = {
    "Drought": "Sun",
    "Drizzle": "Rain",
    "Sand Stream": "Sandstorm",
    "Snow Warning": "Hail",
}


SILVALLY_MEMORY_TYPE_MAP = {
    "bug memory": "Bug",
    "dark memory": "Dark",
    "dragon memory": "Dragon",
    "electric memory": "Electric",
    "fairy memory": "Fairy",
    "fighting memory": "Fighting",
    "fire memory": "Fire",
    "flying memory": "Flying",
    "ghost memory": "Ghost",
    "grass memory": "Grass",
    "ground memory": "Ground",
    "ice memory": "Ice",
    "poison memory": "Poison",
    "psychic memory": "Psychic",
    "rock memory": "Rock",
    "steel memory": "Steel",
    "water memory": "Water",
}


def get_silvally_memory_type(pokemon):
    """Return Silvally's active RKS System type from its held Memory."""

    if not isinstance(pokemon, dict):
        return None

    pokemon_name = str(
        pokemon.get("Pokemon") or ""
    ).strip().casefold()

    if pokemon_name != "silvally":
        return None

    held_item = " ".join(
        str(
            pokemon.get("Held Item")
            or ""
        ).strip().casefold().split()
    )

    return SILVALLY_MEMORY_TYPE_MAP.get(
        held_item
    )


def get_active_tera_type(pokemon, context=None, *, attacker=False):
    """Get validated active Tera Type for the designated battle participant.

    A Tera Type alone does not imply an activated Terastallization.
    """
    if context is None:
        active = is_tera_active(pokemon)
    elif context.mechanics_family != "sv":
        return None
    else:
        active = (context.attacker_terastallized if attacker
                  else context.defender_terastallized)
    if not active:
        return None
    tera_type = str(pokemon.get("TeraType") or "").strip()
    valid_types = {
        "Normal", "Fire", "Water", "Electric", "Grass", "Ice", "Fighting",
        "Poison", "Ground", "Flying", "Psychic", "Bug", "Rock", "Ghost",
        "Dragon", "Dark", "Steel", "Fairy",
    }
    if tera_type not in valid_types:
        raise ValueError(f"An active Terastallization requires a valid TeraType: {tera_type!r}")
    return tera_type


def get_effective_pokemon_types(pokemon, *, context=None, attacker=False):
    """Return the Pokémon's active defensive typing.

    Silvally is always Normal without a Memory. With a Memory, RKS System
    changes it to the corresponding single type. Type: Null and every other
    Pokémon retain their stored types.
    """

    if not isinstance(pokemon, dict):
        return [None, None]

    tera_type = get_active_tera_type(pokemon, context, attacker=attacker)
    if tera_type:
        return [tera_type, ""]

    pokemon_name = str(
        pokemon.get("Pokemon") or ""
    ).strip().casefold()

    if pokemon_name == "silvally":
        memory_type = get_silvally_memory_type(
            pokemon
        )
        return [
            memory_type or "Normal",
            "",
        ]

    return [
        pokemon.get("Type1"),
        pokemon.get("Type2"),
    ]


def get_battle_types(pokemon):
    """Active defensive types in a snapshot; otherwise preserve stored typing."""
    if is_tera_active(pokemon):
        return get_effective_pokemon_types(pokemon)
    return [pokemon.get("Type1"), pokemon.get("Type2")]


# Scarlet/Violet move classes (not the broader Legends Z-A slicing list).
_SLICING_MOVES = frozenset("cut|razor leaf|slash|fury cutter|air cutter|aerial ace|leaf blade|night slash|air slash|x-scissor|psycho cut|cross poison|sacred sword|razor shell|secret sword|solar blade|behemoth blade|stone axe|ceaseless edge|population bomb|kowtow cleave|psyblade|bitter blade|aqua cutter|mighty cleave|tachyon cutter".split("|"))
_WIND_MOVES = frozenset("gust|whirlwind|blizzard|aeroblast|icy wind|twister|heat wave|air cutter|hurricane|petal blizzard|fairy wind|springtide storm|bleakwind storm|wildbolt storm|sandsear storm".split("|"))


def move_is_slicing(move):
    return str(move.get("Move") or "").strip().casefold() in _SLICING_MOVES


def move_is_wind(move):
    return str(move.get("Move") or "").strip().casefold() in _WIND_MOVES


def galvanize_applies(attacker, move, context=None):
    context = context_for_pair(attacker, {}, context)
    return (context.mechanics_family == "sv"
            and str(attacker.get("Ability") or "").strip().casefold() == "galvanize"
            and move.get("Category") in {"Physical", "Special"}
            and move.get("Type") == "Normal"
            and str(move.get("Move") or "").casefold() != "revelation dance"
            and not (str(move.get("Move") or "").casefold() == "tera blast"
                     and get_active_tera_type(attacker, context, attacker=True)))


_SV_DEFENSIVE_RULES = (
    {"Ability": "Earth Eater", "Effect": "Immunity", "TargetType": "Ground", "Modifier": 0},
    {"Ability": "Well-Baked Body", "Effect": "Immunity", "TargetType": "Fire", "Modifier": 0},
    {"Ability": "Wind Rider", "Effect": "Immunity", "TargetType": "Wind", "Modifier": 0},
    {"Ability": "Purifying Salt", "Effect": "Reduction", "TargetType": "Ghost", "Modifier": 0.5},
)
_RUIN_STATS = {"sword of ruin": "DEF", "beads of ruin": "SPD",
               "tablets of ruin": "ATK", "vessel of ruin": "SPA"}


def get_ruin_stat_multiplier(pokemon, other, stat, context=None):
    """Continuous field effects; not stat stages or bypassable hit effects."""
    if context_for_pair(pokemon, other, context).mechanics_family != "sv":
        return 1.0
    own = str(pokemon.get("Ability") or "").strip().casefold()
    opposing = str(other.get("Ability") or "").strip().casefold()
    return 0.75 if own != opposing and _RUIN_STATS.get(opposing) == stat else 1.0


def get_effective_move_type(attacker, move, *, context=None):
    """Return a move's deterministic active type for this attacker."""

    if not isinstance(move, dict):
        return None

    move_name = str(
        move.get("Move") or ""
    ).strip().casefold()

    if move_name == "tera blast":
        active = get_active_tera_type(attacker, context, attacker=True)
        if active:
            return active
        return "Electric" if galvanize_applies(attacker, dict(move, Type="Normal"), context) else "Normal"

    if context_for_pair(attacker, {}, context).mechanics_family == "sv":
        if move_name == "revelation dance":
            return get_active_tera_type(attacker, context, attacker=True) or attacker.get("Type1") or attacker.get("Type2") or "Normal"
        if move_name == "raging bull":
            name = str(attacker.get("Pokemon") or "").casefold()
            if "tauros" in name:
                for breed, move_type in (("blaze", "Fire"), ("aqua", "Water"), ("combat", "Fighting")):
                    if breed in name:
                        return move_type
            return "Electric" if galvanize_applies(attacker, dict(move, Type="Normal"), context) else "Normal"

    if move_name == "multi-attack":
        memory_type = get_silvally_memory_type(
            attacker
        )
        if memory_type:
            return memory_type

    return "Electric" if galvanize_applies(attacker, move, context) else move.get("Type")


def entry_weather(pokemon, *, context=None):
    """Resolve entry weather using the battle generation, not a global flag."""
    sv = context_for_pair(pokemon, {}, context).mechanics_family == "sv"
    ability = pokemon.get("Ability")
    if sv and ability == "Orichalcum Pulse":
        return "Sun"
    if sv and ability == "Snow Warning":
        return "Snow"
    return WEATHER_SETTING_ABILITIES.get(ability)


def get_guaranteed_weather(attacker, defender, *, context=None):
    """Return deterministic entry weather established by the matchup.

    If both Pokémon set the same weather, that weather is guaranteed. If only
    one sets weather, that weather is guaranteed. If both set different weather,
    the Compass does not infer activation order and treats the final weather as
    unknown.
    """

    context = context_for_pair(attacker, defender, context)
    attacker_weather = entry_weather(attacker, context=context)
    defender_weather = entry_weather(defender, context=context)

    if attacker_weather and defender_weather:
        if attacker_weather == defender_weather:
            return attacker_weather
        return None

    return attacker_weather or defender_weather


def get_weather_damage_multiplier(move, weather, *, context=None):
    """Return deterministic weather's direct damage modifier."""

    move_type = move.get("Type")
    if (context is not None and context.mechanics_family == "sv"
            and weather in {"Rain", "Snow", "Sandstorm"}
            and move.get("Move") in {"Solar Beam", "Solar Blade"}):
        return 0.5

    if weather == "Sun":
        if move_type == "Fire":
            return 1.5
        if move_type == "Water":
            if (move.get("Move") == "Hydro Steam" and context is not None
                    and context.mechanics_family == "sv"):
                return 1.5
            return 0.5

    if weather == "Rain":
        if move_type == "Water":
            return 1.5
        if move_type == "Fire":
            return 0.5

    return 1


def get_weather_defense_stat_multiplier(
    defender,
    move,
    weather,
    *, context=None,
):
    """Return deterministic weather's modifier to the targeted defense."""

    defender_types = set(
        get_effective_pokemon_types(
            defender, context=context
        )
    )

    if weather == "Snow" and context_for_pair({}, defender, context).mechanics_family == "sv":
        return 1.5 if "Ice" in defender_types and (move.get("Category") == "Physical"
                        or move.get("DamageMethod") == "TargetDEFasSPD") else 1
    if weather != "Sandstorm" or "Rock" not in defender_types:
        return 1

    # In Sword/Shield, sandstorm raises Rock-type Special Defense by 50%.
    # Psyshock/Psystrike-style moves are Special but target DEF, so they do not
    # receive this modifier.
    if (
        move.get("Category") == "Special"
        and move.get("DamageMethod") != "TargetDEFasSPD"
    ):
        return 1.5

    return 1


def load_type_chart():
    return load_json("type_chart")


def get_type_multiplier(attack_type, defender_types):
    type_chart = reference_type_chart(load_type_chart)
    multiplier = 1

    for defender_type in defender_types:
        if defender_type:
            multiplier *= type_chart.get(
                attack_type,
                {},
            ).get(
                defender_type,
                1,
            )

    return multiplier


def normalize_mechanics_tag(value):
    if not isinstance(value, str):
        return ""

    return "".join(
        character
        for character in value.lower()
        if character.isalnum()
    )


def move_has_any_tag(move, accepted_tags):
    raw_tags = move.get("MechanicsTags")

    if not isinstance(raw_tags, list):
        return False

    normalized_tags = {
        normalize_mechanics_tag(tag)
        for tag in raw_tags
        if isinstance(tag, str)
    }

    return bool(
        normalized_tags.intersection(
            accepted_tags
        )
    )


def move_is_sound_based(move):
    return move_has_any_tag(
        move,
        SOUND_TAGS,
    )


def move_is_ball_or_bomb(move):
    return move_has_any_tag(
        move,
        BULLET_TAGS,
    )


def move_makes_contact(move):
    return move.get("MakesContact") in {
        True,
        "TRUE",
        "True",
        "Yes",
        "Y",
        1,
    }


def attacker_ignores_defender_ability(
    attacker,
    defender,
    ability_rules,
    move=None,
):
    if not attacker:
        return False

    attacker_ability = attacker.get("Ability")
    defender_ability = defender.get("Ability")

    if defender_ability in NON_IGNORABLE_DEFENSIVE_ABILITIES:
        return False

    if move and move.get("IgnoresDefenderAbility"):
        return True

    if not attacker_ability:
        return False

    if attacker_ability in ABILITY_BYPASS_NAMES:
        return True

    return any(
        rule.get("Ability") == attacker_ability
        and rule.get("Effect") == "AbilityBypass"
        for rule in ability_rules
    )


def get_stab_multiplier(
    move_type,
    attacker_types,
    attacker=None,
    ability_rules=None,
    *,
    context=None,
):
    tera_type = get_active_tera_type(attacker, context, attacker=True) if attacker is not None else None
    if tera_type:
        original_stab = move_type in attacker_types
        if move_type != tera_type and not original_stab:
            return 1
        adaptability = str(attacker.get("Ability") or "").casefold() == "adaptability"
        if move_type == tera_type:
            if adaptability:
                return 2.25 if original_stab else 2.0
            return 2.0 if original_stab else 1.5
        # Adaptability boosts only the active Tera Type after transforming.
        return 1.5

    if move_type not in attacker_types:
        return 1

    if attacker is None:
        return 1.5

    if ability_rules is None:
        ability_rules = []

    ability_name = attacker.get("Ability")

    for rule in ability_rules:
        if rule.get("Ability") != ability_name:
            continue

        if (
            rule.get("Effect") == "STABBoost"
            and rule.get("TargetType") == "STAB"
        ):
            return rule.get(
                "Modifier",
                1.5,
            )

    return 1.5


def get_item_record(item_name, items):
    if not item_name:
        return None

    for item in items:
        if item.get("Item") == item_name:
            return item

    return None


def item_move_filters_match(item, move):
    move_type_affected = item.get(
        "MoveTypeAffected"
    )
    move_category_affected = item.get(
        "MoveCategoryAffected"
    )

    type_matches = (
        move_type_affected
        in [
            None,
            "None",
            move.get("Type"),
        ]
    )

    category_matches = (
        move_category_affected
        in [
            None,
            "None",
            move.get("Category"),
        ]
    )

    return (
        type_matches
        and category_matches
    )


def get_item_damage_multiplier(
    attacker,
    defender,
    move,
    items,
    effectiveness=1,
    effective_power=None,
):
    item = get_item_record(
        attacker.get("Held Item"),
        items,
    )

    if item is None:
        return 1

    if item.get("EffectType") != "DamageMultiplier":
        return 1

    if item.get("AppliesTo") != "Offense":
        return 1

    if not item_move_filters_match(
        item,
        move,
    ):
        return 1

    condition = item.get("Condition")

    if (
        condition == "SuperEffective"
        and effectiveness <= 1
    ):
        return 1

    if condition == "DamagingMove":
        if move.get("Category") == "Status":
            return 1

        modeled_power = (
            effective_power
            if effective_power is not None
            else move.get("Power")
        )

        if not modeled_power:
            return 1

    return item.get(
        "Multiplier",
        1,
    )


def get_item_attack_stat_multiplier(
    attacker,
    move,
    items,
):
    item = get_item_record(
        attacker.get("Held Item"),
        items,
    )

    if item is None:
        return 1

    if item.get("EffectType") != "StatMultiplier":
        return 1

    if item.get("AppliesTo") != "Offense":
        return 1

    if not item_move_filters_match(
        item,
        move,
    ):
        return 1

    stat_affected = item.get("StatAffected")
    move_category = move.get("Category")

    if (
        stat_affected == "ATK"
        and move_category != "Physical"
    ):
        return 1

    if (
        stat_affected == "SPA"
        and move_category != "Special"
    ):
        return 1

    return item.get(
        "Multiplier",
        1,
    )


def get_item_defense_stat_multiplier(
    defender,
    move,
    items,
):
    item = get_item_record(
        defender.get("Held Item"),
        items,
    )

    if item is None:
        return 1

    if item.get("EffectType") != "StatMultiplier":
        return 1

    if item.get("AppliesTo") != "Defense":
        return 1

    stat_affected = item.get("StatAffected")
    damage_method = move.get("DamageMethod")
    move_category = move.get("Category")

    targets_defense = (
        move_category == "Physical"
        or damage_method == "TargetDEFasSPD"
    )

    targets_special_defense = (
        move_category == "Special"
        and damage_method != "TargetDEFasSPD"
    )

    if stat_affected == "DEF/SPD":
        return item.get(
            "Multiplier",
            1,
        )

    if (
        stat_affected == "DEF"
        and targets_defense
    ):
        return item.get(
            "Multiplier",
            1,
        )

    if (
        stat_affected == "SPD"
        and targets_special_defense
    ):
        return item.get(
            "Multiplier",
            1,
        )

    return 1


def get_item_speed_multiplier(
    pokemon,
    items,
):
    item = get_item_record(
        pokemon.get("Held Item"),
        items,
    )

    if item is None:
        return 1

    if (
        item.get("EffectType") == "StatMultiplier"
        and item.get("AppliesTo") == "Speed"
        and item.get("StatAffected") == "SPE"
    ):
        return item.get(
            "Multiplier",
            1,
        )

    return 1


def get_item_immunity_multiplier(
    defender,
    move,
    items,
):
    item = get_item_record(
        defender.get("Held Item"),
        items,
    )

    if item is None:
        return 1

    if item.get("EffectType") != "Immunity":
        return 1

    if item.get("AppliesTo") != "Defense":
        return 1

    if item.get("MoveTypeAffected") == move.get("Type"):
        return item.get(
            "Multiplier",
            0,
        )

    return 1


def get_item_multiplier(
    item_name,
    move,
    items,
    effective_power=None,
):
    """Backward-compatible alias for simple offensive item boosts."""

    attacker = {
        "Held Item": item_name,
    }

    return get_item_damage_multiplier(
        attacker,
        {},
        move,
        items,
        effectiveness=1,
        effective_power=effective_power,
    )


def ability_rule_applies(
    rule,
    move,
    effectiveness,
):
    effect = rule.get("Effect")
    target_type = rule.get("TargetType")
    move_type = move.get("Type")
    move_category = move.get("Category")

    if effect == "Immunity":
        if target_type == "Wind" and move_is_wind(move):
            return True
        if target_type == move_type:
            return True

        if (
            target_type == "Sound"
            and move_is_sound_based(move)
        ):
            return True

        if (
            target_type == "Bullet"
            and move_is_ball_or_bomb(move)
        ):
            return True

        if (
            target_type == "NotSuperEffective"
            and effectiveness <= 1
        ):
            return True

        return False

    if effect == "Reduction":
        if target_type == move_type:
            return True

        if (
            target_type == "SuperEffective"
            and effectiveness > 1
        ):
            return True

        if target_type == move_category:
            return True

        if (
            target_type == "Contact"
            and move_makes_contact(move)
        ):
            return True

        return False

    if effect == "Vulnerability":
        if target_type == move_type:
            return True

        if target_type == move_category:
            return True

        if (
            target_type == "Contact"
            and move_makes_contact(move)
        ):
            return True

    return False


def get_applicable_ability_rules(
    defender,
    move,
    ability_rules,
    effectiveness=1,
    attacker=None,
    *, context=None,
):
    """Return defensive Ability rules that apply to this specific move."""

    ability_name = defender.get("Ability")

    if not ability_name:
        return []

    if attacker_ignores_defender_ability(
        attacker,
        defender,
        ability_rules,
        move,
    ):
        return []

    rules = ability_rules
    if context_for_pair(attacker or {}, defender, context).mechanics_family == "sv":
        move = resolve_item_contact(attacker or {}, move, context=context_for_pair(attacker or {}, defender, context))
        from engine.status_protection import priority_block_reason
        if attacker and move.get("Category") != "Status" and priority_block_reason(attacker, defender, move, context, ability_rules):
            return [{"Ability": ability_name, "Effect": "Immunity", "Modifier": 0}]
        rules = (*ability_rules, *_SV_DEFENSIVE_RULES)
    return [
        rule
        for rule in rules
        if (
            rule.get("Ability") == ability_name
            and rule.get("Effect")
            in {
                "Immunity",
                "Reduction",
                "Vulnerability",
            }
            and ability_rule_applies(
                rule,
                move,
                effectiveness,
            )
        )
    ]


def get_ability_multiplier(
    defender,
    move,
    ability_rules,
    effectiveness=1,
    attacker=None,
    *, context=None,
):
    multiplier = 1

    for rule in get_applicable_ability_rules(
        defender,
        move,
        ability_rules,
        effectiveness,
        attacker,
        context=context,
    ):
        modifier = rule.get(
            "Modifier",
            1,
        )

        if rule.get("Effect") == "Immunity":
            return modifier

        multiplier *= modifier

    return multiplier


def get_attack_stat_multiplier(
    attacker,
    move,
    ability_rules,
):
    ability_name = attacker.get("Ability")

    if not ability_name:
        return 1

    for rule in ability_rules:
        if rule.get("Ability") != ability_name:
            continue

        if rule.get("Effect") != "AttackBoost":
            continue

        if rule.get("TargetType") == move.get("Category"):
            return rule.get(
                "Modifier",
                1,
            )

    return 1


def get_attack_reduction_multiplier(
    attacker,
    defender,
    move,
    ability_rules,
    *, context=None,
):
    defender_ability = defender.get("Ability")

    if not defender_ability:
        return 1

    for rule in ability_rules:
        if rule.get("Ability") != defender_ability:
            continue

        if rule.get("Effect") != "AttackReduction":
            continue

        if rule.get("TargetType") == move.get("Category"):
            if (defender_ability == "Intimidate"
                    and attacker.get("Ability") == "Guard Dog"
                    and context_for_pair(attacker, defender, context).mechanics_family == "sv"):
                return 1 if move.get("DamageMethod") in {"UseDEF", "TargetATK"} else 1.5
            return rule.get("Modifier", 1)

    return 1


# Direct, deterministic Ability power modifiers shared by scoring and OHKO ranges.
# Move names are only needed for families not tagged in moves.json.
_BITE_MOVES = {
    "bite", "crunch", "fire fang", "ice fang", "thunder fang",
    "poison fang", "psychic fangs", "fishious rend", "jaw lock",
}
_PUNCH_MOVES = {
    "comet punch", "dizzy punch", "drain punch", "dynamic punch",
    "fire punch", "focus punch", "hammer arm", "ice punch", "mach punch",
    "mega punch", "meteor mash", "power-up punch", "shadow punch",
    "sky uppercut", "thunder punch", "bullet punch", "plasma fists",
    "double iron bash",
}
_SV_PUNCH_MOVES = _PUNCH_MOVES | {
    "ice hammer", "wicked blow", "surging strikes", "headlong rush",
    "jet punch", "rage fist",
}
_VARIABLE_TWO_TO_FIVE_MOVES = frozenset({
    "arm thrust", "barrage", "bone rush", "bullet seed", "comet punch",
    "double slap", "fury attack", "fury swipes", "icicle spear", "pin missile",
    "rock blast", "scale shot", "spike cannon", "tail slap", "water shuriken",
})


def move_is_punching(move, *, sv=True):
    names = _SV_PUNCH_MOVES if sv else _PUNCH_MOVES
    return (move.get("Category") == "Physical"
            and str(move.get("Move") or "").strip().casefold() in names)


def move_has_variable_two_to_five_hits(move):
    return (move.get("Category") in {"Physical", "Special"}
            and str(move.get("Move") or "").strip().casefold() in _VARIABLE_TWO_TO_FIVE_MOVES)


def resolve_item_contact(attacker, move, *, context=None):
    """Return a temporary copy when a glove changes actual move contact."""
    sv = context_for_pair(attacker, {}, context).mechanics_family == "sv"
    applies = sv and attacker.get("Held Item") == "Punching Glove" and move_is_punching(move)
    if applies:
        # Preserve original metadata when evaluating the same move with no
        # item for an item comparison; repeated resolution is idempotent.
        return dict(move, MakesContact=False,
                    _glove_original_contact=move.get("_glove_original_contact", move.get("MakesContact")))
    if "_glove_original_contact" in move:
        result = dict(move)
        result["MakesContact"] = result.pop("_glove_original_contact")
        return result
    return move


def get_item_power_multiplier(attacker, move, items, *, context=None):
    """Punching Glove boosts base power (before Tera's minimum-power rule)."""
    if context_for_pair(attacker, {}, context).mechanics_family != "sv" or not move_is_punching(move):
        return 1.0
    item = get_item_record(attacker.get("Held Item"), items or [])
    if item and item.get("EffectType") == "PowerMultiplier" and item.get("Condition") == "PunchingMove":
        return float(item.get("Multiplier", 1))
    return 1.0


def accuracy_dependent_strikes(attacker, move, defender=None):
    """(Power factor, probability of reaching strike | first strike lands).

    Initial accuracy remains informational, as elsewhere in the Compass.
    No Guard and Skill Link remove continuation checks. Loaded Dice's special
    interactions are deliberately deferred; ordinary 2–5 hits are separate.
    """
    name = move.get("Move")
    if name not in {"Triple Kick", "Triple Axel", "Population Bomb"}:
        return ()
    count = 10 if name == "Population Bomb" else 3
    try:
        accuracy = max(0.0, min(1.0, float(move.get("Accuracy") or 90) / 100))
    except (TypeError, ValueError):
        accuracy = 0.9
    if attacker.get("Ability") in {"Skill Link", "No Guard"} or (defender or {}).get("Ability") == "No Guard":
        accuracy = 1.0
    return tuple((1 if name == "Population Bomb" else i + 1, accuracy ** i) for i in range(count))


def multistrike_navigation_text(move, *, gen9=False):
    """Shared wording across move dialogs, including partial models."""
    name = move.get("Move")
    if move_has_variable_two_to_five_hits(move):
        modifier = "Skill Link or Loaded Dice" if gen9 else "Skill Link"
        return f"Hits 2–5 times; the Compass normally assumes 3 hits (adjusted for {modifier})."
    if name in {"Triple Kick", "Triple Axel", "Population Bomb"}:
        limit = 10 if name == "Population Bomb" else 3
        text = f"Up to {limit} strikes; estimates assume the first connects and account for later accuracy checks."
        if gen9:
            text += " Loaded Dice's special interaction is not modeled."
        return text
    if name == "Beat Up":
        return "Party-dependent strikes and power are not modeled."
    return None


def modeled_hit_count(attacker, move, items=None, *, context=None):
    """Use the agreed average, not a full probability distribution."""
    if move_has_variable_two_to_five_hits(move):
        # Skill Link is already the maximum and cannot benefit from Dice.
        if attacker.get("Ability") == "Skill Link":
            return 5.0
        if (context_for_pair(attacker, {}, context).mechanics_family == "sv"
                and attacker.get("Held Item") == "Loaded Dice" and get_item_record("Loaded Dice", items or [])):
            return 4.5
        return 3.0
    strikes = accuracy_dependent_strikes(attacker, move)
    if strikes:
        return sum(weight for _, weight in strikes)
    try:
        hits = float(move.get("Hits", 1))
        return hits if hits > 0 else 1.0
    except (TypeError, ValueError):
        return 1.0


def get_item_hit_multiplier(attacker, move, items, *, context=None):
    """Attribute the hit-count increase for UI score breakdowns only."""
    actual = modeled_hit_count(attacker, move, items, context=context)
    baseline = modeled_hit_count(dict(attacker, **{"Held Item": None}), move, items, context=context)
    return actual / baseline


_PULSE_MOVES = {
    "aura sphere", "dark pulse", "dragon pulse", "heal pulse",
    "origin pulse", "terrain pulse", "water pulse",
}


def get_direct_ability_power_multiplier(attacker, move, *, context=None):
    """Deterministic generation-aware power modifiers for the relevant move.

    These are conditional on an equipped Ability, not species eligibility. Effects
    needing prior triggers (Flash Fire), doubles allies, or uncertain battle state
    are intentionally excluded.
    """
    ability = str(attacker.get("Ability") or "").strip().casefold()
    name = str(move.get("Move") or "").strip().casefold()
    category = str(move.get("Category") or "")
    mtype = str(move.get("Type") or "")
    if category not in {"Physical", "Special"}:
        return 1.0
    sv = context_for_pair(attacker, {}, context).mechanics_family == "sv"
    if ability == "tough claws" and move_makes_contact(resolve_item_contact(attacker, move, context=context)):
        return 1.3
    if ability == "strong jaw" and name in _BITE_MOVES:
        return 1.5
    if ability == "iron fist" and (name in _PUNCH_MOVES or (sv and move_is_punching(move))):
        return 1.2
    if ability == "mega launcher" and name in _PULSE_MOVES and name != "heal pulse":
        return 1.5
    if ability == "steelworker" and mtype == "Steel":
        return 1.5
    if ability == "punk rock" and move_is_sound_based(move):
        return 1.3
    # The Gen IX PokéAPI catalog uses a typographic apostrophe.
    if (ability == "dragon's maw" or (sv and ability == "dragon’s maw")) and mtype == "Dragon":
        return 1.5
    if ability == "transistor" and mtype == "Electric":
        return 1.3 if sv else 1.5
    if sv and ability == "sharpness" and move_is_slicing(move):
        return 1.5
    if sv and ability == "rocky payload" and mtype == "Rock":
        return 1.5
    if sv and ability == "galvanize" and (move.get("_galvanized") or galvanize_applies(attacker, move, context)):
        return 1.2
    if ability == "water bubble" and mtype == "Water":
        return 2.0
    return 1.0


def get_move_power_multiplier(
    attacker,
    move,
    ability_rules,
    *, context=None,
):
    direct_multiplier = get_direct_ability_power_multiplier(attacker, move, context=context)
    ability_name = attacker.get("Ability")

    if not ability_name:
        return direct_multiplier

    for rule in ability_rules:
        if rule.get("Ability") != ability_name:
            continue

        if rule.get("Effect") != "PowerBoost":
            continue

        if (
            rule.get("TargetType") == "LowPower"
            and move.get("Power", 0) <= 60
        ):
            return direct_multiplier * rule.get(
                "Modifier",
                1,
            )

    return direct_multiplier