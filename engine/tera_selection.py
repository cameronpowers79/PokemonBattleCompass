"""Ephemeral, member-specific Terastallization state for a single battle."""
from dataclasses import dataclass
from engine.battle_context import BATTLE_GAME_KEY, BATTLE_TERA_KEY
from engine.mechanics import get_active_tera_type

VALID_TERA_TYPES = frozenset("Normal Fire Water Electric Grass Ice Fighting Poison Ground Flying Psychic Bug Rock Ghost Dragon Dark Steel Fairy".split())


def eligible_tera(member):
    return bool(member.get("MemberID") and member.get("TeraType") in VALID_TERA_TYPES)


def battle_snapshot(record, game, *, active=False):
    """Never modify persistent team or opponent records."""
    result = dict(record, **{BATTLE_GAME_KEY: game, BATTLE_TERA_KEY: bool(active)})
    if game in ("Scarlet", "Violet"):
        result["_reference_game"] = game
    if active:
        get_active_tera_type(result)  # fail early on invalid opponent data
    return result


@dataclass
class BattleTeraSelection:
    """UI-independent state; not part of the saved Journey schema."""
    battle_key: tuple | None = None
    member_id: str | None = None

    def sync(self, game, trainer, battle, team, *, battle_order=None):
        key = (game, trainer, battle, battle_order)
        if self.battle_key != key:
            self.battle_key = key
            self.member_id = None
        if (game not in ("Scarlet", "Violet") or
                not any(eligible_tera(p) and p["MemberID"] == self.member_id for p in team)):
            self.member_id = None
        return self.member_id

    def toggle(self, member_id, team):
        if not self.battle_key or self.battle_key[0] not in ("Scarlet", "Violet"):
            return None
        if member_id is None or self.member_id == member_id:
            self.member_id = None
        elif any(eligible_tera(p) and p["MemberID"] == member_id for p in team):
            self.member_id = member_id
        return self.member_id
