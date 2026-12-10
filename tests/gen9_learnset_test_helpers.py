"""Shared assertions for imported Scarlet/Violet learnset acquisition policy."""

from pathlib import Path
import json

DATA = Path(__file__).resolve().parents[1] / 'data'


def assert_acquisition_policy(testcase, rows):
    for move, methods in rows.items():
        testcase.assertTrue(methods, move)
        for method in methods:
            kind = method['method']
            if kind == 'egg':
                testcase.assertEqual(method['availability'], 'excluded_egg_move', move)
                testcase.assertIs(method['supported_for_validation'], False, move)
                testcase.assertIs(method['supported_for_strategy'], False, move)
            elif kind == 'tm':
                number = int(method['item'][2:])
                expected = ('base_game' if number <= 171 else
                            'dlc_teal_mask' if number <= 201 else 'dlc_indigo_disk')
                testcase.assertEqual(method['availability'], expected, move)
                if number > 171:
                    testcase.assertIs(method['supported_for_strategy'], False, move)
                    testcase.assertIs(method['supported_for_validation'], False, move)


def assert_move_registry_or_blocked_dlc(testcase, rows, modeled_moves):
    """Unmodeled moves may only exist as disabled DLC acquisitions."""
    for move, methods in rows.items():
        if move in modeled_moves:
            continue
        testcase.assertTrue(methods, move)
        for record in methods:
            testcase.assertIn(record['availability'], ('dlc_teal_mask', 'dlc_indigo_disk'), move)
            testcase.assertIs(record['supported_for_strategy'], False, move)
            testcase.assertIs(record['supported_for_validation'], False, move)


def assert_level_zero_pending(testcase, methods):
    """Preserve PokéAPI level-zero data without asserting an unverified evolution semantic."""
    testcase.assertTrue(any(r.get('level') == 0 and r['method'] == 'level' for r in methods))


def assert_verification_accepted(testcase, tracker, key):
    testcase.assertIs(tracker[key]['ready_for_recommendations'], True, key)
    for flag in ('level_up_verified','evolution_verified','tm_verified','other_methods_verified'):
        testcase.assertIs(tracker[key][flag], True, (key, flag))
