from __future__ import annotations

from backend.app.schemas.scheduling import ProblemConfiguration, ScheduleAssignment, Timetable


def validate(
    configuration: ProblemConfiguration,
    assignments: list[ScheduleAssignment],
    timetable_id: str = "validation",
    require_complete: bool = True,
) -> Timetable:
    """Validate a timetable once, identically, for every solver and API request."""
    enabled = {rule.id for rule in configuration.constraints if rule.enabled}
    courses = {course.id: course for course in configuration.courses}
    lecturers = {lecturer.id: lecturer for lecturer in configuration.lecturers}
    classrooms = {room.id: room for room in configuration.classrooms}
    slots = {slot.id for slot in configuration.time_slots}
    conflicts: list[str] = []
    conflict_courses: set[str] = set()
    by_course: dict[str, ScheduleAssignment] = {}

    for assignment in assignments:
        if assignment.course_id not in courses:
            conflicts.append(f"Unknown course: {assignment.course_id}")
            continue
        if assignment.course_id in by_course:
            conflicts.append(f"Course {assignment.course_id} has more than one assignment")
            conflict_courses.add(assignment.course_id)
            continue
        by_course[assignment.course_id] = assignment

    if require_complete and "one_slot_per_course" in enabled:
        for course_id in courses:
            if course_id not in by_course:
                conflicts.append(f"Course {course_id} has no assignment")
                conflict_courses.add(course_id)

    lecturer_slots: dict[tuple[str, str], str] = {}
    room_slots: dict[tuple[str, str], str] = {}
    for course_id, assignment in by_course.items():
        course = courses[course_id]
        lecturer_id = assignment.lecturer_id or course.lecturer_id
        room_id = assignment.classroom_id or course.classroom_id
        if assignment.slot_id not in slots:
            conflicts.append(f"Course {course_id} uses an unknown time slot")
            conflict_courses.add(course_id)
            continue
        if lecturer_id not in lecturers:
            conflicts.append(f"Course {course_id} uses an unknown lecturer")
            conflict_courses.add(course_id)
            continue
        if room_id not in classrooms:
            conflicts.append(f"Course {course_id} uses an unknown classroom")
            conflict_courses.add(course_id)
            continue
        lecturer = lecturers[lecturer_id]
        if "lecturer_availability" in enabled and lecturer.available_slots and assignment.slot_id not in lecturer.available_slots:
            conflicts.append(f"Lecturer {lecturer_id} is unavailable in slot {assignment.slot_id}")
            conflict_courses.add(course_id)
        if "lecturer_availability" in enabled and course.available_slots and assignment.slot_id not in course.available_slots:
            conflicts.append(f"Course {course_id} is unavailable in slot {assignment.slot_id}")
            conflict_courses.add(course_id)
        lecturer_key = (lecturer_id, assignment.slot_id)
        if "lecturer_conflict" in enabled and lecturer_key in lecturer_slots:
            conflicts.append(f"Lecturer {lecturer_id} is double-booked in slot {assignment.slot_id}")
            conflict_courses.update((course_id, lecturer_slots[lecturer_key]))
        lecturer_slots[lecturer_key] = course_id
        room_key = (room_id, assignment.slot_id)
        if "classroom_conflict" in enabled and classrooms[room_id].available_slots and assignment.slot_id not in classrooms[room_id].available_slots:
            conflicts.append(f"Classroom {room_id} is unavailable in slot {assignment.slot_id}")
            conflict_courses.add(course_id)
        if "classroom_conflict" in enabled and room_key in room_slots:
            conflicts.append(f"Classroom {room_id} is double-booked in slot {assignment.slot_id}")
            conflict_courses.update((course_id, room_slots[room_key]))
        room_slots[room_key] = course_id

    if "student_conflict" in enabled:
        for group in configuration.student_groups:
            seen: dict[str, str] = {}
            for course_id in group.course_ids:
                assignment = by_course.get(course_id)
                if assignment is None:
                    continue
                other = seen.get(assignment.slot_id)
                if other is not None:
                    conflicts.append(f"Courses {other} and {course_id} share students ({group.id}) but are both in slot {assignment.slot_id}")
                    conflict_courses.update((course_id, other))
                else:
                    seen[assignment.slot_id] = course_id

    return Timetable(id=timetable_id, assignments=assignments, valid=not conflicts, conflicts=conflicts, conflict_courses=sorted(conflict_courses))
