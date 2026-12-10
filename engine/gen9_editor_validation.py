"""SV editor verification: known move names and nonblocking learnability."""

MOVE_FIELDS = tuple(f'Move{i}' for i in range(1, 5))


def identity(record):
    return tuple(str(record.get(k) or '').strip().casefold()
                 for k in ('Pokemon', 'Gender', 'Nature'))


def matching_learnsets(record, catalog):
    from engine.gen9_identity import resolve_sv_candidates
    keys = resolve_sv_candidates(record.get('Pokemon'), gender=record.get('Gender'),
                                 nature=record.get('Nature'), form=record.get('Form'))
    # Missing candidate references are unknown, not permission to certify.
    return [catalog[k] for k in keys] if keys and all(k in catalog for k in keys) else []


def move_verified(record, move, catalog):
    matches = matching_learnsets(record, catalog)
    return bool(matches) and all(any(m.get('supported_for_validation') is True
                                    for m in entry['moves'].get(move, []))
                                 for entry in matches)


def unverified_changes(party, saved_party, saved_box, catalog):
    saved = {r['MemberID']: r for r in saved_party + saved_box if r.get('MemberID')}
    result = []
    for i, record in enumerate(party):
        previous = saved.get(record.get('MemberID'), {})
        for field in MOVE_FIELDS:
            move = record.get(field)
            if not move or (identity(record) == identity(previous) and move == previous.get(field)):
                continue
            if not move_verified(record, move, catalog):
                result.append((i, record.get('Pokemon') or f'Team Slot {i+1}', move))
    return result
