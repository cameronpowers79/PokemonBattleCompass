"""Headless checks of the actual shared confirmation handlers and saved identity."""
import importlib.util
import sys
from copy import deepcopy
from types import ModuleType
from unittest.mock import patch

from engine.party_box_identity import saved_member_location

# The confirmation methods mutate lists and invoke a view hook; no Flet
# widgets are constructed in these tests. Permit data-only CI without Flet.
if importlib.util.find_spec('flet') is None:
    with patch.dict(sys.modules, {'flet': ModuleType('flet')}):
        from ui.components.party_box_actions import PartyBoxActions
else:
    from ui.components.party_box_actions import PartyBoxActions


def member(i):
    return {'Pokemon': 'Goodra', 'MemberID': f'pkm_{i}', 'Level': 20+i,
            'TeraType': 'Fire', '_gen9_stat_history': [{'Level': 20+i}]}


class Page:
    def __init__(self): self.closed = self.updated = 0
    def pop_dialog(self): self.closed += 1
    def update(self): self.updated += 1


class Harness(PartyBoxActions):
    def __init__(self, n=3):
        self.saved_party = [member(i) for i in range(n)]
        self.saved_box = [member(10), member(11)]
        self.working_team = deepcopy(self.saved_party)
        self.working_box = deepcopy(self.saved_box)
        self.page = Page()
        self.selected_index = 0  # Details selection must be irrelevant.
        self.party_management_selected_index = None
        self.pending_party_action = None
        self.pending_box_index = None
        self.pending_swap_party_index = None
        self.refreshes = 0
    def _refresh_after_box_action(self): self.refreshes += 1


def test_box_uses_explicit_party_choice_and_preserves_full_record():
    view = Harness()
    expected = deepcopy(view.working_team[2])
    view.party_management_selected_index = 2
    view.pending_party_action = 'box'
    view._confirm_remove_pokemon(None)
    assert view.working_box[-1] == expected
    assert [x['MemberID'] for x in view.working_team] == ['pkm_0', 'pkm_1']
    assert len(view.saved_party) == 3 and len(view.saved_box) == 2
    assert view.refreshes == 1
    assert saved_member_location(expected, view.saved_party, view.saved_box) == ('party', 2)


def test_last_party_member_cannot_be_boxed_or_released():
    for action in ('box', 'release'):
        view = Harness(1)
        view.party_management_selected_index = 0
        view.pending_party_action = action
        view._confirm_remove_pokemon(None)
        assert view.working_team == view.saved_party
        assert view.working_box == view.saved_box
        assert view.refreshes == 0


def test_retrieve_open_slot_and_guard_full_party():
    view = Harness(5)
    view.pending_box_index = 1
    view._confirm_move_to_open_slot(None)
    assert len(view.working_team) == 6
    assert view.working_team[-1] == view.saved_box[1]
    assert view.working_box == view.saved_box[:1]
    view.pending_box_index = 0
    view._confirm_move_to_open_slot(None)
    assert len(view.working_team) == 6 and len(view.working_box) == 1


def test_full_party_swap_preserves_record_identity_and_position():
    view = Harness(6)
    view.pending_box_index = 1
    view.pending_swap_party_index = 3
    view._confirm_box_party_swap(None)
    assert view.working_team[3] == view.saved_box[1]
    assert view.working_box[1] == view.saved_party[3]
    assert len(view.working_team) == 6 and len(view.working_box) == 2
    assert view.saved_party[3]['MemberID'] == 'pkm_3'


def test_release_and_cancel_are_draft_only():
    view = Harness()
    view.pending_box_index = 0
    view._cancel_box_action()
    assert view.working_box == view.saved_box
    view.pending_box_index = 1
    view._confirm_release_boxed(None)
    assert view.working_box == view.saved_box[:1]
    view.party_management_selected_index = 1
    view.pending_party_action = 'release'
    view._confirm_remove_pokemon(None)
    assert view.working_team == [view.saved_party[0], view.saved_party[2]]
    # Discard is a deep copy from saved state in both views.
    view.working_team, view.working_box = deepcopy(view.saved_party), deepcopy(view.saved_box)
    assert len(view.working_team) == 3 and len(view.working_box) == 2


def test_tile_identity_does_not_use_species_or_mutable_index():
    view = Harness()
    assert saved_member_location(view.saved_box[1], view.saved_party, view.saved_box) == ('box', 1)
    assert saved_member_location(member(99), view.saved_party, view.saved_box) is None
    assert saved_member_location({'Pokemon': 'Goodra'}, view.saved_party, view.saved_box) is None
    assert saved_member_location(view.saved_box[0], view.saved_party, view.saved_box + [view.saved_box[0]]) is None
