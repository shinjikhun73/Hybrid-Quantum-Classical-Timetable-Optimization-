"""The one cost function every solver uses: brute force, branch-and-bound, GAS and QAOA.

A timetable is one slot index per course (the same order and encoding as engine/encoder.py:
2 bits per course for 4 slots). Its cost is a sum of TERMS. A term says:

    "add `weight` if course i is in slot s (and course j is in slot t)".

Hard terms (weight P, the penalty), one family per hard constraint:
  lecturer_conflict   two courses with the same lecturer in the same slot   [i=s][j=s]
  room_conflict       two courses in the same room in the same slot         [i=s][j=s]
  student_conflict    two courses that share students in the same slot      [i=s][j=s]
  availability        a course or its lecturer cannot use the slot          [i=s]
  room_availability   the course's room cannot be used in the slot          [i=s]
  unused_encoding     a bit pattern that is not a real slot (only if slots < 2^bits)  [i=s]

Soft terms (small integers): the course's real UniTime time preference for the slot.

P is larger than the sum of all soft weights, so any valid timetable is cheaper than any
invalid one:  valid  <=>  cost < P  (tests check this against engine/validator.py).

The same term list is used to build the quantum oracle and the QAOA cost layer, so the
classical and quantum solvers optimise exactly the same function.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import combinations

from backend.app.engine.allocate import allocate_rooms
from backend.app.engine.encoder import bits_per_course
from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import ProblemConfiguration, ScheduleAssignment, Timetable

HARD_KINDS = ("lecturer_conflict", "room_conflict", "student_conflict",
              "availability", "room_availability", "unused_encoding")
SOFT_KIND = "time_preference"


@dataclass(frozen=True)
class CostTerm:
    """Add `weight` when every (course index, slot index) condition holds."""
    conditions: tuple[tuple[int, int], ...]
    weight: int
    kind: str


@dataclass
class CostModel:
    """All cost terms of one problem, plus the numbers the solvers need."""
    num_courses: int
    num_slots: int          # real time slots
    bits: int               # qubits per course
    penalty: int            # P
    terms: list[CostTerm]
    # Lookup tables built from the terms (see _build_tables): only for speed.
    unary: list[list[int]] = field(init=False, repr=False)
    pairs: dict[tuple[int, int], list[list[int]]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.unary, self.pairs = _build_tables(self)

    @property
    def num_codes(self) -> int:
        """Bit patterns per course (4 for 2 qubits)."""
        return 1 << self.bits

    @property
    def num_qubits(self) -> int:
        return self.num_courses * self.bits

    @property
    def max_cost(self) -> int:
        """An upper bound on any cost, without listing timetables (used to size the oracle's cost
        register): each course is in ONE slot, so take its worst single-course cost, plus the
        worst cost of every course pair."""
        worst_courses = sum(max(row) for row in self.unary)
        worst_pairs = sum(max(max(row) for row in table) for table in self.pairs.values())
        return worst_courses + worst_pairs


def preference_level(pref: float) -> int:
    """Turn a UniTime preference into a small integer level, keeping its sign.

    UniTime strengths grow by about x4 per step, so the level is 1 + floor(log4 |pref|):
        0 -> 0,   1..3 -> 1,   4..15 -> 2,   16..63 -> 3,   64.. -> 4
    Negative = preferred, positive = discouraged.
    """
    if pref == 0:
        return 0
    size, level = abs(pref), 1
    while size >= 4:
        size /= 4
        level += 1
    return level if pref > 0 else -level


def soft_weights(configuration: ProblemConfiguration, num_codes: int) -> list[list[int]]:
    """For each course and slot code: its preference level minus the course's best level,
    so the best slot of every course costs 0 and all weights are small non-negative integers.
    Slots without a preference (no real meeting there, or no preference data) cost 0."""
    weights = []
    slot_ids = [slot.id for slot in configuration.time_slots]
    for course in configuration.courses:
        levels = {k: preference_level(course.time_prefs[slot_id])
                  for k, slot_id in enumerate(slot_ids) if slot_id in course.time_prefs}
        best = min(levels.values(), default=0)
        weights.append([levels[k] - best if k in levels else 0 for k in range(num_codes)])
    return weights


def build_cost_model(configuration: ProblemConfiguration) -> CostModel:
    """Write the 5 hard constraints and the soft preferences as one list of cost terms."""
    enabled = {rule.id for rule in configuration.constraints if rule.enabled}
    courses = configuration.courses
    num_slots = len(configuration.time_slots)
    bits = bits_per_course(num_slots)
    num_codes = 1 << bits
    slot_ids = [slot.id for slot in configuration.time_slots]
    lecturers = {lecturer.id: lecturer for lecturer in configuration.lecturers}
    rooms = {room.id: room for room in configuration.classrooms}
    for course in courses:
        if course.classroom_id is None:
            raise ValueError(f"Course {course.id} has no fixed room; the cost model needs one room per course.")

    soft = soft_weights(configuration, num_codes)
    penalty = 1 + sum(max(row) for row in soft)
    terms: list[CostTerm] = []

    # Single-course terms: unused bit patterns, availability, room availability, preferences.
    for i, course in enumerate(courses):
        lecturer = lecturers[course.lecturer_id]
        room = rooms[course.classroom_id]
        for s in range(num_codes):
            if s >= num_slots:
                terms.append(CostTerm(((i, s),), penalty, "unused_encoding"))
                continue
            slot_id = slot_ids[s]
            if "lecturer_availability" in enabled and (
                    (course.available_slots and slot_id not in course.available_slots)
                    or (lecturer.available_slots and slot_id not in lecturer.available_slots)):
                terms.append(CostTerm(((i, s),), penalty, "availability"))
            if "classroom_conflict" in enabled and room.available_slots and slot_id not in room.available_slots:
                terms.append(CostTerm(((i, s),), penalty, "room_availability"))
            if soft[i][s] > 0:
                terms.append(CostTerm(((i, s),), soft[i][s], SOFT_KIND))

    # Pair terms: two courses that may not share a slot, one family per reason.
    index = {course.id: i for i, course in enumerate(courses)}
    student_pairs = set()
    for group in configuration.student_groups:
        members = sorted(index[c] for c in group.course_ids if c in index)
        student_pairs.update(combinations(members, 2))
    for i, j in combinations(range(len(courses)), 2):
        reasons = []
        if "lecturer_conflict" in enabled and courses[i].lecturer_id == courses[j].lecturer_id:
            reasons.append("lecturer_conflict")
        if "classroom_conflict" in enabled and courses[i].classroom_id == courses[j].classroom_id:
            reasons.append("room_conflict")
        if "student_conflict" in enabled and (i, j) in student_pairs:
            reasons.append("student_conflict")
        for kind in reasons:
            for s in range(num_slots):
                terms.append(CostTerm(((i, s), (j, s)), penalty, kind))

    return CostModel(num_courses=len(courses), num_slots=num_slots, bits=bits, penalty=penalty, terms=terms)


def _build_tables(model: CostModel) -> tuple[list[list[int]], dict[tuple[int, int], list[list[int]]]]:
    """Group the terms by course (unary) and by course pair (pairs) so a cost is a few lookups."""
    unary = [[0] * model.num_codes for _ in range(model.num_courses)]
    pairs: dict[tuple[int, int], list[list[int]]] = {}
    for term in model.terms:
        if len(term.conditions) == 1:
            (i, s), = term.conditions
            unary[i][s] += term.weight
        elif len(term.conditions) == 2:
            (i, s), (j, t) = sorted(term.conditions)
            table = pairs.setdefault((i, j), [[0] * model.num_codes for _ in range(model.num_codes)])
            table[s][t] += term.weight
        else:
            raise ValueError("Cost terms have one or two conditions")
    return unary, pairs


def evaluate_cost(model: CostModel, slots: Sequence[int]) -> int:
    """Cost of one timetable (one slot index per course)."""
    total = sum(model.unary[i][s] for i, s in enumerate(slots))
    for (i, j), table in model.pairs.items():
        total += table[slots[i]][slots[j]]
    return total


def cost_term_by_term(model: CostModel, slots: Sequence[int]) -> int:
    """The same cost, computed directly from the term list (the definition; used in tests)."""
    return sum(term.weight for term in model.terms if all(slots[i] == s for i, s in term.conditions))


def cost_breakdown(model: CostModel, slots: Sequence[int]) -> dict[str, int]:
    """Cost per term kind, to explain a result."""
    parts: dict[str, int] = {}
    for term in model.terms:
        if all(slots[i] == s for i, s in term.conditions):
            parts[term.kind] = parts.get(term.kind, 0) + term.weight
    return parts


def is_valid_cost(model: CostModel, cost: int) -> bool:
    return cost < model.penalty


def slots_from_bitstring(model: CostModel, bitstring: str) -> list[int]:
    """'00101101' -> [0, 2, 3, 1]: 2 bits per course, course order, big-endian (as encoder.py)."""
    if len(bitstring) != model.num_qubits or set(bitstring) - {"0", "1"}:
        raise ValueError(f"Expected {model.num_qubits} bits, got {bitstring!r}")
    return [int(bitstring[i * model.bits:(i + 1) * model.bits], 2) for i in range(model.num_courses)]


def bitstring_from_slots(model: CostModel, slots: Sequence[int]) -> str:
    return "".join(format(s, f"0{model.bits}b") for s in slots)


def cost_of_bitstring(model: CostModel, bitstring: str) -> int:
    return evaluate_cost(model, slots_from_bitstring(model, bitstring))


def to_timetable(configuration: ProblemConfiguration, model: CostModel, slots: Sequence[int],
                 timetable_id: str) -> Timetable | None:
    """Turn slot indexes into a checked Timetable (None if a slot index is not a real slot)."""
    if any(s >= model.num_slots for s in slots):
        return None
    slot_ids = [configuration.time_slots[s].id for s in slots]
    assignments = allocate_rooms(configuration, slot_ids)
    if assignments is None:  # a fixed room is unavailable or double-booked
        assignments = [ScheduleAssignment(course_id=c.id, lecturer_id=c.lecturer_id, classroom_id=c.classroom_id,
                                          slot_id=slot_id) for c, slot_id in zip(configuration.courses, slot_ids)]
    timetable = validate(configuration, assignments, timetable_id)
    timetable.bitstring = bitstring_from_slots(model, slots)
    return timetable
