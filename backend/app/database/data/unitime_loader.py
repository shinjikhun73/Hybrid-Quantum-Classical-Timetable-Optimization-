"""Load the cleaned real UniTime subproblem as a ProblemConfiguration.

The file is produced by the data pipeline (raw -> extract -> clean -> transform -> validate):
    python -m backend.app.database.pipeline
Compared with seed_loader.py it also keeps each class's real allowed time options, each room's
availability and the real time and room preferences from the UniTime data.
"""
from __future__ import annotations

import json
from pathlib import Path

from backend.app.schemas.scheduling import (
    Classroom,
    Course,
    Lecturer,
    ProblemConfiguration,
    SchedulingConstraint,
    StudentGroup,
    TimeSlot,
)

from backend.app.database.pipeline.config import LOOSE, MAIN, SMALL

UNITIME_FILE = MAIN.processed_file         # 8 classes x 4 slots = 16 qubits (main instance, tight)
UNITIME_SMALL_FILE = SMALL.processed_file  # 4 classes x 4 slots = 8 qubits (oracle correctness proofs)
UNITIME_LOOSE_FILE = LOOSE.processed_file  # 4 classes x 4 slots = 8 qubits, many valid timetables (noise experiments)

CONSTRAINT_LABELS = {
    "lecturer_conflict": "Lecturer conflict",
    "classroom_conflict": "Classroom conflict",
    "one_slot_per_course": "One slot per course",
    "lecturer_availability": "Lecturer availability",
    "student_conflict": "Student conflict",
}
CONSTRAINT_DESCRIPTIONS = {
    "lecturer_conflict": "A lecturer cannot teach two courses in the same slot.",
    "classroom_conflict": "A room cannot host two courses in the same slot, or a slot in which it is booked.",
    "one_slot_per_course": "Every course is assigned to exactly one time slot.",
    "lecturer_availability": "Courses only run in slots allowed for the course and its lecturer.",
    "student_conflict": "Courses that share students (UniTime SAME_STUDENTS / DIFF_TIME) cannot share a slot.",
}


def load_unitime_data(path: Path = UNITIME_FILE) -> dict:
    if not path.exists():
        raise FileNotFoundError(
            f"UniTime data not found: {path}. "
            "Run: python -m backend.app.database.pipeline"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def to_configuration(data: dict) -> ProblemConfiguration:
    all_slots = [str(s["id"]) for s in data["time_slots"]]
    return ProblemConfiguration(
        courses=[
            Course(
                id=c["id"],
                name=c["name"],
                lecturer_id=c["lecturer_id"],
                classroom_id=c.get("classroom_id"),
                duration=c.get("duration", 1),
                available_slots=[str(s) for s in c.get("available_slots", [])] or all_slots,
                time_prefs={str(k): pref for k, pref in enumerate(c.get("time_prefs", [])) if pref is not None},
                room_pref=c.get("room_pref", 0.0),
            )
            for c in data["courses"]
        ],
        lecturers=[
            Lecturer(id=l["id"], name=l["name"], available_slots=[str(s) for s in l["available_slots"]])
            for l in data["lecturers"]
        ],
        classrooms=[
            Classroom(
                id=r["id"],
                name=r["name"],
                capacity=r.get("capacity"),
                available_slots=[str(s) for s in r.get("available_slots", [])] or all_slots,
            )
            for r in data["classrooms"]
        ],
        time_slots=[
            TimeSlot(id=str(s["id"]), label=s["name"], day=s.get("day", ""),
                     start=s["start_time"], end=s["end_time"])
            for s in data["time_slots"]
        ],
        constraints=[
            SchedulingConstraint(id=key, label=CONSTRAINT_LABELS[key], description=CONSTRAINT_DESCRIPTIONS[key],
                                 enabled=bool(enabled))
            for key, enabled in data["constraints"].items()
        ],
        student_groups=[
            StudentGroup(id=g["id"], label=g.get("label", ""), course_ids=g["course_ids"])
            for g in data.get("student_groups", [])
        ],
    )


def load_unitime_configuration(path: Path = UNITIME_FILE) -> ProblemConfiguration:
    return to_configuration(load_unitime_data(path))


def load_unitime_small_configuration() -> ProblemConfiguration:
    return load_unitime_configuration(UNITIME_SMALL_FILE)


def load_unitime_loose_configuration() -> ProblemConfiguration:
    return load_unitime_configuration(UNITIME_LOOSE_FILE)


if __name__ == "__main__":
    data = load_unitime_data()
    print("Dataset:", data["dataset"]["name"])
    print("Courses:", len(data["courses"]))
    print("Lecturers:", len(data["lecturers"]))
    print("Classrooms:", len(data["classrooms"]))
    print("Time slots:", len(data["time_slots"]))
