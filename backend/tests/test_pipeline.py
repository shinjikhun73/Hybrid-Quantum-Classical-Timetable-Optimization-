"""Tests for the UniTime data pipeline: cleaning rules, the student-conflict rule and the published dataset."""
from __future__ import annotations

import json
from itertools import combinations

import pytest

from backend.app.database.data.unitime_loader import load_unitime_data, to_configuration
from backend.app.database.pipeline import step2_extract, step3_clean, step4_transform, step5_validate
from backend.app.database.pipeline.common import Meeting, StepLog, read_tables
from backend.app.database.pipeline.config import CLEANED_DIR, INSTANCES, PipelineParams
from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import ScheduleAssignment, StudentGroup


def tables(**overrides):
    """A tiny, clean UniTime-shaped dataset; each test breaks one thing."""
    base = {
        "rooms": [{"room_id": "1", "capacity": "30", "location": "", "constraint": "true"},
                  {"room_id": "2", "capacity": "10", "location": "", "constraint": "true"}],
        "room_sharing": [],
        "classes": [{"class_id": "10", "offering": "1", "config": "", "subpart": "5", "parent": "", "scheduler": "34",
                     "committed": "false", "class_limit": "20", "nr_rooms": "", "room_to_limit_ratio": "", "dates": "111"}],
        "class_rooms": [{"class_id": "10", "room_id": "1", "pref": "0", "solution": ""}],
        "class_times": [{"class_id": "10", "days": "1000000", "start": "90", "length": "24", "break_time": "10",
                         "pref": "0", "solution": ""}],
        "class_instructors": [],
        "group_constraints": [],
        "student_offerings": [],
        "solution_times": [],
        "solution_rooms": [],
    }
    base.update(overrides)
    return base


def clean(data):
    t = {name: [dict(r) for r in rows] for name, rows in data.items()}
    log = StepLog("test")
    for step in (step3_clean.c1_types, step3_clean.c2_duplicates, step3_clean.c3_references, step3_clean.c4_missing,
                 step3_clean.c5_prohibited, step3_clean.c6_capacity, step3_clean.c7_room_sharing,
                 step3_clean.c8_committed, step3_clean.c9_unschedulable, step3_clean.c10_constraints,
                 step3_clean.c11_solution):
        step(log, t)
    return t


def test_clean_drops_malformed_duplicate_and_dangling_rows():
    time = tables()["class_times"][0]
    t = clean(tables(
        class_times=[time, dict(time), {**time, "days": "10"}, {**time, "start": "280"}, {**time, "class_id": "99"}],
        class_rooms=[{"class_id": "10", "room_id": "1", "pref": "0", "solution": ""},
                     {"class_id": "10", "room_id": "404", "pref": "0", "solution": ""}],
    ))
    assert len(t["class_times"]) == 1  # duplicate, bad day mask, past midnight, unknown class all removed
    assert [r["room_id"] for r in t["class_rooms"]] == ["1"]


def test_clean_imputes_defaults_and_flags_missing_instructor():
    t = clean(tables())
    item = t["classes"][0]
    assert item["room_to_limit_ratio"] == "1.0" and item["nr_rooms"] == "1"
    assert item["has_instructor"] == "false"


def test_clean_removes_small_rooms_and_prohibited_options():
    t = clean(tables(
        class_rooms=[{"class_id": "10", "room_id": "1", "pref": "0", "solution": ""},
                     {"class_id": "10", "room_id": "2", "pref": "0", "solution": ""}],  # 10 seats < 20 students
        class_times=[{**tables()["class_times"][0]}, {**tables()["class_times"][0], "start": "120", "pref": "P"}],
    ))
    assert [r["room_id"] for r in t["class_rooms"]] == ["1"]
    assert [r["start"] for r in t["class_times"]] == ["90"]


def test_clean_drops_unschedulable_class():
    t = clean(tables(class_rooms=[{"class_id": "10", "room_id": "2", "pref": "0", "solution": ""}]))
    assert t["classes"] == []


def test_reused_source_constraint_ids_stay_separate_groups():
    """The real file reuses id 89 for 80 different SAME_STUDENTS constraints."""
    groups = [{"group_key": "g1", "constraint_id": "89", "type": "SAME_STUDENTS", "pref": "R", "class_id": "10"},
              {"group_key": "g1", "constraint_id": "89", "type": "SAME_STUDENTS", "pref": "R", "class_id": "11"},
              {"group_key": "g2", "constraint_id": "89", "type": "SAME_STUDENTS", "pref": "R", "class_id": "10"},
              {"group_key": "g2", "constraint_id": "89", "type": "SAME_STUDENTS", "pref": "R", "class_id": "12"}]
    item = tables()["classes"][0]
    t = clean(tables(classes=[item, {**item, "class_id": "11"}, {**item, "class_id": "12"}], group_constraints=groups))
    assert {r["group_key"] for r in t["group_constraints"]} == {"g1", "g2"}


def test_committed_classes_become_bookings():
    item = {**tables()["classes"][0], "class_id": "20", "committed": "true"}
    t = clean(tables(
        classes=[tables()["classes"][0], item],
        class_rooms=[tables()["class_rooms"][0], {"class_id": "20", "room_id": "1", "pref": "0", "solution": "true"}],
        class_times=[tables()["class_times"][0], {**tables()["class_times"][0], "class_id": "20", "solution": "true"}],
    ))
    assert [(b["class_id"], b["room_id"]) for b in t["room_bookings"]] == [("20", "1")]
    assert all(r["class_id"] == "10" for r in t["class_times"] + t["class_rooms"])


