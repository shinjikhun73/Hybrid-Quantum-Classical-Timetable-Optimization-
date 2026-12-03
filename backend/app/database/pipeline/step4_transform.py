"""Step 4 - Transform: reduce the cleaned Purdue data to a problem the solvers can run.

The full problem (175 classes, thousands of time options) is far beyond a quantum simulation,
which is limited to 16 data qubits. This step cuts out the MOST CONNECTED real subproblem, so
that as many of the 5 hard constraints as possible really bind, and maps it to the project schema.

  T1 eligible classes  every class still to schedule. Its room is fixed to the room Purdue really
                       used (the data register holds only the time slot). Classes with a hard link
                       the solvers cannot express (e.g. SAME_TIME) to a committed class are left out.
  T2 slots             a slot is ONE TIME POINT on one weekday (e.g. "Fri 08:30"). A class can use
                       slot k with the real meeting pattern of its own that covers that point
                       (e.g. Mon+Wed+Fri 08:30-09:20). Two meetings that cover the same point on the
                       same day overlap, so "same slot" is a real clash. Linked classes whose meetings
                       would overlap ACROSS two different slots (or would NOT overlap in the same slot,
                       e.g. different weeks of the term) are never selected together, so the slot model
                       is exact for every pair the rules care about.
  T3 selection         score each window by real links between classes (shared real instructor,
                       SAME_STUDENTS / DIFF_TIME, same room), then grow the most connected set
                       greedily, keeping it feasible (at least one valid timetable) and requiring
                       every slot to be usable by at least one selected class.
  T4 availability      course: slots where it has a pattern, minus clashes with committed classes
                       that share its students. Room / lecturer: slots where a committed booking
                       clashes with every selected class that could use them (otherwise the clash is
                       recorded on the affected course only, so nothing is blocked that is not real).
  T5 encoding          integer slot ids 0..N-1, ids C1.., R<room>, I<instructor>; source ids kept;
                       real time preferences per slot and the room preference are exported.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

from backend.app.database.pipeline.common import Meeting, StepLog, Tables, day_names, hhmm
from backend.app.database.pipeline.config import DAY_NAMES, MAX_GROVER_QUBITS, PipelineParams, SOURCES

# How each required UniTime group constraint is handled:
#  - SAME_STUDENTS / DIFF_TIME: "must not overlap". Against a committed class this removes slots (T4);
#    between two selected classes it becomes a student group (student_conflict rule).
#  - SPREAD: balances a course's sections across the week. UniTime scores it as a penalty even when
#    marked required, so it is an optimisation goal, not a feasibility rule; it is reported, not modelled.
#  - anything else (e.g. SAME_TIME): cannot be expressed, so linked classes are never selected together.
STUDENT_TYPES = {"SAME_STUDENTS", "DIFF_TIME"}
SOFT_TYPES = {"SPREAD"}

# Candidate time points: Monday-Friday, 07:30 to 17:00 every 30 minutes (UniTime slots are 5 minutes).
SEARCH_DAYS = range(5)
SEARCH_TIMES = range(90, 210, 6)
# Rarer links count more: only two instructors teach two classes still to schedule,
# while many classes share a room.
LINK_WEIGHT = {"lecturer": 9, "students": 3, "room": 1}
WINDOWS_TO_TRY = 60   # best windows (by a quick link count) that get the full greedy selection
SEEDS_PER_WINDOW = 3  # most connected classes tried as the starting point of the greedy selection

Pattern = tuple[str, int, int]  # (weekday mask, start slot, length in 5-minute slots)


def or_dates(masks: list[str]) -> str:
    if not masks:
        return ""
    width = max(len(m) for m in masks)
    return "".join("1" if any(m.ljust(width, "0")[i] == "1" for m in masks) else "0" for i in range(width))


def qubits_for(n_classes: int, n_slots: int) -> int:
    return n_classes * max(1, (n_slots - 1).bit_length())


def describe(pattern: Pattern) -> str:
    days, start, length = pattern
    return f"{day_names(days, short=True)} {hhmm(start)}-{hhmm(start + length)}"


class Source:
    """The cleaned tables, indexed the way the transform needs them."""

    def __init__(self, t: Tables) -> None:
        self.classes = {c["class_id"]: c for c in t["classes"]}
        self.free = sorted((cid for cid, c in self.classes.items() if c["committed"] == "false"), key=int)
        self.time_pref: dict[str, dict[Pattern, float]] = defaultdict(dict)
        for row in t["class_times"]:
            pattern = (row["days"], int(row["start"]), int(row["length"]))
            self.time_pref[row["class_id"]][pattern] = float(row["pref"])
        self.room_pref = {(r["class_id"], r["room_id"]): float(r["pref"]) for r in t["class_rooms"]}
        self.instructor = {}
        for row in t["class_instructors"]:
            self.instructor.setdefault(row["class_id"], row["instructor_id"])
        self.room = {}
        for row in t["solution_rooms"]:
            self.room.setdefault(row["class_id"], row["room_id"])
        self.real_time = {r["class_id"]: (r["days"], int(r["start"]), int(r["length"])) for r in t["solution_times"]}
        self.capacity = {r["room_id"]: int(r["capacity"]) for r in t["rooms"]}
        self.booking_time = {r["class_id"]: self.meeting_of(r) for r in t["room_bookings"] + t["instructor_bookings"]}
        self.room_bookings = defaultdict(list)
        for row in t["room_bookings"]:
            self.room_bookings[row["room_id"]].append(self.meeting_of(row))
        self.room_blocks = defaultdict(list)
        for row in t["room_blocks"]:
            self.room_blocks[(row["room_id"], row["department_id"])].append(
                Meeting(row["days"], int(row["start"]), int(row["length"])))
        self.instructor_bookings = defaultdict(list)
        for row in t["instructor_bookings"]:
            self.instructor_bookings[row["instructor_id"]].append(self.meeting_of(row))
        self.groups: dict[str, tuple[str, list[str], str]] = {}
        for row in t["group_constraints"]:
            kind, members, _ = self.groups.setdefault(row["group_key"], (row["type"], [], row["constraint_id"]))
            members.append(row["class_id"])

    @staticmethod
    def meeting_of(row: dict) -> Meeting:
        return Meeting(row["days"], int(row["start"]), int(row["length"]), row.get("dates", ""))

    def meeting(self, cid: str, pattern: Pattern) -> Meeting:
        """A class's meeting pattern, limited to the weeks the class runs."""
        return Meeting(*pattern, self.classes[cid]["dates"])


