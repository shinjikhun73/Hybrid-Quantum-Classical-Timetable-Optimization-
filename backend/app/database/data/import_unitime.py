"""Turn a real UniTime course timetabling dataset into a small seed file for this project.

Source data: UniTime benchmark data sets (Purdue University, Fall 2007),
https://www.unitime.org/uct_datasets.php, XML format v2.4
(https://www.unitime.org/uct_dataformat_v24.php).

The full Purdue problem is far too large for a Grover simulation, so this script
cuts out a small REAL subproblem and writes it in the same JSON shape as
timetable_seed.json:

1. Time slots: N real meeting times on one weekday (2-hour lab blocks that do
   not overlap each other), e.g. Friday 07:30, 09:30, 11:30, 13:30.
2. Courses: real classes whose ONLY allowed room is a single lab room, so two
   classes in the same room can never share a slot (real classroom conflict).
   Classes are taken from the rooms that are busiest in that window.
3. Course availability: each class keeps only the real time options UniTime
   allows for it, minus times blocked by a committed (already fixed) class that
   shares its students (required SAME_STUDENTS / DIFF_TIME constraints).
4. Lecturers: the real instructor id when the data has one. Many lab sections
   have no instructor listed; each of those gets its own placeholder lecturer,
   so no fake lecturer clash is created.
5. Rooms: real capacity; slots taken by committed classes are removed from the
   room's availability.
6. Reference solution: where Purdue actually placed each class (from the
   -cs "committed solution" file), so results can be checked against reality.

Usage (from the repository root):
    python -m backend.app.database.data.import_unitime pu-fal07-cs.xml \
        --solution pu-fal07-cs-cs.xml --classes 8 --slots 4

Size limit: the backend Grover simulator accepts at most 16 qubits (65,536 states,
MAX_STATES in algorithms/grover.py). Qubits = classes x ceil(log2(slots)), so
8 classes x 4 slots (16 qubits) is the largest default-shaped problem it can run.
"""
from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FULL_DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MINUTES_PER_SLOT = 5  # UniTime uses 288 five-minute slots per day
MAX_GROVER_QUBITS = 16  # keep in sync with MAX_STATES = 65_536 in backend/app/algorithms/grover.py


# ---------------------------------------------------------------- helpers

def time_key(t: ET.Element) -> tuple[str, int, int]:
    return (t.get("days", ""), int(t.get("start", 0)), int(t.get("length", 0)))


def overlaps(a: tuple[str, int, int], b: tuple[str, int, int]) -> bool:
    """Two UniTime meetings overlap when they share a day and their minutes intersect."""
    share_day = any(x == y == "1" for x, y in zip(a[0], b[0]))
    return share_day and a[1] < b[1] + b[2] and b[1] < a[1] + a[2]


def hhmm(slot_index: int) -> str:
    minutes = slot_index * MINUTES_PER_SLOT
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def day_name(days: str, full: bool = False) -> str:
    names = FULL_DAY_NAMES if full else DAY_NAMES
    return "+".join(names[i] for i, bit in enumerate(days) if bit == "1")


def read_solution(path: str | None) -> dict[str, tuple[str, int, int]]:
    if not path:
        return {}
    placed = {}
    for c in ET.parse(path).getroot().find("classes").findall("class"):
        chosen = next((t for t in c.findall("time") if t.get("solution") == "true"), None)
        if chosen is not None:
            placed[c.get("id")] = time_key(chosen)
    return placed


# ---------------------------------------------------------------- main logic

