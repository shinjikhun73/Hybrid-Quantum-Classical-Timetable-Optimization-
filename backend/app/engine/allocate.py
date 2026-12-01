from __future__ import annotations

from backend.app.engine.encoder import decode
from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import Course, ProblemConfiguration, ScheduleAssignment


def allocate_rooms(configuration: ProblemConfiguration, choices: tuple[str, ...] | list[str]) -> list[ScheduleAssignment] | None:
    # Allocate one available room per course and slot via a small bipartite match.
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


def is_valid_bitstring(configuration: ProblemConfiguration, bitstring: str) -> bool:
    # The classical truth table for the Grover oracle valid or not.
    choices = decode(configuration, bitstring)
    if choices is None:
        return False
    assignments = allocate_rooms(configuration, choices)
    return assignments is not None and validate(configuration, assignments).valid