"""Branch-and-bound: the backtracking search, extended to find the cheapest timetable.

Courses are placed one by one, as in backtracking.py. Instead of stopping on a clash, every
partial timetable gets a LOWER BOUND on the cost of any completion:

    bound = cost of the terms already decided (placed courses and placed pairs)
          + for every course not yet placed, its cheapest single-course cost

All weights are >= 0, so no completion can be cheaper than the bound. When the bound is not
better than the best complete timetable found so far, the whole branch is skipped (pruned).
The first complete timetable is found quickly because each course tries its cheapest slot first.
"""
from __future__ import annotations

from time import perf_counter

from backend.app.engine.cost import build_cost_model, evaluate_cost, to_timetable
from backend.app.engine.limits import check_classical_search_space
from backend.app.schemas.scheduling import AlgorithmResult, ProblemConfiguration, Timetable


def branch_and_bound(configuration: ProblemConfiguration) -> tuple[AlgorithmResult, list[Timetable]]:
    """Exact minimum-cost timetable; effort = search nodes visited."""
    check_classical_search_space(configuration)
    start = perf_counter()
    model = build_cost_model(configuration)
    n, slots_range = model.num_courses, range(model.num_slots)

    # cheapest single-course cost of each course, and of all courses from i onwards
    cheapest = [min(model.unary[i][s] for s in slots_range) for i in range(n)]
    rest_cheapest = [sum(cheapest[i:]) for i in range(n + 1)]
    # pair tables, listed under the later course so they are added when it is placed
    pairs_ending_at: dict[int, list[tuple[int, list[list[int]]]]] = {j: [] for j in range(n)}
    for (i, j), table in model.pairs.items():
        pairs_ending_at[j].append((i, table))

    best_cost: int | None = None
    best_slots: list[int] | None = None
    nodes = 0
    first_valid_at: int | None = None

    def added_cost(placed: list[int], course: int, slot: int) -> int:
        """Cost of placing `course` in `slot`, given the courses placed before it."""
        cost = model.unary[course][slot]
        for other, table in pairs_ending_at[course]:
            cost += table[placed[other]][slot]
        return cost

    def visit(placed: list[int], partial: int) -> None:
        nonlocal best_cost, best_slots, nodes, first_valid_at
        nodes += 1
        course = len(placed)
        if best_cost is not None and partial + rest_cheapest[course] >= best_cost:
            return  # prune: nothing below this node can beat the best timetable
        if course == n:
            best_cost, best_slots = partial, list(placed)
            if first_valid_at is None and partial < model.penalty:
                first_valid_at = nodes
            return
        options = sorted(slots_range, key=lambda s: added_cost(placed, course, s))
        for slot in options:
            visit(placed + [slot], partial + added_cost(placed, course, slot))

    visit([], 0)
    assert best_slots is not None and evaluate_cost(model, best_slots) == best_cost
    timetable = to_timetable(configuration, model, best_slots, "bnb-best")
    found_valid = best_cost < model.penalty
    result = AlgorithmResult(
        algorithm="branch-and-bound", validSchedules=1 if found_valid else 0,
        executionMs=round((perf_counter() - start) * 1000, 3), effort=nodes, effortUnit="search nodes",
        firstValidEffort=first_valid_at, bestCost=best_cost, optimal=True,
        bestBitstring=timetable.bitstring if timetable else None, penalty=model.penalty)
    return result, [timetable] if timetable is not None and found_valid else []
