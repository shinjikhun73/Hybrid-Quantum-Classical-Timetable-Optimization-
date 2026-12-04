"""Step 3 - Clean: apply explicit, counted cleaning rules to the extracted tables.

Each rule is a small function that returns how many rows it changed, so the report shows
exactly what happened to the data. Order matters: types are fixed first, then duplicates,
then broken references, then the domain rules that depend on clean values.

  C1  types and formats      drop rows whose numbers, day masks or week masks are malformed
  C2  duplicates             drop exact duplicate rows (same key); report reused source ids
  C3  referential integrity  drop rows that point to a room/class/offering that does not exist
  C4  missing values         impute UniTime defaults; flag (not invent) missing instructors
  C5  prohibited options     drop time/room options with a prohibited preference
  C6  room capacity          drop room options too small for the class limit
  C7  room sharing           turn each room's sharing pattern into blocked times for our department
  C8  committed classes      turn already-fixed classes into room and instructor bookings
  C9  unschedulable classes  drop free classes left with no time or no room option
  C10 constraints            keep required (hard) group constraints, drop soft preferences
  C11 reference solution     keep Purdue's real placement only where it matches a valid option
"""
from __future__ import annotations

import math
import re
from collections import defaultdict

from backend.app.database.pipeline.common import Meeting, Row, StepLog, Tables, day_names, hhmm, write_tables
from backend.app.database.pipeline.config import CLEANED_DIR, PROHIBITED_PREF, SLOTS_PER_DAY

DAYS_RE = re.compile(r"^[01]{7}$")
DATES_RE = re.compile(r"^[01]+$")


# ---------------------------------------------------------------- generic rules

def keep(log: StepLog, tables: Tables, table: str, rule: str, predicate) -> None:
    before = tables[table]
    tables[table] = [row for row in before if predicate(row)]
    log.rule(rule, table, len(before) - len(tables[table]))


def is_int(value: str, minimum: int | None = None) -> bool:
    try:
        number = int(value)
    except ValueError:
        return False
    return minimum is None or number >= minimum


def is_float(value: str) -> bool:
    try:
        float(value)
        return True
    except ValueError:
        return False


def dedupe(log: StepLog, tables: Tables, table: str, key: tuple[str, ...]) -> None:
    seen, rows = set(), []
    for row in tables[table]:
        signature = tuple(row[column] for column in key)
        if signature not in seen:
            seen.add(signature)
            rows.append(row)
    log.rule(f"C2 duplicate rows on ({', '.join(key)}) removed", table, len(tables[table]) - len(rows))
    tables[table] = rows


def prohibited(pref: str) -> bool:
    return pref.upper() == "P" or (is_float(pref) and float(pref) >= PROHIBITED_PREF)


# ---------------------------------------------------------------- the cleaning steps

def c1_types(log: StepLog, t: Tables) -> None:
    keep(log, t, "rooms", "C1 room id or capacity is not a non-negative integer",
         lambda r: is_int(r["room_id"]) and is_int(r["capacity"], 0))
    keep(log, t, "classes", "C1 class id is not an integer, or dates is not a 0/1 week mask",
         lambda r: is_int(r["class_id"]) and bool(DATES_RE.match(r["dates"])))
    keep(log, t, "classes", "C1 classLimit present but not a non-negative integer",
         lambda r: r["class_limit"] == "" or is_int(r["class_limit"], 0))
    keep(log, t, "class_times", "C1 days is not a 7-day 0/1 mask with at least one day",
         lambda r: bool(DAYS_RE.match(r["days"])) and "1" in r["days"])
    keep(log, t, "class_times", "C1 start/length not integers inside the 288-slot day",
         lambda r: is_int(r["start"], 0) and is_int(r["length"], 1) and int(r["start"]) + int(r["length"]) <= SLOTS_PER_DAY)
    keep(log, t, "class_rooms", "C1 room id is not an integer", lambda r: is_int(r["room_id"]))
    keep(log, t, "solution_times", "C1 malformed solution time",
         lambda r: bool(DAYS_RE.match(r["days"])) and is_int(r["start"], 0) and is_int(r["length"], 1))
    keep(log, t, "student_offerings", "C1 weight is not a number",
         lambda r: is_float(r["weight"]))
    for row in t["classes"]:
        row["committed"] = "true" if row["committed"].lower() == "true" else "false"


