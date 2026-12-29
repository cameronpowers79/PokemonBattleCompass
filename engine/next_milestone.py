"""Read-only, generation-aware next level-up milestone for Pokémon Details."""
from __future__ import annotations

from engine.pokemon_identity import resolve_pokemon_id, _parts
from engine.gen9_identity import resolve_sv_candidates


def _level(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        n = value
    elif isinstance(value, str) and value.strip().isdigit():
        n = int(value.strip())
    else:
        return None
    return n if 1 <= n <= 100 else None


def sv_evolution_levels(pokemon, steps):
    """Only a predictable level threshold, not friendship, items or weather."""
    name = pokemon.get("Pokemon")
    result = []
    for step in steps:
        if step.get("method") == "level":
            result.append(step.get("level"))
        elif name == "Toxel" and step.get("method") == "Level 30; form determined by Nature":
            # Nature changes the result, not whether evolution occurs.
            result.append(30)
        elif name == "Tyrogue" and step.get("method") == "special" and str(
            step.get("condition", "")
        ).startswith("Reach Lv. 20 with "):
            # Attack and Defense choose the branch, not the timing.
            result.append(20)
    return result


def swsh_evolution_levels(pokemon, evolutions, journey_steps):
    """Use structured evolution conditions, retaining exact regional identity.

    The legacy evolution reference has some simplified duplicate branches.
    Do not turn a conditional route into a guaranteed level milestone.
    """
    name = pokemon.get("Pokemon")
    gender = str(pokemon.get("Gender") or "").casefold()
    base, _ = _parts(name)
    pid = resolve_pokemon_id(name, gender=pokemon.get("Gender"),
                             nature=pokemon.get("Nature"), form=pokemon.get("Form"))
    if base in {"combee", "salandit"} and gender != "female":
        return []
    if base == "pancham":
        return []  # Dark-type party requirement is not tracked here.
    # The Galar forms evolve by item or special condition, not the
    # non-Galar form's level. Alolan Meowth instead needs friendship.
    if pid in {"darumaka-galar", "yamask-galar", "slowpoke-galar", "meowth-alola"}:
        return []
    # Galarian Mr. Mime's route is in Journey rather than the broad catalog.
    if pid == "mr-mime-galar":
        return [s.get("level") for s in journey_steps if s.get("method") == "level"]
    record = evolutions.get(name)
    if not isinstance(record, dict):
        record = next((r for label, r in evolutions.items()
                       if _parts(label)[0] == base), {})
    levels = []
    for branch in record.get("evolutions", []):
        conditions = branch.get("conditions", [])
        valid = True
        level = None
        for condition in conditions:
            kind = condition.get("type")
            if kind == "level":
                level = condition.get("level")
            elif kind == "gender":
                valid &= gender == str(condition.get("value") or "").casefold()
            elif kind == "form":
                form = str(condition.get("value") or "")
                valid &= pid == resolve_pokemon_id(f"{form} {base}")
            elif kind == "nature" and base == "toxel":
                pass
            elif kind == "condition" and base == "tyrogue":
                # Stats choose one of three guaranteed evolution branches.
                pass
            else:
                valid = False
        if valid and level is not None:
            levels.append(level)
    return levels


def _next_move(record, level, known):
    """Return the next level and all moves at that level; None if exhausted."""
    moves = record.get("moves")
    if not isinstance(moves, dict) or not moves:
        return None
    candidates = {}
    for name, methods in moves.items():
        if not isinstance(name, str) or name.casefold() in known or not isinstance(methods, list):
            continue
        for method in methods:
            if not isinstance(method, dict) or method.get("method") != "level":
                continue
            n = _level(method.get("level"))
            if n is None or n <= level or method.get("supported_for_validation") is not True:
                continue
            candidates.setdefault(n, set()).add(name)
    if not candidates:
        return None
    n = min(candidates)
    return n, tuple(sorted(candidates[n], key=str.casefold))


def next_milestone_text(pokemon, learnsets, evolution_levels, *, game):
    """Describe the earliest future event from this saved species/form.

    Don't reuse a crossed evolution threshold. The separate evolution guide
    still explains how to evolve even if the player declined or delayed it.
    """
    name = pokemon.get("Pokemon")
    level = _level(pokemon.get("Level"))
    if not name or level is None:
        return "Next Milestone: Unavailable"
    if level == 100:
        return "Next Milestone: None"

    sv = str(game).casefold() in {"scarlet", "violet", "scarlet/violet", "scarlet and violet"}
    identity = dict(gender=pokemon.get("Gender"), nature=pokemon.get("Nature"),
                    form=pokemon.get("Form"))
    if sv:
        ids = resolve_sv_candidates(name, **identity)
    else:
        pid = resolve_pokemon_id(name, game=game, **identity)
        ids = (pid,) if pid else ()
    if not ids:
        return "Next Milestone: Unavailable"
    records = [learnsets.get(pid) for pid in ids]
    if not all(isinstance(r, dict) and isinstance(r.get("moves"), dict) and r["moves"] for r in records):
        return "Next Milestone: Unavailable"

    known = {str(pokemon.get(f"Move{i}") or "").strip().casefold() for i in range(1, 5)}
    next_moves = [_next_move(record, level, known) for record in records]
    if any(event != next_moves[0] for event in next_moves):
        return "Next Milestone: Unavailable"  # ambiguous form, differing next moves
    move = next_moves[0]
    evo_levels = [_level(n) for n in evolution_levels]
    evo = None if str(pokemon.get("Held Item") or "").strip().casefold() == "everstone" else min(
        (n for n in evo_levels if n is not None and n > level), default=None)
    if evo is not None and (move is None or evo < move[0]):
        return "Next Milestone: Evolution"
    if move is None:
        return "Next Milestone: None"
    n, names = move
    event = f"Level {n} - Learns {', '.join(names)}"
    if evo == n:
        event += " + Evolution"
    return f"Next Milestone: {event}"
