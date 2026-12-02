"""Step 4 - Transform: reduce the cleaned Purdue data to a problem the solvers can run.

The full problem (175 classes, thousands of time options) is far beyond a Grover simulation,
which is limited to 16 qubits. This step selects a real subproblem and maps it to the
project schema (courses, lecturers, classrooms, time slots):

  T1 eligible classes  classes with exactly one allowed room (a fixed room, so room clashes are real)
                       and no hard constraint the solvers cannot express
  T2 time window       N non-overlapping real meeting times on one weekday, chosen where Purdue's
                       own timetable placed the most eligible classes
  T3 class selection   busiest rooms first; never two classes tied by a constraint the solvers cannot
                       express, and never more classes from one student group than there are slots
  T3b student groups   SAME_STUDENTS / DIFF_TIME between selected classes become `student_groups`
                       (the student_conflict rule: no two members in the same slot)
  T4 availability      class: its real time options minus clashes with fixed classes that share students
                       room: minus committed bookings and times owned by another department
                       lecturer: minus the instructor's committed classes
  T5 encoding          integer slot ids 0..N-1, ids C1.., R<room>, I<instructor>; source ids kept for tracing
"""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

from backend.app.database.pipeline.common import Meeting, StepLog, Tables, day_names, hhmm
from backend.app.database.pipeline.config import MAX_GROVER_QUBITS, PipelineParams, SOURCES

# How each required UniTime group constraint is handled:
#  - SAME_STUDENTS / DIFF_TIME: "must not overlap". Against a committed class this removes slots (T4);
#    between two selected classes it becomes a student group (student_conflict rule).
#  - SPREAD: balances a course's sections across the week. UniTime scores it as a penalty even when
#    marked required, so it is an optimisation goal, not a feasibility rule; it is reported, not modelled.
#  - anything else (e.g. SAME_TIME): cannot be expressed, so linked classes are never selected together.
STUDENT_TYPES = {"SAME_STUDENTS", "DIFF_TIME"}
SOFT_TYPES = {"SPREAD"}


def or_dates(masks: list[str]) -> str:
    if not masks:
        return ""
    width = max(len(m) for m in masks)
    return "".join("1" if any(m.ljust(width, "0")[i] == "1" for m in masks) else "0" for i in range(width))


def qubits_for(n_classes: int, n_slots: int) -> int:
    return n_classes * max(1, (n_slots - 1).bit_length())


