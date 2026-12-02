"""Load the real UniTime subproblem (unitime_seed.json) as a ProblemConfiguration.

A separate loader so the original seed_loader.py and timetable_seed.json stay
unchanged. Compared with seed_loader.py it also keeps each class's real allowed
time options and each room's availability from the UniTime data.

Make the data first:
    python -m backend.app.database.data.import_unitime pu-fal07-cs.xml --solution pu-fal07-cs-cs.xml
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
    TimeSlot,
)

UNITIME_FILE = Path(__file__).parent / "unitime_seed.json"

CONSTRAINT_LABELS = {
    "lecturer_conflict": "Lecturer conflict",
    "classroom_conflict": "Classroom conflict",
    "one_slot_per_course": "One slot per course",
    "lecturer_availability": "Lecturer availability",
}


def load_unitime_data(path: Path = UNITIME_FILE) -> dict:
    if not path.exists():
        raise FileNotFoundError(
            f"UniTime data not found: {path}. "
            "Run: python -m backend.app.database.data.import_unitime <pu-fal07-cs.xml> --solution <pu-fal07-cs-cs.xml>"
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
                available_slots=[str(s) for s in c.get("available_slots", [])] or all_slots,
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
            SchedulingConstraint(id=key, label=CONSTRAINT_LABELS[key], enabled=bool(enabled))
            for key, enabled in data["constraints"].items()
        ],
    )


def load_unitime_configuration(path: Path = UNITIME_FILE) -> ProblemConfiguration:
    return to_configuration(load_unitime_data(path))


if __name__ == "__main__":
    data = load_unitime_data()
    print("Dataset:", data["dataset"]["name"])
    print("Courses:", len(data["courses"]))
    print("Lecturers:", len(data["lecturers"]))
    print("Classrooms:", len(data["classrooms"]))
    print("Time slots:", len(data["time_slots"]))
