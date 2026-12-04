import re

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.csv_dataset import CsvDatasetError, build_configuration

HEADER = "course,lecturer,room,slots,student_groups\n"


def test_builds_courses_lecturers_rooms_slots_and_groups():
    text = HEADER + (
        "CS180,Dr. A,LWSN 1142,Mon 08:30;Mon 10:30,Group 1\n"
        "CS182,Dr. A,LWSN 1106,Mon 10:30;Tue 09:00,Group 1;Group 2\n"
        "CS240,Dr. B,LWSN 1142,,Group 2\n"
    )
    configuration = build_configuration(text)

    assert [course.id for course in configuration.courses] == ["CS180", "CS182", "CS240"]
    assert [slot.label for slot in configuration.time_slots] == ["Mon 08:30", "Mon 10:30", "Tue 09:00"]
    assert [slot.day for slot in configuration.time_slots] == ["Monday", "Monday", "Tuesday"]
    assert [lecturer.name for lecturer in configuration.lecturers] == ["Dr. A", "Dr. B"]
    assert [room.name for room in configuration.classrooms] == ["LWSN 1142", "LWSN 1106"]
    # Same lecturer name -> same lecturer id; empty slots cell -> every slot allowed.
    assert configuration.courses[0].lecturer_id == configuration.courses[1].lecturer_id
    assert configuration.courses[0].available_slots == ["T1", "T2"]
    assert configuration.courses[2].available_slots == ["T1", "T2", "T3"]
    assert [group.course_ids for group in configuration.student_groups] == [["CS180", "CS182"], ["CS182", "CS240"]]
    assert all(constraint.enabled for constraint in configuration.constraints)
    assert len(configuration.constraints) == 5


def test_group_with_one_course_is_dropped_and_excel_bom_and_header_case_are_accepted():
    text = "﻿Course,Lecturer,Room,Slots,Student_Groups\nA,L1,R1,S1;S2,Solo\nB,L2,R2,S1;S2,\n"
    configuration = build_configuration(text)
    assert configuration.student_groups == []
    assert len(configuration.courses) == 2


@pytest.mark.parametrize("text, message", [
    ("", "empty"),
    ("course,lecturer,room\nA,L,R\n", "Missing column(s): slots"),
    (HEADER, "no course rows"),
    (HEADER + "A,,R1,S1,\n", "Line 2: the 'lecturer' column is empty"),
    (HEADER + "A,L1,R1,S1,\nA,L2,R2,S1,\n", "course 'A' appears twice"),
    (HEADER + "A,L1,R1,,\n", "No time slots found"),
])
def test_bad_files_give_a_clear_message(text, message):
    with pytest.raises(CsvDatasetError, match=re.escape(message)):
        build_configuration(text)


def test_upload_route_returns_a_dataset_the_solvers_accept():
    client = TestClient(create_app("seed"))
    # Two courses, same lecturer, two slots: the lecturer conflict leaves exactly 2 valid timetables.
    text = HEADER + "A,Dr. X,R1,S1;S2,\nB,Dr. X,R2,S1;S2,\n"

    response = client.post("/api/datasets/csv", json={"csv": text})
    assert response.status_code == 200
    configuration = response.json()

    brute_force = client.post("/api/scheduling/brute-force", json={"configuration": configuration})
    assert brute_force.status_code == 200
    assert brute_force.json()["result"]["validSchedules"] == 2


def test_upload_route_answers_422_with_the_reason():
    client = TestClient(create_app("seed"))
    response = client.post("/api/datasets/csv", json={"csv": "course,lecturer\nA,B\n"})
    assert response.status_code == 422
    assert "Missing column(s)" in response.json()["detail"]