def build_subproblem(xml_path: str, solution_path: str | None, n_classes: int, n_slots: int) -> dict:
    root = ET.parse(xml_path).getroot()
    all_classes = root.find("classes").findall("class")
    by_id = {c.get("id"): c for c in all_classes}
    rooms = {r.get("id"): r for r in root.find("rooms").findall("room")}
    solution = read_solution(solution_path)

    free = [c for c in all_classes if c.get("committed") != "true"]
    committed = [c for c in all_classes if c.get("committed") == "true"]

    # Classes that must not overlap a given class (required student/time constraints).
    must_not_overlap: dict[str, set[str]] = defaultdict(set)
    for g in root.find("groupConstraints").findall("constraint"):
        if g.get("pref") == "R" and g.get("type") in {"SAME_STUDENTS", "DIFF_TIME"}:
            ids = [x.get("id") for x in g.findall("class")]
            for a, b in combinations(ids, 2):
                must_not_overlap[a].add(b)
                must_not_overlap[b].add(a)

    # Candidate classes: single allowed room, at least one time option.
    single_room = [c for c in free if len(c.findall("room")) == 1 and c.findall("time")]

    # Candidate slot windows: n_slots consecutive, non-overlapping options on one day.
    options = sorted({time_key(t) for c in single_room for t in c.findall("time")
                      if t.get("days", "").count("1") == 1})
    # Group by (day, length) so a window holds meetings of one length, e.g. 2-hour labs.
    by_day: dict[tuple[str, int], list[tuple[str, int, int]]] = defaultdict(list)
    for opt in options:
        by_day[(opt[0], opt[2])].append(opt)

    best = None
    for day, day_opts in by_day.items():
        day_opts.sort(key=lambda o: o[1])
        for i in range(len(day_opts) - n_slots + 1):
            window = day_opts[i:i + n_slots]
            if any(overlaps(a, b) for a, b in combinations(window, 2)):
                continue
            # Score: classes whose real (Purdue) placement is in this window, per room.
            per_room = Counter(c.find("room").get("id") for c in single_room
                               if solution.get(c.get("id")) in window)
            score = sum(min(v, n_slots) for v in per_room.values() if v >= 2)
            if best is None or score > best[0]:
                best = (score, window)
    if best is None:
        raise SystemExit("No set of non-overlapping time slots found")
    window = best[1]

    # Pick classes: busiest rooms first, preferring classes Purdue placed in this window.
    def allowed_slots(c: ET.Element) -> list[int]:
        own = {time_key(t) for t in c.findall("time")}
        blocked = {time_key(by_id[o].find("time")) for o in must_not_overlap.get(c.get("id"), ())
                   if o in by_id and by_id[o].get("committed") == "true"}
        return [i for i, slot in enumerate(window)
                if slot in own and not any(overlaps(slot, b) for b in blocked)]

    candidates = [c for c in single_room if allowed_slots(c)]
    # Avoid two picked classes that are linked by a student constraint (not modelled by the solvers).
    room_groups: dict[str, list[ET.Element]] = defaultdict(list)
    for c in candidates:
        room_groups[c.find("room").get("id")].append(c)
    ordered_rooms = sorted(room_groups, key=lambda r: -sum(solution.get(c.get("id")) in window
                                                          for c in room_groups[r]))
    picked: list[ET.Element] = []
    per_room_cap = max(2, n_slots)  # enough classes per room to create real clashes
    for room_id in ordered_rooms:
        group = sorted(room_groups[room_id], key=lambda c: (solution.get(c.get("id")) not in window,
                                                            int(c.get("id"))))
        taken = 0
        for c in group:
            if len(picked) == n_classes or taken == per_room_cap:
                break
            if any(p.get("id") in must_not_overlap.get(c.get("id"), ()) for p in picked):
                continue
            picked.append(c)
            taken += 1
        if len(picked) == n_classes:
            break

    # ------------------------------------------------ build the seed JSON
    time_slots = [{"id": i, "name": f"{day_name(s[0])} {hhmm(s[1])}",
                   "start_time": hhmm(s[1]), "end_time": hhmm(s[1] + s[2]),
                   "day": day_name(s[0], full=True)} for i, s in enumerate(window)]

    lecturers, courses = {}, []
    for n, c in enumerate(picked, start=1):
        cid = c.get("id")
        instructors = [i.get("id") for i in c.findall("instructor")]
        if instructors:
            lid = f"I{instructors[0]}"
            busy = [time_key(k.find("time")) for k in committed
                    if any(i.get("id") == instructors[0] for i in k.findall("instructor"))]
            free_slots = [i for i, s in enumerate(window) if not any(overlaps(s, b) for b in busy)]
            lecturers.setdefault(lid, {"id": lid, "name": f"Instructor {instructors[0]}",
                                       "available_slots": free_slots})
        else:
            lid = f"NA{cid}"
            lecturers[lid] = {"id": lid, "name": f"No instructor listed (class {cid})",
                              "available_slots": list(range(len(window)))}
        courses.append({
            "id": f"C{n}",
            "name": f"Purdue CS class {cid} (offering {c.get('offering') or '-'}, limit {c.get('classLimit')})",
            "unitime_class_id": cid,
            "lecturer_id": lid,
            "classroom_id": f"R{c.find('room').get('id')}",
            "available_slots": allowed_slots(c),
        })

    classrooms = []
    for rid in sorted({c.find("room").get("id") for c in picked}, key=int):
        booked = [time_key(k.find("time")) for k in committed
                  if any(r.get("id") == rid for r in k.findall("room"))]
        classrooms.append({"id": f"R{rid}", "name": f"Purdue room {rid}",
                           "capacity": int(rooms[rid].get("capacity", 0)),
                           "available_slots": [i for i, s in enumerate(window)
                                               if not any(overlaps(s, b) for b in booked)]})

    reference = {}
    for course in courses:
        placed = solution.get(course["unitime_class_id"])
        reference[course["id"]] = window.index(placed) if placed in window else None

    return {
        "dataset": {
            "id": f"unitime-{Path(xml_path).stem}-{len(courses)}x{len(window)}",
            "name": f"UniTime {root.get('term')} {Path(xml_path).stem} (real Purdue data, subproblem)",
            "description": ("Real subproblem cut from the UniTime course timetabling benchmark "
                            "(Purdue University). Source: https://www.unitime.org/uct_datasets.php"),
            "source_term": root.get("term"),
            "source_classes_total": len(all_classes),
        },
        "lecturers": list(lecturers.values()),
        "classrooms": classrooms,
        "time_slots": time_slots,
        "courses": courses,
        "constraints": {"lecturer_conflict": True, "classroom_conflict": True,
                        "lecturer_availability": True, "one_slot_per_course": True},
        # Purdue's real slot for each course (None = Purdue used a time outside this window).
        "reference_solution": reference,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("xml", help="UniTime input file, e.g. pu-fal07-cs.xml")
    parser.add_argument("--solution", help="UniTime committed solution, e.g. pu-fal07-cs-cs.xml")
    parser.add_argument("--classes", type=int, default=8, help="number of classes (default 8)")
    parser.add_argument("--slots", type=int, default=4, help="number of time slots (default 4)")
    parser.add_argument("--out", default=str(Path(__file__).parent / "unitime_seed.json"))
    args = parser.parse_args()

    data = build_subproblem(args.xml, args.solution, args.classes, args.slots)
    Path(args.out).write_text(json.dumps(data, indent=2), encoding="utf-8")
    bits = max(1, (len(data["time_slots"]) - 1).bit_length())
    qubits = len(data["courses"]) * bits
    print(f"Wrote {args.out}")
    print(f"  {len(data['courses'])} real classes, {len(data['time_slots'])} slots "
          f"({', '.join(s['name'] for s in data['time_slots'])})")
    print(f"  {len(data['classrooms'])} rooms, {len(data['lecturers'])} lecturers")
    print(f"  qubits: {qubits}, search space: {2 ** qubits:,}")
    if qubits > MAX_GROVER_QUBITS:
        print(f"  WARNING: {qubits} qubits is above the Grover simulator limit of {MAX_GROVER_QUBITS}; "
              "brute force and backtracking will run, Grover will be rejected. "
              "Use fewer --classes or --slots.")


if __name__ == "__main__":
    main()
