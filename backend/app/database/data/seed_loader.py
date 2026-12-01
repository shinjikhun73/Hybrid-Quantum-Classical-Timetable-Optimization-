# # Load generated JSON

# import json
# from pathlib import Path


# def load_seed_data():

#     file_path = Path(__file__).parent / "timetable_seed.json"

#     if not file_path.exists():
#         raise FileNotFoundError(
#             f"Seed data not found: {file_path}. "
#             "Run python -m data.generate_seed first."
#         )

#     with open(file_path, "r", encoding="utf-8") as file:
#         data = json.load(file)

#     return data


# if __name__ == "__main__":

#     data = load_seed_data()

#     print("Dataset:", data["dataset"]["name"])
#     print("Courses:", len(data["courses"]))
#     print("Lecturers:", len(data["lecturers"]))
#     print("Classrooms:", len(data["classrooms"]))
#     print("Time slots:", len(data["time_slots"]))


# Load generated JSON and convert it to the API's ProblemConfiguration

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

CONSTRAINT_LABELS = {
    "lecturer_conflict": "Lecturer conflict",
    "classroom_conflict": "Classroom conflict",
    "one_slot_per_course": "One slot per course",
    "lecturer_availability": "Lecturer availability",
}


def load_seed_data():

    file_path = Path(__file__).parent / "timetable_seed.json"

    if not file_path.exists():
        raise FileNotFoundError(
            f"Seed data not found: {file_path}. "
            "Run: python -m backend.app.database.data.generate_seed"
        )

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data


def to_configuration(data: dict) -> ProblemConfiguration:
    return ProblemConfiguration(
        courses=[
            Course(
                id=c["id"],
                name=c["name"],
                lecturer_id=c["lecturer_id"],
                classroom_id=c.get("classroom_id"),
            )
            for c in data["courses"]
        ],
        lecturers=[
            Lecturer(
                id=l["id"],
                name=l["name"],
                available_slots=[str(s) for s in l["available_slots"]],
            )
            for l in data["lecturers"]
        ],
        classrooms=[
            Classroom(id=r["id"], name=r["name"], capacity=r.get("capacity"))
            for r in data["classrooms"]
        ],
        time_slots=[
            TimeSlot(
                id=str(s["id"]),
                label=s["name"],
                start=s["start_time"],
                end=s["end_time"],
            )
            for s in data["time_slots"]
        ],
        constraints=[
            SchedulingConstraint(
                id=key, label=CONSTRAINT_LABELS[key], enabled=bool(enabled)
            )
            for key, enabled in data["constraints"].items()
        ],
    )


def load_configuration() -> ProblemConfiguration:
    return to_configuration(load_seed_data())


if __name__ == "__main__":

    data = load_seed_data()

    print("Dataset:", data["dataset"]["name"])
    print("Courses:", len(data["courses"]))
    print("Lecturers:", len(data["lecturers"]))
    print("Classrooms:", len(data["classrooms"]))
    print("Time slots:", len(data["time_slots"]))