def c2_duplicates(log: StepLog, t: Tables) -> None:
    dedupe(log, t, "rooms", ("room_id",))
    dedupe(log, t, "classes", ("class_id",))
    dedupe(log, t, "class_times", ("class_id", "days", "start", "length"))
    dedupe(log, t, "class_rooms", ("class_id", "room_id"))
    dedupe(log, t, "class_instructors", ("class_id", "instructor_id"))
    dedupe(log, t, "group_constraints", ("group_key", "class_id"))
    reused = defaultdict(set)
    for row in t["group_constraints"]:
        reused[row["constraint_id"]].add(row["group_key"])
    log.rule("C2 source constraint id shared by several different constraints (kept apart by group_key)",
             "group_constraints", sum(len(keys) for keys in reused.values() if len(keys) > 1))
    dedupe(log, t, "student_offerings", ("student_id", "offering_id"))
    dedupe(log, t, "solution_times", ("class_id",))
    dedupe(log, t, "solution_rooms", ("class_id", "room_id"))


def c3_references(log: StepLog, t: Tables) -> None:
    rooms = {r["room_id"] for r in t["rooms"]}
    classes = {c["class_id"] for c in t["classes"]}
    offerings = {c["offering"] for c in t["classes"] if c["offering"]}
    keep(log, t, "room_sharing", "C3 room does not exist", lambda r: r["room_id"] in rooms)
    keep(log, t, "class_rooms", "C3 room or class does not exist", lambda r: r["room_id"] in rooms and r["class_id"] in classes)
    for table in ("class_times", "class_instructors", "group_constraints", "solution_times", "solution_rooms"):
        keep(log, t, table, "C3 class does not exist", lambda r: r["class_id"] in classes)
    keep(log, t, "solution_rooms", "C3 room does not exist", lambda r: r["room_id"] in rooms)
    keep(log, t, "student_offerings", "C3 offering is not taught by any class in this problem",
         lambda r: r["offering_id"] in offerings)


def c4_missing(log: StepLog, t: Tables) -> None:
    instructors = {r["class_id"] for r in t["class_instructors"] if r["instructor_id"]}
    counts = defaultdict(int)
    for row in t["classes"]:
        if row["room_to_limit_ratio"] == "":
            row["room_to_limit_ratio"] = "1.0"  # UniTime default
            counts["ratio"] += 1
        if row["nr_rooms"] == "":
            row["nr_rooms"] = "1"  # UniTime default: one room per class
            counts["nr_rooms"] += 1
        row["has_instructor"] = "true" if row["class_id"] in instructors else "false"
        counts["no_instructor"] += row["has_instructor"] == "false" and row["committed"] == "false"
        counts["no_limit_free"] += row["class_limit"] == "" and row["committed"] == "false"
    for row in t["class_times"] + t["class_rooms"]:
        if row["pref"] == "":
            row["pref"] = "0"
            counts["pref"] += 1
    log.rule("C4 missing roomToLimitRatio imputed with the UniTime default 1.0", "classes", counts["ratio"])
    log.rule("C4 missing nrRooms imputed with the UniTime default 1", "classes", counts["nr_rooms"])
    log.rule("C4 missing time/room preference imputed as 0 (neutral)", "class_times+class_rooms", counts["pref"])
    log.rule("C4 classes to schedule with no instructor listed (flagged has_instructor=false, not imputed)",
             "classes", counts["no_instructor"])
    if counts["no_limit_free"]:
        log.warn(f"{counts['no_limit_free']} classes to schedule have no classLimit; room capacity cannot be checked for them")
    keep(log, t, "class_instructors", "C4 empty instructor id", lambda r: r["instructor_id"] != "")


