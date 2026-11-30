# Load generated JSON

import json
from pathlib import Path


def load_seed_data():

    file_path = Path(__file__).parent / "timetable_seed.json"

    if not file_path.exists():
        raise FileNotFoundError(
            f"Seed data not found: {file_path}. "
            "Run python -m data.generate_seed first."
        )

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data


if __name__ == "__main__":

    data = load_seed_data()

    print("Dataset:", data["dataset"]["name"])
    print("Courses:", len(data["courses"]))
    print("Lecturers:", len(data["lecturers"]))
    print("Classrooms:", len(data["classrooms"]))
    print("Time slots:", len(data["time_slots"]))
