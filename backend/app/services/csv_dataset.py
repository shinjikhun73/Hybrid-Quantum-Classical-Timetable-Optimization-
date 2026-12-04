"""Turn an uploaded CSV file into a ProblemConfiguration, so users can test their own data.

Format: one row per course, with this header row:

    course,lecturer,room,slots,student_groups
    CS180,Dr. A,LWSN 1142,Mon 08:30;Mon 10:30,Group 1

- course:          course name, must be unique (required)
- lecturer:        who teaches it; same name = same lecturer (required)
- room:            where it is taught; same name = same room (required)
- slots:           time slots this course may use, separated by ";" (empty = any slot).
                   Every slot named in the file becomes one time slot of the problem.
- student_groups:  groups of students taking this course, separated by ";" (optional).
                   Courses that share a group cannot be in the same slot.

Only the structure is built here; the constraint rules themselves stay in engine/validator.py
and engine/cost.py. All 5 constraints are enabled and there are no soft preferences.
"""
from __future__ import annotations

import csv
import io

from backend.app.database.data.unitime_loader import CONSTRAINT_DESCRIPTIONS, CONSTRAINT_LABELS
from backend.app.schemas.scheduling import (
    Classroom,
    Course,
    Lecturer,
    ProblemConfiguration,
    SchedulingConstraint,
    StudentGroup,
    TimeSlot,
)

REQUIRED_COLUMNS = ["course", "lecturer", "room", "slots"]
OPTIONAL_COLUMNS = ["student_groups"]
MAX_CSV_CHARACTERS = 100_000  # a dataset this size is far beyond what any solver accepts anyway
DAY_NAMES = {"mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday",
             "fri": "Friday", "sat": "Saturday", "sun": "Sunday"}


class CsvDatasetError(ValueError):
    """The CSV file cannot be turned into a dataset; the message says what to fix."""


def split_list(cell: str | None) -> list[str]:
    """Split a "a;b;c" cell into ["a", "b", "c"], dropping empty parts and spaces."""
    if not cell:
        return []
    return [part.strip() for part in cell.split(";") if part.strip()]


def day_of(slot_name: str) -> str:
    """Guess the weekday from a slot name like "Mon 08:30"; default Monday (as the other datasets)."""
    first_word = slot_name.split()[0].lower()[:3] if slot_name.split() else ""
    return DAY_NAMES.get(first_word, "Monday")


def read_rows(text: str) -> list[dict[str, str]]:
    """Read the CSV text and check the header. Column names are case-insensitive."""
    if len(text) > MAX_CSV_CHARACTERS:
        raise CsvDatasetError(f"The file is too large (over {MAX_CSV_CHARACTERS:,} characters).")
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))  # ﻿ = byte-order mark added by Excel
    if not reader.fieldnames:
        raise CsvDatasetError("The file is empty. Expected the header: course,lecturer,room,slots,student_groups")
    reader.fieldnames = [name.strip().lower() for name in reader.fieldnames]
    missing = [name for name in REQUIRED_COLUMNS if name not in reader.fieldnames]
    if missing:
        raise CsvDatasetError(f"Missing column(s): {', '.join(missing)}. "
                              "Expected the header: course,lecturer,room,slots,student_groups")
    rows = []
    for row in reader:
        cleaned = {key: (value or "").strip() for key, value in row.items() if key}
        if any(cleaned.values()):  # skip fully empty lines
            rows.append(cleaned)
    if not rows:
        raise CsvDatasetError("The file has a header but no course rows.")
    return rows


def build_configuration(text: str) -> ProblemConfiguration:
    """Build a full dataset from the CSV text, or raise CsvDatasetError with a clear message."""
    rows = read_rows(text)

    # First pass: collect every slot, lecturer, room and group name in the order they appear.
    slot_names: list[str] = []
    lecturer_ids: dict[str, str] = {}
    room_ids: dict[str, str] = {}
    group_courses: dict[str, list[str]] = {}
    seen_courses: set[str] = set()
    for line, row in enumerate(rows, start=2):  # line 1 is the header
        for column in REQUIRED_COLUMNS[:3]:
            if not row.get(column):
                raise CsvDatasetError(f"Line {line}: the '{column}' column is empty.")
        if row["course"] in seen_courses:
            raise CsvDatasetError(f"Line {line}: course '{row['course']}' appears twice. Course names must be unique.")
        seen_courses.add(row["course"])
        for slot in split_list(row.get("slots")):
            if slot not in slot_names:
                slot_names.append(slot)
        lecturer_ids.setdefault(row["lecturer"], f"L{len(lecturer_ids) + 1}")
        room_ids.setdefault(row["room"], f"R{len(room_ids) + 1}")
        for group in split_list(row.get("student_groups")):
            group_courses.setdefault(group, []).append(row["course"])
    if not slot_names:
        raise CsvDatasetError("No time slots found. List at least one slot in the 'slots' column, e.g. Mon 08:30;Mon 10:30")

    slot_id = {name: f"T{index + 1}" for index, name in enumerate(slot_names)}
    all_slot_ids = list(slot_id.values())

    # Second pass: build the courses. An empty 'slots' cell means the course may use any slot.
    courses = []
    for row in rows:
        allowed = [slot_id[name] for name in split_list(row.get("slots"))] or list(all_slot_ids)
        courses.append(Course(id=row["course"], name=row["course"], lecturer_id=lecturer_ids[row["lecturer"]],
                              classroom_id=room_ids[row["room"]], available_slots=allowed))

    # A group with only one course cannot cause a clash, so only groups with 2+ courses are kept.
    student_groups = []
    for name, course_ids in group_courses.items():
        if len(course_ids) > 1:
            student_groups.append(StudentGroup(id=f"G{len(student_groups) + 1}", label=name, course_ids=course_ids))

    return ProblemConfiguration(
        courses=courses,
        lecturers=[Lecturer(id=lid, name=name, available_slots=list(all_slot_ids)) for name, lid in lecturer_ids.items()],
        classrooms=[Classroom(id=rid, name=name, available_slots=list(all_slot_ids)) for name, rid in room_ids.items()],
        time_slots=[TimeSlot(id=slot_id[name], label=name, day=day_of(name)) for name in slot_names],
        constraints=[SchedulingConstraint(id=key, label=label, description=CONSTRAINT_DESCRIPTIONS[key], enabled=True)
                     for key, label in CONSTRAINT_LABELS.items()],
        student_groups=student_groups,
    )
