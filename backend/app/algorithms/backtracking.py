from __future__ import annotations

from time import perf_counter

from backend.app.engine.allocate import allocate_rooms
from backend.app.engine.encoder import encode
from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import AlgorithmResult, ProblemConfiguration, ScheduleAssignment, Timetable


def backtracking(configuration: ProblemConfiguration) -> tuple[AlgorithmResult, list[Timetable]]:
    # Assign course by course and stop on conflict
    start = perf_counter()
    slot_ids = [slot.id for slot in configuration.time_slots]
    valid: list[Timetable] = []
    nodes = 0
    first_valid_at: int | None = None

    def visit(index: int, assignments: list[ScheduleAssignment]) -> None:
        nonlocal nodes, first_valid_at
        nodes += 1
        if index == len(configuration.courses):
            timetable = validate(configuration, assignments, f"bt-{len(valid) + 1}")
            if timetable.valid:
                timetable.bitstring = encode(configuration, [a.slot_id for a in assignments])
                valid.append(timetable)
                if first_valid_at is None:
                    first_valid_at = nodes
            return
        for slot_id in slot_ids:
            candidate_slots = [assignment.slot_id for assignment in assignments] + [slot_id]
            candidate = allocate_rooms(configuration, candidate_slots)
            if candidate is None:
                continue
            # Partial validation is valid because only conflicts involving assigned courses apply.
            partial = validate(configuration, candidate, "partial", require_complete=False)
            if not partial.conflicts:
                visit(index + 1, candidate)

    visit(0, [])
    result = AlgorithmResult(algorithm="backtracking", validSchedules=len(valid), executionMs=round((perf_counter() - start) * 1000, 3), effort=nodes, effortUnit="search nodes", firstValidEffort=first_valid_at)
    return result, valid