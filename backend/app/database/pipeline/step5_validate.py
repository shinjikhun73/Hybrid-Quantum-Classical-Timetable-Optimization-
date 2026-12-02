"""Step 5 - Validate: refuse to publish data the solvers cannot trust.

  V1 schema          the problem loads into the API's ProblemConfiguration model
  V2 references      every course points to an existing lecturer, room and slot
  V3 availability    every course has a slot where it, its lecturer and its room are all free
  V4 qubit budget    classes x ceil(log2(slots)) fits the Grover simulator
  V5 ground truth    where Purdue really placed these classes breaks none of our constraints
                     (if it did, a cleaning or transform rule would be wrong)
  V6 feasibility     the classical backtracking solver finds at least one valid timetable

Any failed check raises an error, so a broken dataset never reaches the API.
"""
from __future__ import annotations

from backend.app.algorithms.backtracking import backtracking
from backend.app.database.data.unitime_loader import to_configuration
from backend.app.database.pipeline.common import StepLog
from backend.app.database.pipeline.config import MAX_GROVER_QUBITS
from backend.app.database.pipeline.step4_transform import qubits_for
from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import ScheduleAssignment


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
    return {"qubits": qubits, "valid_schedules": result.valid_schedules, "reference_placed": len(placed)}
