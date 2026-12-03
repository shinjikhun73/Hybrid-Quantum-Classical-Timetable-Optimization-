"""Step 5 - Validate: refuse to publish data the solvers cannot trust.

  V1 schema          the problem loads into the API's ProblemConfiguration model
  V2 references      every course points to an existing lecturer, room and slot
  V3 availability    every course has a slot where it, its lecturer and its room are all free
  V4 qubit budget    classes x ceil(log2(slots)) fits the Grover simulator
  V5 ground truth    where Purdue really placed these classes breaks none of our constraints
                     (if it did, a cleaning or transform rule would be wrong)
  V6 feasibility     the classical backtracking solver finds at least one valid timetable
  V7 binding         for each of the 5 hard constraints: how many restrictions it adds, and whether
                     switching it off lets more timetables through (= the constraint really binds)

Any failed V1-V6 check raises an error, so a broken dataset never reaches the API.
V7 is a report, not a check: a constraint that cannot bind on the real data is stated plainly.
"""
from __future__ import annotations

from itertools import combinations

from backend.app.algorithms.backtracking import backtracking
from backend.app.database.data.unitime_loader import to_configuration
from backend.app.database.pipeline.common import StepLog
from backend.app.database.pipeline.config import MAX_GROVER_QUBITS
from backend.app.database.pipeline.step4_transform import qubits_for
from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import ProblemConfiguration, ScheduleAssignment


class ValidationError(Exception):
    pass


def check(log: StepLog, name: str, ok: bool, detail: str) -> None:
    log.note(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    if not ok:
        raise ValidationError(f"{name}: {detail}")


def run(log: StepLog, data: dict) -> dict:
    config = to_configuration(data)
    check(log, "V1 schema", True, "loads into ProblemConfiguration")

    lecturers = {l.id: l for l in config.lecturers}
    rooms = {r.id: r for r in config.classrooms}
    slots = {s.id for s in config.time_slots}
    bad = [c.id for c in config.courses
           if c.lecturer_id not in lecturers or c.classroom_id not in rooms or not set(c.available_slots) <= slots]
    check(log, "V2 references", not bad, f"broken references in {bad}" if bad else "all lecturer, room and slot ids exist")

    dead = [c.id for c in config.courses
            if not set(c.available_slots) & set(lecturers[c.lecturer_id].available_slots) & set(rooms[c.classroom_id].available_slots)]
    check(log, "V3 availability", not dead,
          f"no usable slot for {dead}" if dead else "every course has at least one usable slot")

    qubits = qubits_for(len(config.courses), len(config.time_slots))
    check(log, "V4 qubit budget", qubits <= MAX_GROVER_QUBITS, f"{qubits} qubits (limit {MAX_GROVER_QUBITS})")

    courses = {c.id: c for c in config.courses}
    placed = [ScheduleAssignment(course_id=cid, slot_id=str(slot), lecturer_id=courses[cid].lecturer_id,
                                 classroom_id=courses[cid].classroom_id)
              for cid, slot in data["reference_solution"].items() if slot is not None]
    real = validate(config, placed, require_complete=False)
    check(log, "V5 ground truth", real.valid,
          f"Purdue's real placement of {len(placed)}/{len(config.courses)} classes in this window satisfies every constraint"
          if real.valid else "; ".join(real.conflicts))

    result, _ = backtracking(config)
    check(log, "V6 feasibility", result.valid_schedules > 0,
          f"backtracking finds {result.valid_schedules} valid timetables out of {len(config.time_slots) ** len(config.courses):,}")

    rows = constraint_binding(config, result.valid_schedules)
    log.table("V7 constraint binding (each constraint switched off on its own)",
              ["Constraint", "Restrictions in the data", "Valid timetables without it", "Binds?"], rows)
    for name, _, _, binds in rows:
        if binds == "no":
            log.note(f"Limitation: {name.lower()} does not bind on this real instance "
                     "(switching it off changes no valid timetable).")
    log.note("Limitation: each class's room is fixed to the room Purdue really used, so the room preference "
             "is a constant per class; it is kept in the data and the cost but cannot change which timetable is best.")
    log.note("Limitation: a slot is one time point; a class can only use slots that one of its real meeting "
             "patterns covers. SPREAD constraints (balancing sections over the week) are not modelled.")
    return {"qubits": qubits, "valid_schedules": result.valid_schedules, "reference_placed": len(placed),
            "binding": {name: binds == "yes" for name, _, _, binds in rows}}


def count_valid(config: ProblemConfiguration) -> int:
    return backtracking(config)[0].valid_schedules


def constraint_binding(config: ProblemConfiguration, valid: int) -> list[list]:
    """Switch each hard constraint off on a copy of the problem and count the valid timetables again.
    The validator stays the only place where the rules are written down."""
    all_slots = [slot.id for slot in config.time_slots]
    courses = config.courses
    lecturer_slots = {l.id: set(l.available_slots) for l in config.lecturers}
    rows = []

    def row(name: str, restrictions: int, relaxed: ProblemConfiguration) -> None:
        without = count_valid(relaxed)
        rows.append([name, restrictions, without, "yes" if without > valid else "no"])

    same_lecturer = sum(1 for a, b in combinations(courses, 2) if a.lecturer_id == b.lecturer_id)
    relaxed = config.model_copy(deep=True)
    for rule in relaxed.constraints:
        rule.enabled = rule.enabled and rule.id != "lecturer_conflict"
    row("Lecturer conflict", same_lecturer, relaxed)

    # Room conflict without room availability: give every course its own copy of its room.
    same_room = sum(1 for a, b in combinations(courses, 2) if a.classroom_id == b.classroom_id)
    relaxed = config.model_copy(deep=True)
    rooms = {room.id: room for room in relaxed.classrooms}
    relaxed.classrooms = []
    for course in relaxed.courses:
        own = rooms[course.classroom_id].model_copy(update={"id": f"{course.classroom_id}-{course.id}"})
        relaxed.classrooms.append(own)
        course.classroom_id = own.id
    row("Room conflict", same_room, relaxed)

    student_pairs = sum(len(group.course_ids) * (len(group.course_ids) - 1) // 2 for group in config.student_groups)
    relaxed = config.model_copy(deep=True)
    for rule in relaxed.constraints:
        rule.enabled = rule.enabled and rule.id != "student_conflict"
    row("Student-group conflict", student_pairs, relaxed)

    unavailable = sum(1 for c in courses for slot in all_slots
                      if slot not in c.available_slots or slot not in lecturer_slots[c.lecturer_id])
    relaxed = config.model_copy(deep=True)
    for item in (*relaxed.courses, *relaxed.lecturers):
        item.available_slots = list(all_slots)
    row("Lecturer/course availability", unavailable, relaxed)

    blocked = sum(1 for room in config.classrooms for slot in all_slots if slot not in room.available_slots)
    relaxed = config.model_copy(deep=True)
    for room in relaxed.classrooms:
        room.available_slots = list(all_slots)
    row("Room availability", blocked, relaxed)
    return rows
