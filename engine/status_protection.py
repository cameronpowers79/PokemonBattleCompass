"""Deterministic single-opponent status and priority eligibility in SV.

No live status, terrain, or hazard activation is inferred here.
"""
from engine.battle_context import context_for_pair
from engine.mechanics import get_effective_pokemon_types, attacker_ignores_defender_ability, move_is_wind, move_is_sound_based

MAJOR = {'poison', 'burn', 'paralysis', 'sleep', 'freeze'}
PRIORITY_GUARDS = {'Armor Tail', 'Dazzling', 'Queenly Majesty'}
FIELD_STATUS = {'Haze', 'Toxic Spikes', 'Spikes', 'Stealth Rock', 'Sticky Web', 'Perish Song'}
# The shared registry has no universal move-target field. These are known
# non-targeted modeled status actions, in addition to the tagged ones below.
SELF_OR_SIDE_STATUS = {'Reflect', 'Light Screen', 'Aurora Veil', 'Tailwind',
                       'Sunny Day', 'Rain Dance', 'Sandstorm', 'Hail', 'Snowscape',
                       'Trick Room', 'Lunar Blessing', 'Aromatherapy', 'Heal Bell',
                       'Substitute', 'Focus Energy', 'Endure', 'Wish', 'Rest'}
SOUND_STATUS = {'Sing', 'Supersonic', 'Screech', 'Metal Sound', 'Growl',
                'Noble Roar', 'Parting Shot', 'Roar', 'Grass Whistle', 'Perish Song',
                'Confide', 'Chatter'}
POWDER = {'Sleep Powder', 'Stun Spore', 'Spore', 'Poison Powder', 'PoisonPowder', 'Cotton Spore'}


def is_sv(attacker, defender, context=None):
    return context_for_pair(attacker or {}, defender, context).mechanics_family == 'sv'


def effective_priority(attacker, move):
    p = float(move.get('Priority') or 0)
    # Terrain is not tracked; Grassy Glide is not assumed to gain priority.
    if move.get('Move') == 'Grassy Glide': p = 0
    if attacker.get('Ability') == 'Prankster' and move.get('Category') == 'Status':
        p += 1
    return p


def mycelium_last(attacker, defender, move, context=None):
    return (is_sv(attacker, defender, context) and attacker.get('Ability') == 'Mycelium Might'
            and move.get('Category') == 'Status')


def ability_bypassed(attacker, defender, move, context=None, ability_rules=()):
    return (attacker_ignores_defender_ability(attacker, defender, ability_rules, move)
            or mycelium_last(attacker, defender, move, context))


def priority_block_reason(attacker, defender, move, context=None, ability_rules=()):
    if not is_sv(attacker, defender, context) or effective_priority(attacker, move) <= 0:
        return None
    if defender.get('Ability') in PRIORITY_GUARDS and not ability_bypassed(attacker, defender, move, context, ability_rules):
        return f"{defender['Ability']} blocks opposing priority moves."
    return None


def status_block_reason(attacker, defender, move, status='', *, targeted=True, context=None, ability_rules=()):
    """Eligibility for a proposed effect, not a prediction that it activates.

    targeted=False covers hazards/contact effects, not directly targeted moves.
    The caller supplies status for known effects; empty status checks targeted
    status moves (e.g. Screech) without conflating stat drops with ailments.
    """
    if not is_sv(attacker, defender, context):
        return None
    ctx = context_for_pair(attacker or {}, defender, context)
    types = set(get_effective_pokemon_types(defender, context=ctx))
    name = str(move.get('Move') or '')
    status = str(status or '').casefold()
    if targeted and move.get('Category') == 'Status':
        tags = set(move.get('MechanicsTags') or ())
        if (move.get('StageChangeTarget') == 'User' or name in SELF_OR_SIDE_STATUS
                or tags.intersection({'Protection', 'Screen', 'RecoveryMove'}) and name != 'Strength Sap'):
            return None  # not an effect directed at this opponent
    if name == 'Leech Seed': status = 'seed'
    if name == 'Yawn': status = 'sleep'
    if name == 'Salt Cure': status = 'salt cure'
    if name in {'Confuse Ray', 'Supersonic', 'Sweet Kiss', 'Swagger', 'Flatter', 'Teeter Dance'}: status = 'confusion'
    if defender.get('StatusImmune') is True and status:
        return 'This opponent is immune to negative status conditions.'
    ability = defender.get('Ability')
    bypass = ability_bypassed(attacker, defender, move, ctx, ability_rules)
    if not targeted:
        bypass = False  # ability bypass does not persist through contact or hazards
    if targeted and name not in FIELD_STATUS:
        reason = priority_block_reason(attacker, defender, move, ctx, ability_rules)
        if reason: return reason
        if move.get('Category') == 'Status':
            if attacker.get('Ability') == 'Prankster' and 'Dark' in types:
                return 'Dark typing blocks opposing Prankster status moves.'
            if not bypass and ability == 'Wind Rider' and move_is_wind(move):
                return 'Wind Rider blocks this wind move.'
            if not bypass and ability == 'Good as Gold':
                return 'Good as Gold blocks targeted status moves.'
            if not bypass and ability == 'Magic Bounce' and (status or name in {'Screech', 'Growl', 'Charm', 'Feather Dance', 'Metal Sound', 'Fake Tears', 'Taunt', 'Encore'}):
                return 'Magic Bounce reflects this status move.'
    if targeted and not bypass and ability == 'Soundproof' and (move_is_sound_based(move) or name in SOUND_STATUS):
        return 'Soundproof blocks this sound move.'
    if status in MAJOR and (ability == 'Comatose' or (not bypass and ability == 'Purifying Salt')):
        return f'{ability} prevents major status conditions.'
    if status == 'burn' and ('Fire' in types or (not bypass and ability in {'Thermal Exchange', 'Water Veil', 'Water Bubble'})):
        return 'The target is immune to burn.'
    if status == 'paralysis' and ('Electric' in types or (not bypass and ability == 'Limber')):
        return 'The target is immune to paralysis.'
    if name == 'Thunder Wave' and 'Ground' in types:
        return 'Ground typing blocks Thunder Wave.'
    if name == 'Thunder Wave' and not bypass and ability in {'Volt Absorb', 'Lightning Rod', 'Motor Drive'}:
        return 'The target is immune to Thunder Wave.'
    if name == 'Nuzzle' and ('Ground' in types or (not bypass and ability in {'Volt Absorb', 'Lightning Rod', 'Motor Drive'})):
        return 'The target is immune to Nuzzle.'
    if status == 'poison' and ((types & {'Poison', 'Steel'} and not (targeted and attacker.get('Ability') == 'Corrosion' and move.get('Category') == 'Status')) or (not bypass and ability in {'Immunity', 'Pastel Veil'})):
        return 'The target is immune to poison.'
    if status == 'sleep' and not bypass and ability in {'Insomnia', 'Vital Spirit', 'Sweet Veil'}:
        return 'The target is immune to sleep.'
    if status == 'freeze' and 'Ice' in types:
        return 'Ice typing prevents freezing.'
    if status == 'seed' and 'Grass' in types:
        return 'Grass typing blocks Leech Seed.'
    if status == 'confusion' and not bypass and ability == 'Own Tempo':
        return 'Own Tempo prevents confusion.'
    if name in POWDER and ('Grass' in types or (not bypass and ability in {'Overcoat', 'Sap Sipper'})):
        return 'The target is immune to powder moves.'
    if name == 'Leech Seed' and not bypass and ability == 'Sap Sipper':
        return 'Sap Sipper blocks Leech Seed.'
    return None