def test_meetings_only_overlap_on_shared_day_week_and_time():
    a = Meeting("1000000", 90, 24, "1100")
    assert a.overlaps(Meeting("1010000", 100, 12, "0100"))
    assert not a.overlaps(Meeting("0100000", 90, 24, "1100"))   # different day
    assert not a.overlaps(Meeting("1000000", 90, 24, "0011"))   # different weeks
    assert not a.overlaps(Meeting("1000000", 114, 24, "1100"))  # back to back


def test_validator_enforces_student_conflict():
    config = to_configuration(load_unitime_data())
    first, second = config.courses[0], config.courses[-1]
    config.student_groups = [StudentGroup(id="G1", course_ids=[first.id, second.id])]
    same_slot = [ScheduleAssignment(course_id=c.id, slot_id="1") for c in (first, second)]
    assert any("share students" in c for c in validate(config, same_slot, require_complete=False).conflicts)
    for rule in config.constraints:
        rule.enabled = rule.id != "student_conflict"
    assert not any("share students" in c for c in validate(config, same_slot, require_complete=False).conflicts)


def test_published_dataset_passes_every_validation_check():
    checks = step5_validate.run(StepLog("test"), load_unitime_data())
    assert checks["qubits"] <= 16 and checks["valid_schedules"] > 0


def test_pipeline_is_reproducible(tmp_path, monkeypatch):
    """Re-running extract -> clean -> transform from the raw zips gives both published files exactly."""
    monkeypatch.setattr(step2_extract, "EXTRACTED_DIR", tmp_path / "extracted")
    monkeypatch.setattr(step3_clean, "CLEANED_DIR", tmp_path / "cleaned")
    log = StepLog("test")
    cleaned = step3_clean.run(log, step2_extract.run(log))
    for params in INSTANCES:
        data = step4_transform.run(log, cleaned, params)
        assert json.loads(json.dumps(data)) == json.loads(params.processed_file.read_text(encoding="utf-8"))


@pytest.mark.parametrize("params", INSTANCES, ids=lambda p: p.name)
def test_published_instances_use_only_real_ids_and_keep_preferences(params):
    """No synthetic data: every class, room and instructor exists in the cleaned UniTime tables."""
    data = load_unitime_data(params.processed_file)
    cleaned = read_tables(CLEANED_DIR)
    real_classes = {row["class_id"] for row in cleaned["classes"]}
    real_rooms = {row["room_id"] for row in cleaned["rooms"]}
    real_instructors = {row["instructor_id"] for row in cleaned["class_instructors"]}
    assert len(data["courses"]) == params.n_classes and len(data["time_slots"]) == params.n_slots
    assert {c["source_class_id"] for c in data["courses"]} <= real_classes
    assert {r["source_room_id"] for r in data["classrooms"]} <= real_rooms
    assert {l["source_instructor_id"] for l in data["lecturers"]} - {None} <= real_instructors
    for course in data["courses"]:
        assert len(course["time_prefs"]) == params.n_slots
        # a slot has a preference exactly when the class has a real meeting there
        assert [p is None for p in course["time_prefs"]] == [m is None for m in course["meetings"]]
    config = to_configuration(data)
    assert all(course.time_prefs for course in config.courses)


@pytest.mark.parametrize("params", INSTANCES, ids=lambda p: p.name)
def test_same_slot_is_a_real_clash_and_different_slots_never_are(params):
    """The slot model is exact for every pair of linked classes (same lecturer, room or students):
    their real meetings overlap in the same slot and never overlap across two different slots."""
    data = load_unitime_data(params.processed_file)
    source = step4_transform.Source(read_tables(CLEANED_DIR))
    meeting = {}
    for course in data["courses"]:
        cid = course["source_class_id"]
        by_text = {step4_transform.describe(p): p for p in source.time_pref[cid]}
        for k, text in enumerate(course["meetings"]):
            if text is not None:
                meeting[(course["id"], k)] = source.meeting(cid, by_text[text])
    groups = [set(g["course_ids"]) for g in data["student_groups"]]
    linked = [(a["id"], b["id"]) for a, b in combinations(data["courses"], 2)
              if a["lecturer_id"] == b["lecturer_id"] or a["classroom_id"] == b["classroom_id"]
              or any({a["id"], b["id"]} <= g for g in groups)]
    assert linked
    for a, b in linked:
        for k in range(params.n_slots):
            for j in range(params.n_slots):
                if (a, k) in meeting and (b, j) in meeting:
                    assert meeting[(a, k)].overlaps(meeting[(b, j)]) == (k == j), (a, b, k, j)


@pytest.mark.parametrize("params", INSTANCES, ids=lambda p: p.name)
def test_binding_report_states_which_constraints_bind(params):
    checks = step5_validate.run(StepLog("test"), load_unitime_data(params.processed_file))
    binding = checks["binding"]
    assert set(binding) == {"Lecturer conflict", "Room conflict", "Student-group conflict",
                            "Lecturer/course availability", "Room availability"}
    assert binding["Lecturer conflict"] and binding["Room conflict"] and binding["Student-group conflict"]
    assert binding["Lecturer/course availability"]
    report = params.report_file.read_text(encoding="utf-8")
    assert "V7 constraint binding" in report
    for name, binds in binding.items():
        if not binds:
            assert f"Limitation: {name.lower()} does not bind" in report


def test_transform_rejects_problems_above_the_qubit_limit():
    with pytest.raises(ValueError, match="qubits"):
        step4_transform.run(StepLog("test"), {}, PipelineParams(n_classes=9, n_slots=4))
