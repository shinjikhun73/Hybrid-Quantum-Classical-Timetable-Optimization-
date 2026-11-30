from __future__ import annotations

from itertools import product
from time import perf_counter

from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import AlgorithmResult, Course, ProblemConfiguration, ScheduleAssignment, Timetable


def _allocate_rooms(configuration: ProblemConfiguration, choices: tuple[str, ...] | list[str]) -> list[ScheduleAssignment] | None:
    """Allocate one available room per course and slot via a small bipartite match.

    This deliberately mirrors the dashboard's model: rooms are a shared pool;
    a course only has a fixed room when ``classroom_id`` is explicitly provided.
    """
    assignments: list[ScheduleAssignment | None] = [None] * len(configuration.courses)
    by_slot: dict[str, list[tuple[int, Course]]] = {}
    for index, (course, slot_id) in enumerate(zip(configuration.courses, choices)):
        by_slot.setdefault(slot_id, []).append((index, course))

    for slot_id, courses in by_slot.items():
        used: set[str] = set()

        def assign(position: int) -> bool:
            if position == len(courses):
                return True
            index, course = courses[position]
            possible = [room for room in configuration.classrooms if (course.classroom_id is None or room.id == course.classroom_id) and (not room.available_slots or slot_id in room.available_slots) and room.id not in used]
            for room in possible:
                used.add(room.id)
                assignments[index] = ScheduleAssignment(courseId=course.id, lecturerId=course.lecturer_id, classroomId=room.id, slotId=slot_id)
                if assign(position + 1):
                    return True
                used.remove(room.id)
                assignments[index] = None
            return False

        if not assign(0):
            return None
    return [assignment for assignment in assignments if assignment is not None]


def brute_force(configuration: ProblemConfiguration) -> tuple[AlgorithmResult, list[Timetable]]:
    start = perf_counter()
    slot_ids = [slot.id for slot in configuration.time_slots]
    valid: list[Timetable] = []
    checked = 0
    for choices in product(slot_ids, repeat=len(configuration.courses)):
        checked += 1
        assignments = _allocate_rooms(configuration, choices)
        if assignments is None:
            continue
        timetable = validate(configuration, assignments, f"bf-{checked}")
        if timetable.valid:
            valid.append(timetable)
    result = AlgorithmResult(algorithm="brute-force", validSchedules=len(valid), executionMs=round((perf_counter() - start) * 1000, 3), effort=checked, effortUnit="candidate evaluations")
    return result, valid


def backtracking(configuration: ProblemConfiguration) -> tuple[AlgorithmResult, list[Timetable]]:
    start = perf_counter()
    slot_ids = [slot.id for slot in configuration.time_slots]
    valid: list[Timetable] = []
    nodes = 0

    def visit(index: int, assignments: list[ScheduleAssignment]) -> None:
        nonlocal nodes
        nodes += 1
        if index == len(configuration.courses):
            timetable = validate(configuration, assignments, f"bt-{len(valid) + 1}")
            if timetable.valid:
                valid.append(timetable)
            return
        for slot_id in slot_ids:
            candidate_slots = [assignment.slot_id for assignment in assignments] + [slot_id]
            candidate = _allocate_rooms(configuration, candidate_slots)
            if candidate is None:
                continue
            # Partial validation is valid because only conflicts involving assigned courses apply.
            partial = validate(configuration, candidate, "partial", require_complete=False)
            if not partial.conflicts:
                visit(index + 1, candidate)

    visit(0, [])
    result = AlgorithmResult(algorithm="backtracking", validSchedules=len(valid), executionMs=round((perf_counter() - start) * 1000, 3), effort=nodes, effortUnit="search nodes")
    return result, valid