def run(log: StepLog, t: Tables, params: PipelineParams) -> dict:
    if qubits_for(params.n_classes, params.n_slots) > MAX_GROVER_QUBITS:
        raise ValueError(f"{params.n_classes} classes x {params.n_slots} slots needs "
                         f"{qubits_for(params.n_classes, params.n_slots)} qubits; the limit is {MAX_GROVER_QUBITS}.")
    s = Source(t)
    n_slots = params.n_slots

    # ---------------------------------------------------------- group constraints -> links
    student_groups_of: dict[str, list[str]] = defaultdict(list)
    shares_students: set[frozenset[str]] = set()
    inexpressible: set[frozenset[str]] = set()        # never select both
    blocked_by: dict[str, list[Meeting]] = defaultdict(list)  # committed classes that share students
    unsupported: set[str] = set()                     # inexpressible link to a committed class
    ignored_soft = 0
    for gid, (kind, members, _) in s.groups.items():
        if kind in SOFT_TYPES:
            ignored_soft += 1
            continue
        if kind in STUDENT_TYPES:
            for cid in members:
                student_groups_of[cid].append(gid)
        for a, b in combinations(members, 2):
            (shares_students if kind in STUDENT_TYPES else inexpressible).add(frozenset((a, b)))
            for mine, other in ((a, b), (b, a)):
                if s.classes[other]["committed"] == "true" and s.classes[mine]["committed"] == "false":
                    if kind in STUDENT_TYPES and other in s.booking_time:
                        blocked_by[mine].append(s.booking_time[other])
                    elif kind not in STUDENT_TYPES:
                        unsupported.add(mine)
    log.rule("T0 SPREAD constraints treated as an optimisation goal (not a feasibility rule) and not modelled",
             "group_constraints", ignored_soft)

    def links(a: str, b: str) -> list[str]:
        """The real reasons two classes may not share a slot."""
        kinds = []
        if a in s.instructor and s.instructor.get(a) == s.instructor.get(b):
            kinds.append("lecturer")
        if frozenset((a, b)) in shares_students:
            kinds.append("students")
        if s.room[a] == s.room[b]:
            kinds.append("room")
        return kinds

    # ---------------------------------------------------------- T1 eligible classes
    eligible = [cid for cid in s.free if cid not in unsupported and cid in s.room]
    multi_room = sum(1 for cid in eligible if sum(1 for (c, _) in s.room_pref if c == cid) > 1)
    log.rule("T1 class with an inexpressible hard link (e.g. SAME_TIME) to a committed class", "classes",
             len(s.free) - len(eligible))
    log.note(f"T1 eligible classes: {len(eligible)} ({multi_room} had several room options; "
             "each keeps the room Purdue really used)")
    link_of = {frozenset((a, b)): links(a, b) for a, b in combinations(eligible, 2)}
    link_of = {pair: kinds for pair, kinds in link_of.items() if kinds}

    def pair_links(a: str, b: str) -> list[str]:
        return link_of.get(frozenset((a, b)), [])

    def weight(a: str, b: str) -> int:
        return sum(LINK_WEIGHT[k] for k in pair_links(a, b))

    # ---------------------------------------------------------- T2 slots: one time point per slot
    def pattern_at(cid: str, day: int, time: int) -> Pattern | None:
        """The class's own pattern that covers this time point: Purdue's real one if it does,
        otherwise the most preferred (lowest UniTime preference), then the shortest."""
        covering = [p for p in s.time_pref[cid] if p[0][day] == "1" and p[1] <= time < p[1] + p[2]]
        if not covering:
            return None
        return min(covering, key=lambda p: (p != s.real_time.get(cid), s.time_pref[cid][p], p[2], p))

    def busy_room(cid: str, pattern: Pattern) -> bool:
        room, department = s.room[cid], s.classes[cid]["scheduler"]
        meeting = s.meeting(cid, pattern)
        bookings = s.room_bookings[room] + s.room_blocks[(room, department)]
        return any(meeting.overlaps(b) for b in bookings)

    def busy_lecturer(cid: str, pattern: Pattern) -> bool:
        meeting = s.meeting(cid, pattern)
        return any(meeting.overlaps(b) for b in s.instructor_bookings.get(s.instructor.get(cid), []))

    def busy_students(cid: str, pattern: Pattern) -> bool:
        meeting = s.meeting(cid, pattern)
        return any(meeting.overlaps(b) for b in blocked_by[cid])

    cover = {(cid, day, time): pattern_at(cid, day, time)
             for cid in eligible for day in SEARCH_DAYS for time in SEARCH_TIMES}

    def usable(cid: str, pattern: Pattern | None) -> bool:
        return pattern is not None and not (busy_room(cid, pattern) or busy_lecturer(cid, pattern)
                                             or busy_students(cid, pattern))

    can_use = {key: usable(key[0], pattern) for key, pattern in cover.items()}

    # quick score of every window: weighted links between classes that can use at least 2 of its slots
    linked_pairs = [(tuple(pair), sum(LINK_WEIGHT[k] for k in kinds)) for pair, kinds in link_of.items()]
    scored = []
    for day in SEARCH_DAYS:
        for window in combinations(SEARCH_TIMES, n_slots):
            choices = {cid: sum(can_use[(cid, day, time)] for time in window) for cid in eligible}
            score = sum(w for (a, b), w in linked_pairs if choices[a] >= 2 and choices[b] >= 2)
            linked = {c for (a, b), _ in linked_pairs if choices[a] >= 2 and choices[b] >= 2 for c in (a, b)}
            slots_in_use = sum(any(can_use[(c, day, time)] for c in linked) for time in window)
            scored.append((slots_in_use < n_slots, -score, day, window))  # windows with every slot in use first
    scored.sort()

    # ---------------------------------------------------------- T3 most connected feasible selection
    def sole_link_kinds(picked: list[str]) -> set[str]:
        """Link kinds that are the ONLY link of some pair: those constraints bind on their own
        (a pair with two links is already forbidden by the other rule)."""
        return {pair_links(a, b)[0] for a, b in combinations(picked, 2) if len(pair_links(a, b)) == 1}

    def selection_score(picked: list[str], patterns: dict, slots_of: dict, kinds: Counter) -> tuple:
        """Compare two selections, in this order:
        1. how many hard constraints bind: each link kind (lecturer, students, room) that is the ONLY
           link of some pair (otherwise another rule already forbids that pair), plus availability
           (some class cannot use some slot);
        2. goal "connected": the weighted number of real links (the most connected selection wins);
           goal "loose": the number of valid timetables (the loosest selection wins);
        3. how many classes Purdue really placed inside this window (the ground-truth check V5 covers more)."""
        availability = any(len(slots_of[c]) < n_slots for c in picked)
        placed = sum(1 for c in picked if s.real_time.get(c) in patterns[c])
        if params.goal == "loose":
            second = count_timetables(picked, slots_of)
        else:
            second = sum(LINK_WEIGHT[k] * n for k, n in kinds.items())
        return (len(sole_link_kinds(picked)) + availability, second, placed)

    def count_timetables(picked: list[str], slots_of: dict) -> int:
        """Number of clash-free timetables of the selected classes (only used for small selections)."""
        def count(i: int, slot_of: dict[str, int]) -> int:
            if i == len(picked):
                return 1
            total = 0
            for k in slots_of[picked[i]]:
                if all(slot_of[other] != k or not pair_links(picked[i], other) for other in slot_of):
                    slot_of[picked[i]] = k
                    total += count(i + 1, slot_of)
                    del slot_of[picked[i]]
            return total
        return count(0, {})

    best = None
    for _, _, day, window in scored[:WINDOWS_TO_TRY]:
        patterns = {cid: [cover[(cid, day, time)] for time in window] for cid in eligible}
        slots_of = {cid: [k for k, time in enumerate(window) if can_use[(cid, day, time)]] for cid in eligible}
        # each slot must be a different meeting of the class, and the class needs a real choice
        candidates = [cid for cid in eligible if len(slots_of[cid]) >= 2
                      and len({p for p in patterns[cid] if p}) == sum(p is not None for p in patterns[cid])]

        def slot_model_exact(a: str, b: str) -> bool:
            """For a linked pair: their real meetings overlap in the same slot (e.g. they also share
            weeks of the term) and never overlap across two different slots."""
            return all(s.meeting(a, pa).overlaps(s.meeting(b, pb)) == (k == j)
                       for k, pa in enumerate(patterns[a]) if pa
                       for j, pb in enumerate(patterns[b]) if pb)

        def feasible(picked: list[str]) -> bool:
            """Backtracking over the selected classes: is there at least one clash-free timetable?"""
            def place(i: int, slot_of: dict[str, int]) -> bool:
                if i == len(picked):
                    return True
                cid = picked[i]
                for k in slots_of[cid]:
                    if all(slot_of[other] != k or not pair_links(cid, other) for other in slot_of):
                        slot_of[cid] = k
                        if place(i + 1, slot_of):
                            return True
                        del slot_of[cid]
                return False
            return place(0, {})

        def can_add(picked: list[str], cid: str) -> bool:
            if any(frozenset((cid, other)) in inexpressible for other in picked):
                return False
            if any(sum(1 for other in picked if g in student_groups_of[other]) >= n_slots
                   for g in student_groups_of[cid]):
                return False  # more members of one student group than slots can never all be placed
            return all(slot_model_exact(cid, other) for other in picked if pair_links(cid, other))

        degree = {cid: sum(weight(cid, other) for other in candidates if other != cid) for cid in candidates}
        # start from the most connected classes, and from every class with a lecturer link (the rarest link)
        seeds = sorted(candidates, key=lambda c: (-degree[c], int(c)))[:SEEDS_PER_WINDOW]
        seeds += [c for c in candidates if c not in seeds
                  and any("lecturer" in pair_links(c, other) for other in candidates)]
        for seed in seeds:
            picked = [seed]
            while len(picked) < params.n_classes:
                options = [c for c in candidates if c not in picked and can_add(picked, c)]
                uncovered = {k for k in range(n_slots) if not any(k in slots_of[c] for c in picked)}
                if len(uncovered) >= params.n_classes - len(picked):
                    # few picks left: only take classes that bring an unused slot into play
                    options = [c for c in options if uncovered & set(slots_of[c])]
                # prefer a class that makes a new constraint bind, then the most links to the selection
                # (goal "loose": the fewest links and the most usable slots)
                direction = 1 if params.goal == "loose" else -1
                options.sort(key=lambda c: (-len(sole_link_kinds(picked + [c]) - sole_link_kinds(picked)),
                                            direction * sum(weight(c, other) for other in picked),
                                            -len(slots_of[c]) if params.goal == "loose" else -degree[c], int(c)))
                added = next((c for c in options if feasible(picked + [c])), None)
                if added is None:
                    break
                picked.append(added)
            if len(picked) < params.n_classes:
                continue
            if not all(any(k in slots_of[c] for c in picked) for k in range(n_slots)):
                continue  # a slot no selected class can use would only waste qubits
            kinds = Counter(k for a, b in combinations(picked, 2) for k in pair_links(a, b))
            score = selection_score(picked, patterns, slots_of, kinds)
            if best is None or score > best[0]:
                best = (score, day, window, sorted(picked, key=int), patterns, dict(kinds))
    if best is None:
        raise ValueError(f"No feasible set of {params.n_classes} linked classes found for {n_slots} slots.")
    _, day, window, picked, patterns, kinds = best
    log.note(f"T2 slots: {', '.join(f'{DAY_NAMES[day][:3]} {hhmm(time)}' for time in window)} "
             f"(each slot = the class's own meeting that covers this time point)")
    log.note(f"T3 selected classes: {', '.join(picked)}; real links inside the selection: "
             + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items())))

    # ---------------------------------------------------------- T4 availability
    room_ids = sorted({s.room[cid] for cid in picked}, key=int)
    instructor_ids = sorted({s.instructor[cid] for cid in picked if cid in s.instructor}, key=int)
    course_only_clashes = 0

    def blocked_slots(owner_classes: list[str], busy) -> set[int]:
        """Slots where EVERY selected class that could use this room/lecturer clashes with a booking."""
        blocked = set()
        for k in range(n_slots):
            users = [cid for cid in owner_classes if patterns[cid][k]]
            if users and all(busy(cid, patterns[cid][k]) for cid in users):
                blocked.add(k)
        return blocked

    room_blocked = {r: blocked_slots([c for c in picked if s.room[c] == r], busy_room) for r in room_ids}
    lecturer_blocked = {i: blocked_slots([c for c in picked if s.instructor.get(c) == i], busy_lecturer)
                        for i in instructor_ids}

    def course_slots(cid: str) -> list[int]:
        nonlocal course_only_clashes
        result = []
        for k, pattern in enumerate(patterns[cid]):
            if pattern is None or busy_students(cid, pattern):
                continue
            if busy_room(cid, pattern) and k not in room_blocked[s.room[cid]]:
                course_only_clashes += 1  # this class clashes, other classes in the room do not
                continue
            if busy_lecturer(cid, pattern) and k not in lecturer_blocked.get(s.instructor.get(cid), set()):
                course_only_clashes += 1
                continue
            result.append(k)
        return result

    classrooms = [{"id": f"R{room}", "name": f"Purdue room {room}", "capacity": s.capacity[room],
                   "available_slots": [k for k in range(n_slots) if k not in room_blocked[room]],
                   "source_room_id": room} for room in room_ids]
    lecturers: dict[str, dict] = {}
    for cid in picked:
        if cid in s.instructor:
            instructor = s.instructor[cid]
            lecturers.setdefault(f"I{instructor}", {
                "id": f"I{instructor}", "name": f"Instructor {instructor}",
                "available_slots": [k for k in range(n_slots) if k not in lecturer_blocked[instructor]],
                "source_instructor_id": instructor})
        else:
            # Missing value: a placeholder per class. One shared "unknown" lecturer would
            # invent clashes that do not exist in reality.
            lecturers[f"NA{cid}"] = {"id": f"NA{cid}", "name": f"No instructor listed (class {cid})",
                                     "available_slots": list(range(n_slots)), "source_instructor_id": None}

    # ---------------------------------------------------------- T5 encoding
    courses = []
    for n, cid in enumerate(picked, start=1):
        item = s.classes[cid]
        own = [p for p in patterns[cid] if p]
        lengths = Counter(p[2] for p in own)
        courses.append({
            "id": f"C{n}",
            "name": f"Class {cid} (subpart {item['subpart']}, {item['class_limit'] or '?'} seats)",
            "lecturer_id": f"I{s.instructor[cid]}" if cid in s.instructor else f"NA{cid}",
            "classroom_id": f"R{s.room[cid]}",
            "duration": round(lengths.most_common(1)[0][0] * 5 / 60),
            "available_slots": course_slots(cid),
            "meetings": [describe(p) if p else None for p in patterns[cid]],
            # UniTime preference of each slot's meeting (negative = preferred, positive = discouraged)
            "time_prefs": [s.time_pref[cid][p] if p else None for p in patterns[cid]],
            "room_pref": s.room_pref.get((cid, s.room[cid]), 0.0),
            "source_class_id": cid,
            "teaching_days": item["dates"].count("1"),  # days in the term this class meets
        })
    log.rule("T4 slot clashes with a booking for this class only (kept as course availability)",
             "classes", course_only_clashes)
    course_of = {c["source_class_id"]: c["id"] for c in courses}
    student_groups = []
    for gid, (kind, members, source_id) in sorted(s.groups.items(), key=lambda g: int(g[0][1:])):
        inside = [course_of[m] for m in members if m in course_of]
        if kind in STUDENT_TYPES and len(inside) >= 2:
            student_groups.append({"id": gid.upper(), "course_ids": inside,
                                   "label": f"UniTime {kind} (constraint #{gid[1:]} in file, source id {source_id})"})
    log.note(f"T3b student groups: {len(student_groups)} "
             + ", ".join(f"{g['id']} = {{{', '.join(g['course_ids'])}}}" for g in student_groups))

    time_slots = []
    for k, time in enumerate(window):
        used = [patterns[cid][k] for cid in picked if patterns[cid][k]]
        time_slots.append({"id": k, "name": f"{DAY_NAMES[day][:3]} {hhmm(time)}", "day": DAY_NAMES[day],
                           "start_time": hhmm(min(p[1] for p in used)) if used else hhmm(time),
                           "end_time": hhmm(max(p[1] + p[2] for p in used)) if used else hhmm(time)})
    reference = {}
    for course in courses:
        cid = course["source_class_id"]
        matches = [k for k, p in enumerate(patterns[cid]) if p and p == s.real_time.get(cid)]
        reference[course["id"]] = matches[0] if matches else None
    real_lecturers = sum(1 for item in lecturers.values() if item["source_instructor_id"])
    log.note(f"T5 result: {len(courses)} courses, {len(time_slots)} slots, {len(classrooms)} rooms, "
             f"{len(lecturers)} lecturers ({real_lecturers} real), {qubits_for(len(courses), len(time_slots))} qubits")

    return {
        "dataset": {
            "id": f"unitime-pu-fal07-cs-{len(courses)}x{len(time_slots)}",
            "name": "UniTime pu-fal07-cs (Purdue CS, Fall 2007), most connected real subproblem",
            "description": "Real classes, rooms, instructors, student links, meeting times and preferences from "
                           "the UniTime course timetabling benchmark, cleaned and reduced by "
                           "backend/app/database/pipeline.",
            "source_term": "2007Fal",
            "source_classes_total": len(s.classes),
            "source_classes_to_schedule": len(s.free),
        },
        "provenance": {
            "sources": [{"url": src.url, "sha256": src.sha256} for src in SOURCES],
            "pipeline": "python -m backend.app.database.pipeline",
            "params": {"classes": params.n_classes, "slots": params.n_slots},
            "slot_rule": "slot k = the class's own meeting pattern covering the time point of slot k",
            "department_id": s.classes[picked[0]]["scheduler"],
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
