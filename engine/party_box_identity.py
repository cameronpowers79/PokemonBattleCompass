"""Resolve a working tile to its saved member, never by a mutable slot index."""

def saved_member_location(member, party, box):
    member_id = member.get('MemberID')
    if not member_id:
        return None
    matches = [(source, index) for source, rows in (('party', party), ('box', box))
               for index, row in enumerate(rows) if row.get('MemberID') == member_id]
    return matches[0] if len(matches) == 1 else None


def reordered_party(records, order):
    """Return the original records in a validated slot permutation."""
    if len(order) != len(records) or sorted(order) != list(range(len(records))):
        raise ValueError('Party order must include each active slot exactly once.')
    return [records[i] for i in order]