def run(log: StepLog, t: Tables, params: PipelineParams) -> dict:
    if qubits_for(params.n_classes, params.n_slots) > MAX_GROVER_QUBITS:
        raise ValueError(f"{params.n_classes} classes x {params.n_slots} slots needs "
                         f"{qubits_for(params.n_classes, params.n_slots)} qubits; the Grover limit is {MAX_GROVER_QUBITS}.")

    classes = {c["class_id"]: c for c in t["classes"]}
    free = [cid for cid, c in classes.items() if c["committed"] == "false"]
    options: dict[str, list[Meeting]] = defaultdict(list)
    for row in t["class_times"]:
        options[row["class_id"]].append(Meeting(row["days"], int(row["start"]), int(row["length"]),
                                                classes[row["class_id"]]["dates"]))
    rooms_of: dict[str, list[str]] = defaultdict(list)
    for row in t["class_rooms"]:
        rooms_of[row["class_id"]].append(row["room_id"])
    instructors_of: dict[str, list[str]] = defaultdict(list)
    for row in t["class_instructors"]:
        instructors_of[row["class_id"]].append(row["instructor_id"])
    real_time = {r["class_id"]: (r["days"], int(r["start"]), int(r["length"])) for r in t["solution_times"]}
    booking_time = {r["class_id"]: Meeting(r["days"], int(r["start"]), int(r["length"]), r["dates"])
                    for r in t["room_bookings"] + t["instructor_bookings"]}

    groups: dict[str, tuple[str, list[str]]] = {}
    source_id: dict[str, str] = {}
    for row in t["group_constraints"]:
        groups.setdefault(row["group_key"], (row["type"], []))[1].append(row["class_id"])
        source_id[row["group_key"]] = row["constraint_id"]
    linked: dict[str, set[str]] = defaultdict(set)        # link the solvers cannot express
    blocked_by: dict[str, set[str]] = defaultdict(set)    # fixed classes whose time we must avoid
    unsupported: dict[str, set[str]] = defaultdict(set)   # inexpressible link to a fixed class
    student_groups_of: dict[str, list[str]] = defaultdict(list)
    ignored_soft = 0
    for gid, (kind, members) in groups.items():
        if kind in SOFT_TYPES:
            ignored_soft += 1
            continue
        if kind in STUDENT_TYPES:
            for cid in members:
                student_groups_of[cid].append(gid)
        for a, b in combinations(members, 2):
            if kind not in STUDENT_TYPES:
                linked[a].add(b)
                linked[b].add(a)
            for mine, other in ((a, b), (b, a)):
                if classes[other]["committed"] == "true" and classes[mine]["committed"] == "false":
                    (blocked_by if kind in STUDENT_TYPES else unsupported)[mine].add(f"{kind}:{other}")
    log.rule("T0 SPREAD constraints treated as an optimisation goal (not a feasibility rule) and not modelled",
             "group_constraints", ignored_soft)

    # T1 eligible classes
    fixed_room = [cid for cid in free if classes[cid]["nr_rooms"] == "1" and len(rooms_of[cid]) == 1]
    log.rule("T1 classes to schedule that can use more than one room (out of scope: the model needs a fixed room)",
             "classes", len(free) - len(fixed_room))
    eligible = [cid for cid in fixed_room if not unsupported[cid]]
    log.rule("T1 fixed-room classes with an inexpressible hard link (e.g. SAME_TIME) to a fixed class",
             "classes", len(fixed_room) - len(eligible))
    log.note(f"T1 eligible classes: {len(eligible)}")

    # T2 time window
    patterns = sorted({m.pattern() for cid in eligible for m in options[cid] if m.days.count("1") == 1})
    by_day_length: dict[tuple[str, int], list[tuple[str, int, int]]] = defaultdict(list)
    for pattern in patterns:
        by_day_length[(pattern[0], pattern[2])].append(pattern)
    best: tuple[int, list[tuple[str, int, int]]] | None = None
    for day_patterns in by_day_length.values():
        for i in range(len(day_patterns) - params.n_slots + 1):
            window = day_patterns[i:i + params.n_slots]
            meetings = [Meeting(*p) for p in window]
            if any(a.overlaps(b) for a, b in combinations(meetings, 2)):
                continue
            per_room = Counter(rooms_of[cid][0] for cid in eligible if real_time.get(cid) in window)
            score = sum(min(n, params.n_slots) for n in per_room.values() if n >= 2)
            if best is None or score > best[0]:
                best = (score, window)
    if best is None:
        raise ValueError(f"No {params.n_slots} non-overlapping meeting times found on a single day.")
    window = best[1]
    log.note("T2 time window: " + ", ".join(f"{day_names(d, short=True)} {hhmm(s)}-{hhmm(s + n)}" for d, s, n in window)
             + f" (score {best[0]}: eligible classes Purdue really placed here, counted per room)")

    # T4 helper: allowed slots for one class
    def allowed_slots(cid: str) -> list[int]:
        own = {m.pattern() for m in options[cid]}
        dates = classes[cid]["dates"]
        avoid = [booking_time[link.split(":")[1]] for link in blocked_by[cid] if link.split(":")[1] in booking_time]
        return [i for i, p in enumerate(window)
                if p in own and not any(Meeting(*p, dates).overlaps(b) for b in avoid)]

    # T3 class selection
    by_room: dict[str, list[str]] = defaultdict(list)
    for cid in eligible:
        if allowed_slots(cid):
            by_room[rooms_of[cid][0]].append(cid)
    in_window = lambda cid: real_time.get(cid) in window  # noqa: E731
    ordered_rooms = sorted(by_room, key=lambda r: (-sum(map(in_window, by_room[r])), int(r)))
    picked: list[str] = []
    group_size: Counter[str] = Counter()
    skipped_links = skipped_full = 0
    for room in ordered_rooms:
        taken = 0
        for cid in sorted(by_room[room], key=lambda c: (not in_window(c), int(c))):
            if len(picked) == params.n_classes or taken == params.n_slots:
                break
            if linked[cid] & set(picked):
                skipped_links += 1
                continue
            if any(group_size[g] >= params.n_slots for g in student_groups_of[cid]):
                skipped_full += 1  # more members than slots could never all be placed
                continue
            picked.append(cid)
            group_size.update(student_groups_of[cid])
            taken += 1
        if len(picked) == params.n_classes:
            break
    log.rule("T3 class skipped: inexpressible hard link with an already selected class", "classes", skipped_links)
    log.rule("T3 class skipped: its student group already has as many selected classes as slots",
             "classes", skipped_full)
    if len(picked) < params.n_classes:
        log.warn(f"Only {len(picked)} classes could be selected (asked for {params.n_classes}).")

    # T4 rooms and lecturers
    def free_slots(bookings: list[Meeting], dates: str, extra: list[Meeting] = ()) -> list[int]:
        return [i for i, p in enumerate(window)
                if not any(Meeting(*p, dates).overlaps(b) for b in [*bookings, *extra])]

    room_ids = sorted({rooms_of[cid][0] for cid in picked}, key=int)
    capacity = {r["room_id"]: int(r["capacity"]) for r in t["rooms"]}
    department = classes[picked[0]]["scheduler"] if picked else ""
    classrooms = []
    for room in room_ids:
        dates = or_dates([classes[cid]["dates"] for cid in picked if rooms_of[cid][0] == room])
        booked = [Meeting(r["days"], int(r["start"]), int(r["length"]), r["dates"])
                  for r in t["room_bookings"] if r["room_id"] == room]
        blocks = [Meeting(r["days"], int(r["start"]), int(r["length"]))
                  for r in t["room_blocks"] if r["room_id"] == room and r["department_id"] == department]
        classrooms.append({"id": f"R{room}", "name": f"Purdue room {room}", "capacity": capacity[room],
                           "available_slots": free_slots(booked, dates, blocks), "source_room_id": room})

    lecturers: dict[str, dict] = {}
    for cid in picked:
        for instructor in instructors_of[cid][:1]:
            if f"I{instructor}" in lecturers:
                continue
            dates = or_dates([classes[c]["dates"] for c in picked if instructor in instructors_of[c]])
            busy = [Meeting(r["days"], int(r["start"]), int(r["length"]), r["dates"])
                    for r in t["instructor_bookings"] if r["instructor_id"] == instructor]
            lecturers[f"I{instructor}"] = {"id": f"I{instructor}", "name": f"Instructor {instructor}",
                                           "available_slots": free_slots(busy, dates), "source_instructor_id": instructor}
        if not instructors_of[cid]:
            # Missing value: a placeholder per class. One shared "unknown" lecturer would
            # invent clashes that do not exist in reality.
            lecturers[f"NA{cid}"] = {"id": f"NA{cid}", "name": f"No instructor listed (class {cid})",
                                     "available_slots": list(range(len(window))), "source_instructor_id": None}

    # T5 encoding
    courses = []
    for n, cid in enumerate(picked, start=1):
        item = classes[cid]
        length = window[0][2]
        courses.append({
            "id": f"C{n}",
            "name": f"Class {cid} (subpart {item['subpart']}, {item['class_limit'] or '?'} seats)",
            "lecturer_id": f"I{instructors_of[cid][0]}" if instructors_of[cid] else f"NA{cid}",
            "classroom_id": f"R{rooms_of[cid][0]}",
            "duration": round(length * 5 / 60),
            "available_slots": allowed_slots(cid),
            "source_class_id": cid,
            "teaching_days": item["dates"].count("1"),  # days in the term this class meets
        })
    course_of = {c["source_class_id"]: c["id"] for c in courses}
    student_groups = []
    for gid, (kind, members) in sorted(groups.items(), key=lambda g: int(g[0][1:])):
        inside = [course_of[m] for m in members if m in course_of]
        if kind in STUDENT_TYPES and len(inside) >= 2:
            student_groups.append({"id": gid.upper(), "course_ids": inside,
                                   "label": f"UniTime {kind} (constraint #{gid[1:]} in file, source id {source_id[gid]})"})
    log.note(f"T3b student groups: {len(student_groups)} "
             + ", ".join(f"{g['id']} = {{{', '.join(g['course_ids'])}}}" for g in student_groups))
    time_slots = [{"id": i, "name": f"{day_names(d, short=True)} {hhmm(s)}", "day": day_names(d),
                   "start_time": hhmm(s), "end_time": hhmm(s + n)} for i, (d, s, n) in enumerate(window)]
    reference = {c["id"]: (window.index(real_time[c["source_class_id"]])
                           if real_time.get(c["source_class_id"]) in window else None) for c in courses}
    log.note(f"T5 result: {len(courses)} courses, {len(time_slots)} slots, {len(classrooms)} rooms, "
             f"{len(lecturers)} lecturers ({sum(1 for l in lecturers.values() if l['source_instructor_id'])} real), "
             f"{qubits_for(len(courses), len(time_slots))} qubits")

    return {
        "dataset": {
            "id": f"unitime-pu-fal07-cs-{len(courses)}x{len(time_slots)}",
            "name": "UniTime pu-fal07-cs (Purdue CS, Fall 2007), cleaned real subproblem",
            "description": "Real classes, rooms, instructors and meeting times from the UniTime course "
                           "timetabling benchmark, cleaned and reduced by backend/app/database/pipeline.",
            "source_term": "2007Fal",
            "source_classes_total": len(t["classes"]),
            "source_classes_to_schedule": len(free),
        },
        "provenance": {
            "sources": [{"url": s.url, "sha256": s.sha256} for s in SOURCES],
            "pipeline": "python -m backend.app.database.pipeline",
            "params": {"classes": params.n_classes, "slots": params.n_slots},
            "department_id": department,
        },
        "lecturers": list(lecturers.values()),
        "classrooms": classrooms,
        "time_slots": time_slots,
        "courses": courses,
        "constraints": {"lecturer_conflict": True, "classroom_conflict": True,
                        "lecturer_availability": True, "one_slot_per_course": True,
                        "student_conflict": True},
        "student_groups": student_groups,
        # Purdue's real slot for each course (None = Purdue used a time outside this window).
        "reference_solution": reference,
    }
