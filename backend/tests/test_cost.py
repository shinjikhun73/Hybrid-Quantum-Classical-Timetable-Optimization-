"""Tests for the shared cost function, brute force, branch-and-bound and the classical size limit."""
from __future__ import annotations

from itertools import product

import pytest
from fastapi.testclient import TestClient

from backend.app.algorithms.branch_and_bound import branch_and_bound
from backend.app.algorithms.bruteforce import brute_force, exact_optimum
from backend.app.engine.cost import (
    HARD_KINDS,
    SOFT_KIND,
    bitstring_from_slots,
    build_cost_model,
    cost_breakdown,
    cost_of_bitstring,
    cost_term_by_term,
    evaluate_cost,
    preference_level,
    slots_from_bitstring,
    to_timetable,
)
from backend.app.engine.limits import SearchSpaceTooLarge, check_classical_search_space, scientific
from backend.app.main import create_app
from backend.app.schemas.scheduling import Course, TimeSlot
from backend.app.services.configuration import load_configuration

DATASETS = ["seed", "unitime-small", "unitime-loose", "unitime"]
SMALL_DATASETS = ["seed", "unitime-small", "unitime-loose"]


def all_slot_choices(model):
    """Every bit pattern of the data register, as slot codes per course."""
    return product(range(model.num_codes), repeat=model.num_courses)


@pytest.mark.parametrize("dataset", DATASETS)
def test_cost_below_penalty_exactly_when_the_validator_accepts(dataset):
    """valid <=> cost < P, for EVERY timetable: the cost function and the validator agree."""
    configuration = load_configuration(dataset)
    model = build_cost_model(configuration)
    for slots in all_slot_choices(model):
        timetable = to_timetable(configuration, model, slots, "check")
        validator_says_valid = timetable is not None and timetable.valid
        assert validator_says_valid == (evaluate_cost(model, slots) < model.penalty), slots


@pytest.mark.parametrize("dataset", SMALL_DATASETS)
def test_fast_cost_equals_the_term_by_term_definition(dataset):
    model = build_cost_model(load_configuration(dataset))
    for slots in all_slot_choices(model):
        assert evaluate_cost(model, slots) == cost_term_by_term(model, slots)
        assert sum(cost_breakdown(model, slots).values()) == evaluate_cost(model, slots)


@pytest.mark.parametrize("dataset", DATASETS)
def test_penalty_beats_every_soft_cost_and_weights_are_small_integers(dataset):
    model = build_cost_model(load_configuration(dataset))
    soft = [t for t in model.terms if t.kind == SOFT_KIND]
    hard = [t for t in model.terms if t.kind != SOFT_KIND]
    assert all(t.kind in HARD_KINDS and t.weight == model.penalty for t in hard)
    assert all(isinstance(t.weight, int) and 0 < t.weight < model.penalty for t in soft)
    worst_soft_total = sum(max(row) for row in _soft_table(model))
    assert model.penalty > worst_soft_total


def _soft_table(model):
    table = [[0] * model.num_codes for _ in range(model.num_courses)]
    for term in model.terms:
        if term.kind == SOFT_KIND:
            (i, s), = term.conditions
            table[i][s] += term.weight
    return table


@pytest.mark.parametrize("dataset", DATASETS)
def test_max_cost_is_an_upper_bound(dataset):
    """The bound sizes the oracle's cost register, so it must never be exceeded."""
    model = build_cost_model(load_configuration(dataset))
    assert max(evaluate_cost(model, slots) for slots in all_slot_choices(model)) <= model.max_cost


def test_real_instances_have_hard_terms_for_four_constraints_and_soft_preferences():
    model = build_cost_model(load_configuration("unitime"))
    kinds = {t.kind for t in model.terms}
    assert {"lecturer_conflict", "room_conflict", "student_conflict", "availability", SOFT_KIND} <= kinds
    assert all(len(t.conditions) in (1, 2) for t in model.terms)


def test_preference_levels_keep_order_and_sign():
    assert [preference_level(p) for p in (-16, -4, -1, 0, 1, 2, 4, 16, 32, 64)] == [-3, -2, -1, 0, 1, 1, 2, 3, 3, 4]


def test_unused_bit_patterns_cost_the_penalty():
    """With 3 slots, code 3 ('11') is not a real slot and must never look valid."""
    configuration = load_configuration("seed")
    configuration.time_slots = configuration.time_slots[:3]
    model = build_cost_model(configuration)
    assert model.num_codes == 4 and model.num_slots == 3
    assert evaluate_cost(model, [3] + [0] * (model.num_courses - 1)) >= model.penalty
    assert {t.conditions[0][1] for t in model.terms if t.kind == "unused_encoding"} == {3}


def test_bitstring_round_trip_matches_the_encoder_convention():
    model = build_cost_model(load_configuration("seed"))
    assert slots_from_bitstring(model, "00100111") == [0, 2, 1, 3]
    assert bitstring_from_slots(model, [0, 2, 1, 3]) == "00100111"
    assert cost_of_bitstring(model, "00100111") == evaluate_cost(model, [0, 2, 1, 3])


