from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from time import perf_counter

from backend.app.engine.cost import CostModel, build_cost_model, evaluate_cost, to_timetable
from backend.app.engine.limits import check_classical_search_space
from backend.app.schemas.scheduling import AlgorithmResult, ProblemConfiguration, Timetable


@dataclass
class Optimum:
    """What a full scan of every timetable learns about the cost function."""
    model: CostModel
    best_cost: int
    best_slots: list[tuple[int, ...]]   # every timetable with the minimum cost
    worst_cost: int
    valid_slots: list[tuple[int, ...]]  # every timetable with cost < P
    evaluations: int
    first_valid_at: int | None


def exact_optimum(configuration: ProblemConfiguration) -> Optimum:
    """Evaluate the cost of every timetable (slot index per course) once, in bitstring order."""
    check_classical_search_space(configuration)
    model = build_cost_model(configuration)
    best_cost, worst_cost = None, None
    best_slots: list[tuple[int, ...]] = []
    valid_slots: list[tuple[int, ...]] = []
    evaluations = 0
    first_valid_at = None
    for slots in product(range(model.num_slots), repeat=model.num_courses):
        evaluations += 1
        cost = evaluate_cost(model, slots)
        if best_cost is None or cost < best_cost:
            best_cost, best_slots = cost, [slots]
        elif cost == best_cost:
            best_slots.append(slots)
        worst_cost = cost if worst_cost is None else max(worst_cost, cost)
        if cost < model.penalty:
            valid_slots.append(slots)
            if first_valid_at is None:
                first_valid_at = evaluations
    return Optimum(model, best_cost, best_slots, worst_cost, valid_slots, evaluations, first_valid_at)


def brute_force(configuration: ProblemConfiguration) -> tuple[AlgorithmResult, list[Timetable]]:
    """Check every timetable: returns the exact minimum cost and every valid timetable."""
    start = perf_counter()
    optimum = exact_optimum(configuration)
    valid = [to_timetable(configuration, optimum.model, slots, f"bf-{n}")
             for n, slots in enumerate(optimum.valid_slots, start=1)]
    best = to_timetable(configuration, optimum.model, optimum.best_slots[0], "bf-best")
    result = AlgorithmResult(
        algorithm="brute-force", validSchedules=len(valid), executionMs=round((perf_counter() - start) * 1000, 3),
        effort=optimum.evaluations, effortUnit="candidate evaluations", firstValidEffort=optimum.first_valid_at,
        bestCost=optimum.best_cost, optimal=True, bestBitstring=best.bitstring if best else None,
        penalty=optimum.model.penalty)
    return result, valid


def marked_states(configuration: ProblemConfiguration) -> set[str]:
    # Every valid bitstring, len() of this is M for the Grover iteration
    _, valid = brute_force(configuration)
    return {timetable.bitstring for timetable in valid if timetable.bitstring}
