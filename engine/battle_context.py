"""Validated, immutable game-mechanics identity for battle calculations.

Selecting SV alone does not activate Terastallization. Pair contexts identify
each participant explicitly; live battle snapshots carry transient flags.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from engine.game_support import mechanics_for


@dataclass(frozen=True)
class BattleContext:
    game: str = "Sword"
    attacker_terastallized: bool = False
    defender_terastallized: bool = False

    def __post_init__(self) -> None:
        family = mechanics_for(self.game)  # Reject unsupported/typo game IDs immediately.
        if not isinstance(self.attacker_terastallized, bool) or not isinstance(self.defender_terastallized, bool):
            raise TypeError("Terastallization state must be boolean")
        if family != "sv" and (self.attacker_terastallized or self.defender_terastallized):
            raise ValueError("Terastallization is available only in Scarlet/Violet")

    @property
    def mechanics_family(self) -> str:
        return mechanics_for(self.game)

    def reversed(self) -> "BattleContext":
        """Swap attacker/defender state for an incoming-move evaluation."""
        if self.attacker_terastallized == self.defender_terastallized:
            return self
        return replace(self,
                       attacker_terastallized=self.defender_terastallized,
                       defender_terastallized=self.attacker_terastallized)


def resolve_battle_context(context: BattleContext | None = None) -> BattleContext:
    """Legacy omitted contexts behave exactly like Sword/Shield.

    Explicit contexts must be BattleContext instances; no silent fallback.
    """
    if context is None:
        return BattleContext()
    if not isinstance(context, BattleContext):
        raise TypeError("context must be a BattleContext or None")
    return context


# These keys exist only on short-lived battle snapshots, never on owned Pokémon
# or on the source opponent catalog. Copies made by setup/strategy projections
# retain the flags, so even deeply nested incoming/outgoing calls can resolve
# the correct participant roles without mutable global context.
BATTLE_GAME_KEY = "_battle_game"
BATTLE_TERA_KEY = "_battle_terastallized"


def context_for_pair(attacker, defender, context=None):
    """Resolve explicit context first, otherwise derive it from battle snapshots."""
    if context is not None:
        return resolve_battle_context(context)
    game = attacker.get(BATTLE_GAME_KEY) or defender.get(BATTLE_GAME_KEY)
    if not game:
        return BattleContext()
    return BattleContext(
        game,
        attacker_terastallized=attacker.get(BATTLE_TERA_KEY) is True,
        defender_terastallized=defender.get(BATTLE_TERA_KEY) is True,
    )


def is_tera_active(pokemon):
    return (isinstance(pokemon, dict) and pokemon.get(BATTLE_GAME_KEY) in ("Scarlet", "Violet")
            and pokemon.get(BATTLE_TERA_KEY) is True)
