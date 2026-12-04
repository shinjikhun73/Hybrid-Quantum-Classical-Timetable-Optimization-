"""Step 2 - Extract: flatten the nested UniTime XML into plain tables.

Nothing is changed or dropped here: every XML element becomes one row and every value
stays a string ("" when the attribute is missing). Cleaning happens in step 3, so the
two steps can be compared table by table in data/unitime/interim/.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile

from backend.app.database.pipeline.common import Row, StepLog, Tables, write_tables
from backend.app.database.pipeline.config import EXTRACTED_DIR, INPUT, SOLUTION, Source


def read_xml(source: Source) -> ET.Element:
    with zipfile.ZipFile(source.path) as archive:
        with archive.open(source.member) as handle:
            return ET.parse(handle).getroot()


def attrs(element: ET.Element, **columns: str) -> Row:
    """Pick XML attributes into a row: column name -> attribute name."""
    return {column: element.get(attribute, "") for column, attribute in columns.items()}


def extract_problem(root: ET.Element) -> Tables:
    rooms, sharing = [], []
    for room in root.find("rooms"):
        rooms.append(attrs(room, room_id="id", capacity="capacity", location="location", constraint="constraint"))
        share = room.find("sharing")
        if share is not None:
            pattern = share.find("pattern")
            sharing.append({
                "room_id": room.get("id", ""),
                "unit": pattern.get("unit", ""),
                "pattern": (pattern.text or "").strip(),
                "free_value": share.find("freeForAll").get("value", "") if share.find("freeForAll") is not None else "",
                "not_available_value": share.find("notAvailable").get("value", "") if share.find("notAvailable") is not None else "",
                "departments": ";".join(f"{d.get('value')}={d.get('id')}" for d in share.findall("department")),
            })

    classes, class_rooms, class_times, class_instructors = [], [], [], []
    for item in root.find("classes"):
        class_id = item.get("id", "")
        classes.append(attrs(item, class_id="id", offering="offering", config="config", subpart="subpart",
                             parent="parent", scheduler="scheduler", committed="committed",
                             class_limit="classLimit", nr_rooms="nrRooms", room_to_limit_ratio="roomToLimitRatio",
                             dates="dates"))
        for room in item.findall("room"):
            class_rooms.append({"class_id": class_id, **attrs(room, room_id="id", pref="pref", solution="solution")})
        for time in item.findall("time"):
            class_times.append({"class_id": class_id, **attrs(time, days="days", start="start", length="length",
                                                                break_time="breakTime", pref="pref", solution="solution")})
        for instructor in item.findall("instructor"):
            class_instructors.append({"class_id": class_id, **attrs(instructor, instructor_id="id", solution="solution")})

    # group_key is the constraint's position in the file. The source `id` is NOT unique in this
    # dataset (e.g. 80 different SAME_STUDENTS constraints all use id 89), so it cannot be the key.
    group_constraints = [
        {"group_key": f"g{position}", "constraint_id": group.get("id", ""), "type": group.get("type", ""),
         "pref": group.get("pref", ""), "class_id": member.get("id", "")}
        for position, group in enumerate(root.find("groupConstraints"), start=1) for member in group.findall("class")
    ]
    students = root.find("students")
    student_offerings = [
        {"student_id": student.get("id", ""), **attrs(offering, offering_id="id", weight="weight")}
        for student in (students if students is not None else []) for offering in student.findall("offering")
    ]
    return {
        "rooms": rooms, "room_sharing": sharing, "classes": classes, "class_rooms": class_rooms,
        "class_times": class_times, "class_instructors": class_instructors,
        "group_constraints": group_constraints, "student_offerings": student_offerings,
    }


def extract_solution(root: ET.Element) -> Tables:
    times, rooms = [], []
    for item in root.find("classes"):
        class_id = item.get("id", "")
        for time in item.findall("time"):
            if time.get("solution") == "true":
                times.append({"class_id": class_id, **attrs(time, days="days", start="start", length="length")})
        for room in item.findall("room"):
            if room.get("solution") == "true":
                rooms.append({"class_id": class_id, "room_id": room.get("id", "")})
    return {"solution_times": times, "solution_rooms": rooms}


def run(log: StepLog) -> Tables:
    problem = read_xml(INPUT)
    log.note(f"Source: term {problem.get('term')}, initiative {problem.get('initiative')}, "
             f"format v{problem.get('version')}, created {problem.get('created')}")
    tables = {**extract_problem(problem), **extract_solution(read_xml(SOLUTION))}
    write_tables(tables, EXTRACTED_DIR)
    for name, rows in tables.items():
        log.note(f"{name}: {len(rows):,} rows")
    return tables