def c5_prohibited(log: StepLog, t: Tables) -> None:
    keep(log, t, "class_times", "C5 prohibited time preference", lambda r: not prohibited(r["pref"]))
    keep(log, t, "class_rooms", "C5 prohibited room preference", lambda r: not prohibited(r["pref"]))


def c6_capacity(log: StepLog, t: Tables) -> None:
    capacity = {r["room_id"]: int(r["capacity"]) for r in t["rooms"]}
    classes = {c["class_id"]: c for c in t["classes"]}

    def fits(row: Row) -> bool:
        item = classes[row["class_id"]]
        if item["committed"] == "true" or item["class_limit"] == "":
            return True  # committed placements are facts, not options to filter
        needed = math.ceil(int(item["class_limit"]) * float(item["room_to_limit_ratio"]))
        return capacity[row["room_id"]] >= needed

    keep(log, t, "class_rooms", "C6 room capacity below classLimit x roomToLimitRatio", fits)


def c7_room_sharing(log: StepLog, t: Tables) -> None:
    """A sharing pattern has one character per `unit` slots across the week (Mon 00:00 first).
    The character is the free-for-all value, the not-available value, or the index of the
    department that owns the room at that time. Another department's time is blocked for us."""
    departments = sorted({c["scheduler"] for c in t["classes"] if c["committed"] == "false" and c["scheduler"]})
    blocks = []
    for share in t["room_sharing"]:
        unit = int(share["unit"])
        per_day = SLOTS_PER_DAY // unit
        owners = dict(pair.split("=") for pair in share["departments"].split(";") if pair)
        for department in departments:
            for index, value in enumerate(share["pattern"]):
                if value == share["free_value"] or owners.get(value) == department:
                    continue
                reason = "not available" if value == share["not_available_value"] else f"department {owners.get(value, value)}"
                day, start = divmod(index, per_day)
                previous = blocks[-1] if blocks else None
                days = "".join("1" if i == day else "0" for i in range(7))
                if (previous and previous["room_id"] == share["room_id"] and previous["department_id"] == department
                        and previous["days"] == days and previous["reason"] == reason
                        and int(previous["start"]) + int(previous["length"]) == start * unit):
                    previous["length"] = str(int(previous["length"]) + unit)  # merge consecutive blocks
                else:
                    blocks.append({"room_id": share["room_id"], "department_id": department, "days": days,
                                   "start": str(start * unit), "length": str(unit), "reason": reason})
    for block in blocks:
        start, length = int(block["start"]), int(block["length"])
        block["when"] = f"{day_names(block['days'])} {hhmm(start)}-{hhmm(start + length)}"
    t["room_blocks"] = blocks
    log.rule("C7 room sharing pattern converted to blocked periods for our department(s)", "room_blocks", len(blocks))


def c8_committed(log: StepLog, t: Tables) -> None:
    classes = {c["class_id"]: c for c in t["classes"]}
    committed = {cid for cid, c in classes.items() if c["committed"] == "true"}
    times = defaultdict(list)
    for row in t["class_times"]:
        times[row["class_id"]].append(row)
    rooms = defaultdict(list)
    for row in t["class_rooms"]:
        rooms[row["class_id"]].append(row)
    instructors = defaultdict(list)
    for row in t["class_instructors"]:
        instructors[row["class_id"]].append(row["instructor_id"])

    room_bookings, instructor_bookings, broken = [], [], 0
    for cid in sorted(committed, key=int):
        options = times[cid]
        chosen = [r for r in options if r["solution"] == "true"] or (options if len(options) == 1 else [])
        if len(chosen) != 1:
            broken += 1
            continue
        when = {"days": chosen[0]["days"], "start": chosen[0]["start"], "length": chosen[0]["length"],
                "dates": classes[cid]["dates"]}
        booked_rooms = [r["room_id"] for r in rooms[cid] if r["solution"] == "true"] or [r["room_id"] for r in rooms[cid]]
        room_bookings += [{"class_id": cid, "room_id": room, **when} for room in booked_rooms]
        instructor_bookings += [{"class_id": cid, "instructor_id": i, **when} for i in instructors[cid]]
    if broken:
        log.warn(f"{broken} committed classes have no single chosen time and were not turned into bookings")
    t["room_bookings"] = room_bookings
    t["instructor_bookings"] = instructor_bookings
    log.rule("C8 committed classes turned into room bookings (rooms already taken)", "room_bookings", len(room_bookings))
    log.rule("C8 committed classes turned into instructor bookings (instructors already busy)",
             "instructor_bookings", len(instructor_bookings))
    # The option tables now describe only the classes we still have to schedule.
    for table in ("class_times", "class_rooms", "class_instructors"):
        keep(log, t, table, "C8 row belongs to a committed class (moved to bookings)",
             lambda r: r["class_id"] not in committed)


