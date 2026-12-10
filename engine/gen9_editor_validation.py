"""SV editor verification: known move names and nonblocking learnability."""

MOVE_FIELDS = tuple(f'Move{i}' for i in range(1, 5))


def identity(record):
    return tuple(str(record.get(k) or '').strip().casefold()
                 for k in ('Pokemon', 'Gender', 'Nature'))


def matching_learnsets(record, catalog):
    name, gender, _ = identity(record)
    # Only game-appropriate original-form aliases; never fall back to Galar.
    aliases = {'wooper': 'paldean wooper', 'kantonian meowth': 'meowth',
               'kantonian persian': 'persian', 'kantonian slowpoke': 'slowpoke',
               'kantonian slowbro': 'slowbro', 'johtonian slowking': 'slowking',
               'palafin': 'palafin (zero form)', 'gimmighoul': 'gimmighoul (chest form)',
               'toxtricity': 'toxtricity (amped form)' }
    if name == 'indeedee':
        names = {'indeedee male', 'indeedee female'}
    elif name == 'toxtricity':
        # Nature can be changed by mints and does not prove a form. Do not
        # certify a move unless both forms can learn it when unspecified.
        names = {'toxtricity (amped form)', 'toxtricity (low key form)'}
    else:
        names = {aliases.get(name, name)}
    matches = [v for v in catalog.values() if v['name'].casefold() in names
               and (not v.get('gender') or not gender or v['gender'].casefold() == gender)]
    # No optimistic union across ambiguous forms.
    return matches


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
