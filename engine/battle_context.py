"""Validated, immutable game-mechanics identity for battle calculations.

Milestone 0.2: transport only. Generation-specific effects (Tera, Snow, etc.)
are intentionally NOT activated by selecting an SV context yet.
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