def test_cost_model_requires_a_fixed_room():
    configuration = load_configuration("seed")
    configuration.courses[0].classroom_id = None
    with pytest.raises(ValueError, match="fixed room"):
        build_cost_model(configuration)


@pytest.mark.parametrize("dataset", DATASETS)
def test_brute_force_returns_the_exact_minimum(dataset):
    configuration = load_configuration(dataset)
    result, valid = brute_force(configuration)
    model = build_cost_model(configuration)
    real_slots = list(product(range(model.num_slots), repeat=model.num_courses))
    assert result.best_cost == min(evaluate_cost(model, s) for s in real_slots)
    assert result.optimal and result.effort == len(real_slots)
    assert cost_of_bitstring(model, result.best_bitstring) == result.best_cost
    assert result.valid_schedules == len(valid) and all(t.valid for t in valid)


@pytest.mark.parametrize("dataset", DATASETS)
def test_branch_and_bound_finds_the_same_minimum_with_fewer_nodes(dataset):
    configuration = load_configuration(dataset)
    optimum = exact_optimum(configuration)
    result, timetables = branch_and_bound(configuration)
    assert result.best_cost == optimum.best_cost and result.optimal
    assert tuple(slots_from_bitstring(optimum.model, result.best_bitstring)) in optimum.best_slots
    assert result.effort < optimum.evaluations
    assert len(timetables) == 1 and timetables[0].valid


def test_branch_and_bound_prunes_hard_on_the_main_instance():
    result, _ = branch_and_bound(load_configuration("unitime"))
    assert result.effort < 4 ** 8 // 50  # far fewer nodes than the 65,536 timetables


def test_branch_and_bound_reports_no_valid_timetable_when_none_exists():
    configuration = load_configuration("seed")
    for course in configuration.courses:
        course.lecturer_id = configuration.courses[0].lecturer_id  # 4 courses, 1 lecturer...
    configuration.time_slots = configuration.time_slots[:3]          # ...but only 3 slots
    result, timetables = branch_and_bound(configuration)
    assert result.best_cost >= result.penalty and result.valid_schedules == 0 and timetables == []
    assert result.best_cost == exact_optimum(configuration).best_cost


def big_configuration(courses: int):
    """The seed problem with extra copies of its courses (only to test the size limit)."""
    configuration = load_configuration("seed")
    original = configuration.courses
    configuration.courses = [Course(**{**original[n % len(original)].model_dump(), "id": f"X{n}"})
                             for n in range(courses)]
    return configuration


def test_search_space_message_matches_the_agreed_format():
    configuration = big_configuration(20)
    with pytest.raises(SearchSpaceTooLarge) as error:
        check_classical_search_space(configuration)
    assert str(error.value) == ("Search space 4^20 = 1.1e12 exceeds the classical limit 2^20 (1,048,576). "
                                "Reduce courses or slots.")
    assert check_classical_search_space(big_configuration(10)) == 4 ** 10  # exactly 2^20 is allowed
    assert scientific(999_999) == "1.0e6"


@pytest.mark.parametrize("route", ["/api/algorithms/brute-force", "/api/algorithms/branch-and-bound",
                                   "/api/algorithms/backtracking", "/api/experiments/compare"])
def test_classical_endpoints_reject_too_large_problems_with_422(route):
    client = TestClient(create_app("seed"))
    configuration = big_configuration(11).model_dump(by_alias=True)
    response = client.post(route, json={"configuration": configuration})
    assert response.status_code == 422
    assert "exceeds the classical limit 2^20" in response.json()["detail"]


def test_branch_and_bound_endpoint_returns_the_optimum():
    client = TestClient(create_app())
    configuration = client.get("/api/configuration").json()
    body = client.post("/api/algorithms/branch-and-bound", json={"configuration": configuration}).json()
    brute = client.post("/api/algorithms/brute-force", json={"configuration": configuration}).json()
    assert body["result"]["algorithm"] == "branch-and-bound"
    assert body["result"]["bestCost"] == brute["result"]["bestCost"] and body["result"]["optimal"]
    assert body["result"]["effort"] < brute["result"]["effort"]


def test_time_slot_ids_not_starting_at_zero_still_work():
    """Slot ids are labels; the cost model always uses the slot's position."""
    configuration = load_configuration("seed")
    configuration.time_slots = [TimeSlot(id=f"S{k}", label=s.label) for k, s in enumerate(configuration.time_slots)]
    mapping = {f"{k}": f"S{k}" for k in range(4)}
    for item in (*configuration.courses, *configuration.lecturers, *configuration.classrooms):
        item.available_slots = [mapping.get(s, s) for s in item.available_slots]
    result, valid = brute_force(configuration)
    assert result.valid_schedules == len(valid) == brute_force(load_configuration("seed"))[0].valid_schedules
