"""Run from the repo root:  python -m pytest backend/tests -v

The expected numbers below are for the seed-42 dataset (4 courses, 4 slots).
If you regenerate the seed with different settings, update EXPECTED_M.
"""
from math import asin, pi, sin, sqrt

import pytest

from backend.app.algorithms.backtracking import backtracking
from backend.app.algorithms.bruteforce import brute_force, marked_states
from backend.app.engine.allocate import is_valid_bitstring
from backend.app.database.data.seed_loader import load_configuration
from backend.app.engine.encoder import decode, encode

EXPECTED_M = 24  # hand count: C1 in {slot 2, 3} x (C3, C4) ordered x C2 two free slots


@pytest.fixture(scope="module")
def config():
    return load_configuration()


def test_seed_loads_into_schema(config):
    assert len(config.courses) == 4
    assert [s.id for s in config.time_slots] == ["0", "1", "2", "3"]
    assert all(rule.enabled for rule in config.constraints)


def test_encoding_matches_slide_example(config):
    assert decode(config, "00100111") == ["0", "2", "1", "3"]
    assert encode(config, ["0", "2", "1", "3"]) == "00100111"


def test_encode_decode_roundtrip_all_256(config):
    for n in range(256):
        bits = format(n, "08b")
        assert encode(config, decode(config, bits)) == bits


def test_brute_force_checks_whole_space(config):
    result, valid = brute_force(config)
    assert result.effort == 256
    assert result.valid_schedules == EXPECTED_M == len(valid)


def test_backtracking_matches_brute_force(config):
    _, bf = brute_force(config)
    _, bt = backtracking(config)
    assert {t.bitstring for t in bf} == {t.bitstring for t in bt}


def test_backtracking_prunes(config):
    bf_result, _ = brute_force(config)
    bt_result, _ = backtracking(config)
    assert bt_result.effort < bf_result.effort


def test_every_bitstring_agrees_with_marked_set(config):
    marked = marked_states(config)
    for n in range(256):
        bits = format(n, "08b")
        assert is_valid_bitstring(config, bits) == (bits in marked)


def test_valid_schedules_respect_hard_rules(config):
    _, valid = brute_force(config)
    for t in valid:
        slot = {a.course_id: a.slot_id for a in t.assignments}
        assert len({slot["C2"], slot["C3"], slot["C4"]}) == 3
        assert len({slot["C1"], slot["C3"], slot["C4"]}) == 3
        assert slot["C1"] in {"1", "2"}


def test_grover_iterations_for_this_dataset():
    n, m = 256, EXPECTED_M
    theta = asin(sqrt(m / n))
    r = round(pi / (4 * theta) - 0.5)
    assert r == 2
    assert sin((2 * r + 1) * theta) ** 2 > 0.99