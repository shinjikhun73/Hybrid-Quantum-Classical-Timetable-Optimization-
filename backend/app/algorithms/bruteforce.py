from __future__ import annotations

from itertools import product
from time import perf_counter

from backend.app.engine.allocate import allocate_rooms
from backend.app.engine.encoder import encode
from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import AlgorithmResult, ProblemConfiguration, Timetable


def brute_force(configuration: ProblemConfiguration) -> tuple[AlgorithmResult, list[Timetable]]:
    # Check every candidate in bitstring order
    start = perf_counter()
    slot_ids = [slot.id for slot in configuration.time_slots]
    valid: list[Timetable] = []
    checked = 0
    first_valid_at: int | None = None
    for choices in product(slot_ids, repeat=len(configuration.courses)):
        checked += 1
        assignments = allocate_rooms(configuration, choices)
        if assignments is None:
            continue
        timetable = validate(configuration, assignments, f"bf-{checked}")
        if timetable.valid:
            timetable.bitstring = encode(configuration, choices)
            valid.append(timetable)
            if first_valid_at is None:
                first_valid_at = checked
    result = AlgorithmResult(algorithm="brute-force", validSchedules=len(valid), executionMs=round((perf_counter() - start) * 1000, 3), effort=checked, effortUnit="candidate evaluations", firstValidEffort=first_valid_at)
    return result, valid


def marked_states(configuration: ProblemConfiguration) -> set[str]:
    # Every valid bitstring, len() of this is M for the Grover iteration
    _, valid = brute_force(configuration)
    return {timetable.bitstring for timetable in valid if timetable.bitstring}