def c9_unschedulable(log: StepLog, t: Tables) -> None:
    with_time = {r["class_id"] for r in t["class_times"]}
    with_room = {r["class_id"] for r in t["class_rooms"]}
    keep(log, t, "classes", "C9 class to schedule has no time option or no room option left",
         lambda c: c["committed"] == "true" or (c["class_id"] in with_time
                                                 and (c["nr_rooms"] == "0" or c["class_id"] in with_room)))
    classes = {c["class_id"] for c in t["classes"]}
    for table in ("class_times", "class_rooms", "class_instructors"):
        keep(log, t, table, "C9 class was dropped as unschedulable", lambda r: r["class_id"] in classes)


def c10_constraints(log: StepLog, t: Tables) -> None:
    keep(log, t, "group_constraints", "C10 soft (preference) group constraint dropped; only required ones are hard rules",
         lambda r: r["pref"] in ("R", "P"))
    size = defaultdict(int)
    for row in t["group_constraints"]:
        size[row["group_key"]] += 1
    keep(log, t, "group_constraints", "C10 constraint with fewer than two classes left",
         lambda r: size[r["group_key"]] >= 2)


def c11_solution(log: StepLog, t: Tables) -> None:
    classes = {c["class_id"] for c in t["classes"]}
    # Free classes: the real time must still be one of the cleaned options.
    # Committed classes: the real time must be the one their booking was built from.
    allowed = {(r["class_id"], r["days"], r["start"], r["length"])
               for r in t["class_times"] + t["room_bookings"] + t["instructor_bookings"]}
    keep(log, t, "solution_times", "C11 class missing, or its real time is not one of its cleaned options",
         lambda r: r["class_id"] in classes and (r["class_id"], r["days"], r["start"], r["length"]) in allowed)
    keep(log, t, "solution_rooms", "C11 class missing", lambda r: r["class_id"] in classes)


def add_readable_columns(t: Tables) -> None:
    """Human-readable copies of the coded time columns (the coded ones stay for computation)."""
    classes = {c["class_id"]: c for c in t["classes"]}
    for row in t["class_times"]:
        start, length = int(row["start"]), int(row["length"])
        row["day_names"] = day_names(row["days"])
        row["start_time"] = hhmm(start)
        row["end_time"] = hhmm(start + length - int(row["break_time"] or 0) // 5)
        row["teaching_days"] = str(classes[row["class_id"]]["dates"].count("1"))


def run(log: StepLog, tables: Tables) -> Tables:
    t = {name: [dict(row) for row in rows] for name, rows in tables.items()}  # never modify step 2's tables
    before = {name: len(rows) for name, rows in t.items()}
    for step in (c1_types, c2_duplicates, c3_references, c4_missing, c5_prohibited, c6_capacity,
                 c7_room_sharing, c8_committed, c9_unschedulable, c10_constraints, c11_solution):
        step(log, t)
    add_readable_columns(t)
    write_tables(t, CLEANED_DIR)
    free = sum(c["committed"] == "false" for c in t["classes"])
    log.note(f"Classes after cleaning: {len(t['classes'])} ({free} to schedule, {len(t['classes']) - free} committed)")
    for name, rows in t.items():
        log.note(f"{name}: {before.get(name, 0):,} -> {len(rows):,} rows")
    return t
