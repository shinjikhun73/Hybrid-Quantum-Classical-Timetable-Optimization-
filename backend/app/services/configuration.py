from __future__ import annotations

import json
from pathlib import Path

from backend.app.schemas.scheduling import Classroom, Course, Lecturer, ProblemConfiguration, SchedulingConstraint, TimeSlot


ROOT = Path(__file__).resolve().parents[3]
SEED_PATH = ROOT / "data" / "timetable_seed.json"


def default_configuration() -> ProblemConfiguration:
    """The canonical four-course benchmark, independent of optional legacy files."""
    slots = [
        TimeSlot(id="S1", label="Slot 1", day="Monday", start="08:00", end="10:00"),
        TimeSlot(id="S2", label="Slot 2", day="Monday", start="10:00", end="12:00"),
        TimeSlot(id="S3", label="Slot 3", day="Monday", start="13:00", end="15:00"),
        TimeSlot(id="S4", label="Slot 4", day="Monday", start="15:00", end="17:00"),
    ]
    slot_ids = [slot.id for slot in slots]
    return ProblemConfiguration(
        courses=[
            Course(id="C01", name="Mathematics", lecturerId="L01", duration=2, availableSlots=slot_ids),
            Course(id="C02", name="Physics", lecturerId="L02", duration=2, availableSlots=slot_ids),
            Course(id="C03", name="Programming", lecturerId="L03", duration=2, availableSlots=slot_ids),
            Course(id="C04", name="Database", lecturerId="L01", duration=2, availableSlots=slot_ids),
        ],
        lecturers=[Lecturer(id=f"L0{i}", name=f"Lecturer L0{i}", availableSlots=slot_ids) for i in range(1, 4)],
        classrooms=[Classroom(id="R01", name="Room R01", capacity=40, availableSlots=slot_ids), Classroom(id="R02", name="Room R02", capacity=30, availableSlots=slot_ids)],
        timeSlots=slots,
        constraints=[
            SchedulingConstraint(id="lecturer_conflict", label="Lecturer conflict", enabled=True),
            SchedulingConstraint(id="classroom_conflict", label="Classroom conflict", enabled=True),
            SchedulingConstraint(id="one_slot_per_course", label="Exactly one slot per course", enabled=True),
            SchedulingConstraint(id="lecturer_availability", label="Lecturer availability", enabled=True),
        ],
    )


def load_configuration() -> ProblemConfiguration:
    if not SEED_PATH.exists():
        return default_configuration()
    raw = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    slots = [TimeSlot(id=str(item["id"]), label=item["name"], start=item.get("start_time", ""), end=item.get("end_time", "")) for item in raw["time_slots"]]
    slot_ids = [slot.id for slot in slots]
    return ProblemConfiguration(
        # Rooms are a shared pool, matching the frontend model. A future feature may
        # set Course.classroomId to make a particular course-room pairing mandatory.
        courses=[Course(id=item["id"], name=item["name"], lecturerId=item["lecturer_id"], availableSlots=slot_ids) for item in raw["courses"]],
        lecturers=[Lecturer(id=item["id"], name=item["name"], availableSlots=[str(slot) for slot in item.get("available_slots", [])]) for item in raw["lecturers"]],
        classrooms=[Classroom(id=item["id"], name=item["name"], capacity=item.get("capacity"), availableSlots=slot_ids) for item in raw["classrooms"]],
        timeSlots=slots,
        constraints=[SchedulingConstraint(id=key, label=key.replace("_", " ").title(), enabled=value) for key, value in raw["constraints"].items()],
    )


class ConfigurationStore:
    """In-memory editable configuration. Replace with a repository when Postgres is connected."""
    def __init__(self) -> None:
        self._value = load_configuration()

    def get(self) -> ProblemConfiguration:
        return self._value

    def save(self, value: ProblemConfiguration) -> ProblemConfiguration:
        self._value = value
        return value
