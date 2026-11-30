# Generate seed data

import json
import random

from pathlib import Path


def generate_seed_data(
    num_courses=4,
    num_lecturers=4,
    num_classrooms=2,
    num_slots=4,
    seed=42
):
    """
    Generate reproducible synthetic university timetable data.

    The initial version ensures that at least one valid
    timetable exists by assigning every course a distinct
    baseline time slot.
    """

    if num_courses > num_slots:
        raise ValueError(
            "This initial generator requires at least "
            "as many time slots as courses."
        )

    if num_lecturers < 1 or num_classrooms < 1:
        raise ValueError(
            "At least one lecturer and classroom are required."
        )

    rng = random.Random(seed)

    # --------------------------------
    # 1. Generate lecturers
    # --------------------------------

    lecturers = []

    for i in range(num_lecturers):

        lecturers.append({
            "id": f"L{i + 1}",
            "name": f"Lecturer {chr(65 + i)}",
            "available_slots": []
        })

    # --------------------------------
    # 2. Generate classrooms
    # --------------------------------

    classrooms = []

    for i in range(num_classrooms):

        classrooms.append({
            "id": f"R{i + 1}",
            "name": f"Room {101 + i}",
            "capacity": rng.choice([30, 40, 50, 60])
        })

    # --------------------------------
    # 3. Generate time slots
    # --------------------------------

    time_slots = []

    start_times = [
        "08:00",
        "09:30",
        "13:00",
        "14:30",
        "16:00",
        "17:30"
    ]

    end_times = [
        "09:30",
        "11:00",
        "14:30",
        "16:00",
        "17:30",
        "19:00"
    ]

    if num_slots > len(start_times):
        raise ValueError("Maximum supported slots: 6")

    for i in range(num_slots):

        time_slots.append({
            "id": i,
            "name": f"Slot {i + 1}",
            "start_time": start_times[i],
            "end_time": end_times[i]
        })

    # --------------------------------
    # 4. Generate a known feasible schedule
    # --------------------------------

    baseline_slots = list(range(num_slots))

    rng.shuffle(baseline_slots)

    # --------------------------------
    # 5. Generate courses
    # --------------------------------

    courses = []

    for i in range(num_courses):

        lecturer = rng.choice(lecturers)
        classroom = rng.choice(classrooms)

        assigned_slot = baseline_slots[i]

        courses.append({
            "id": f"C{i + 1}",
            "name": [
                "Mathematics",
                "Programming",
                "Database",
                "Networking",
                "Software Engineering",
                "Artificial Intelligence",
                "Computer Networks",
                "Cyber Security"
            ][i % 8],
            "lecturer_id": lecturer["id"],
            "classroom_id": classroom["id"]
        })

        # Ensure lecturer is available for the
        # baseline assignment.
        if assigned_slot not in lecturer["available_slots"]:
            lecturer["available_slots"].append(assigned_slot)

    # --------------------------------
    # 6. Add additional lecturer availability
    # --------------------------------

    for lecturer in lecturers:

        for slot in range(num_slots):

            if slot not in lecturer["available_slots"]:
                if rng.random() < 0.6:
                    lecturer["available_slots"].append(slot)

        lecturer["available_slots"].sort()

    # --------------------------------
    # 7. Build final dataset
    # --------------------------------

    data = {
        "dataset": {
            "id": f"timetable-seed-{seed}",
            "name": "Generated University Timetable",
            "description": "Synthetic dataset for quantum and classical timetable optimization",
            "generator_seed": seed
        },

        "lecturers": lecturers,

        "classrooms": classrooms,

        "time_slots": time_slots,

        "courses": courses,

        "constraints": {
            "lecturer_conflict": True,
            "classroom_conflict": True,
            "lecturer_availability": True,
            "one_slot_per_course": True
        }
    }

    return data


# --------------------------------
# 8. Save JSON file
# --------------------------------

def save_seed_data(data):

    output_path = (
        Path(__file__).parent / "timetable_seed.json"
    )

    with open(output_path, "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"Seed data saved to: {output_path}")


if __name__ == "__main__":

    data = generate_seed_data()

    save_seed_data(data)

    print("\n========== DATA GENERATION ==========")

    print("Courses:", len(data["courses"]))
    print("Lecturers:", len(data["lecturers"]))
    print("Classrooms:", len(data["classrooms"]))
    print("Time slots:", len(data["time_slots"]))

    print("\nSeed data generated successfully!")
