"""Grover Adaptive Search (GAS): find the cheapest timetable with the rule-based threshold oracle.

Loop (Durr & Hoyer 1996; Gilliam et al. 2021), one circuit run (1 shot) per round:
  1. threshold y = P: the first rounds look for ANY valid timetable (cost < P).
  2. pick a random number of Grover iterations k in {0, ..., ceil(m) - 1}  (BBHT: m starts at 1 and
     grows by lambda = 6/5 after every round without improvement, up to sqrt(N)), because the number of
     timetables below y is unknown -- GAS never needs M.
  3. run  H on the data register, then k times (oracle_y, diffuser), measure the data register.
  4. evaluate the measured timetable classically (post-selection: every measurement is re-checked).
     If its cost is below y: y = that cost, and m is reset to 1.
  5. stop after a fixed number of rounds in a row without improvement. This counter starts once a
     valid timetable is known (before that there is nothing to improve on); the search for the first
     valid timetable stops only if it uses up a budget of 4 * sqrt(N) oracle calls (BBHT needs about
     (9/4) * sqrt(N/M) on average, and M >= 1).

Effort = total oracle calls = the sum of k over all rounds.
"""
from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from math import ceil, sqrt
from time import perf_counter

from qiskit import ClassicalRegister, QuantumCircuit, transpile
from qiskit_aer import AerSimulator

from backend.app.engine.cost import CostModel, build_cost_model, cost_of_bitstring, slots_from_bitstring, to_timetable
from backend.app.quantum.circuit import create_diffusion_operator
from backend.app.quantum.cost_oracle import cost_register_size, threshold_oracle
from backend.app.quantum.noise import BASIS_GATES
from backend.app.schemas.scheduling import GasResult, GasRoundResult, GasRunResponse, ProblemConfiguration, Timetable

MAX_DATA_QUBITS = 16
GROWTH = 6 / 5  # BBHT growth factor lambda


@dataclass
class GasRound:
    """What happened in one GAS round."""
    round: int
    threshold: int          # y used in this round
    iterations: int         # k
    bitstring: str          # measured timetable
    cost: int               # its classical cost
    improved: bool
    oracle_calls: int       # total oracle calls so far


@dataclass
class GasRun:
    best_cost: int
    best_bitstring: str
    rounds: list[GasRound] = field(default_factory=list)
    oracle_calls: int = 0
    data_qubits: int = 0
    cost_qubits: int = 0

    @property
    def circuit_runs(self) -> int:
        return len(self.rounds)


def gas_circuit(model: CostModel, threshold: int, iterations: int, cost_qubits: int) -> QuantumCircuit:
    """H on the data register, then `iterations` x (threshold oracle, diffuser), then measure the data."""
    n = model.num_qubits
    circuit = QuantumCircuit(n + cost_qubits, name=f"gas(y={threshold}, k={iterations})")
    circuit.add_register(ClassicalRegister(n, "timetable"))
    circuit.h(range(n))
    if iterations:
        oracle = threshold_oracle(model, threshold, cost_qubits)
        diffuser = create_diffusion_operator(n)
        for _ in range(iterations):
            circuit.compose(oracle, inplace=True)
            circuit.compose(diffuser, range(n), inplace=True)
    circuit.measure(range(n), range(n))
    return circuit


def check_size(configuration: ProblemConfiguration) -> CostModel:
    model = build_cost_model(configuration)
    if model.num_qubits > MAX_DATA_QUBITS:
        raise ValueError(f"GAS needs {model.num_qubits} data qubits; the limit is {MAX_DATA_QUBITS} "
                         f"(8 courses x 4 slots). Reduce courses or slots.")
    return model


def run_gas(
    configuration: ProblemConfiguration,
    rounds_without_improvement: int = 6,
    seed: int | None = None,
    max_iterations: int | None = None,
    simulator: AerSimulator | None = None,
    on_round: Callable[[GasRound], None] | None = None,
) -> GasRun:
    """Grover Adaptive Search on one problem.

    max_iterations caps k (the noise-aware cap; None = no cap). `simulator` may carry a noise model.
    on_round, if given, is called after every round (used to print progress during long runs).
    """
    model = check_size(configuration)
    rng = random.Random(seed)
    backend = simulator or AerSimulator(method="statevector")
    noisy = backend.options.noise_model is not None
    n = model.num_qubits
    m_cost = cost_register_size(model)
    limit = sqrt(1 << n)

    threshold = model.penalty
    best_cost, best_bitstring = None, None
    growth = 1.0  # BBHT's m
    misses = 0
    budget = 4 * ceil(limit)  # oracle calls allowed while no valid timetable is known
    run = GasRun(best_cost=-1, best_bitstring="", data_qubits=n, cost_qubits=m_cost)
    while True:
        found_valid = threshold < model.penalty
        if found_valid and misses >= rounds_without_improvement:
            break
        if not found_valid and run.oracle_calls >= budget:
            break  # no valid timetable found within the budget
        k = rng.randrange(ceil(growth))
        if max_iterations is not None:
            k = min(k, max_iterations)
        circuit = gas_circuit(model, threshold, k, m_cost)
        if noisy:  # noise is attached to the basis gates, so compile to them
            compiled = transpile(circuit, basis_gates=BASIS_GATES, optimization_level=1)
        else:      # keep Aer's native multi-controlled gates (much faster)
            compiled = transpile(circuit, backend, optimization_level=1)
        counts = backend.run(compiled, shots=1, seed_simulator=rng.randrange(1 << 30)).result().get_counts()
        bitstring = next(iter(counts))
        cost = cost_of_bitstring(model, bitstring)  # post-selection: re-check classically
        run.oracle_calls += k
        improved = cost < threshold
        run.rounds.append(GasRound(round=len(run.rounds) + 1, threshold=threshold, iterations=k,
                                   bitstring=bitstring, cost=cost, improved=improved,
                                   oracle_calls=run.oracle_calls))
        if on_round is not None:
            on_round(run.rounds[-1])
        if best_cost is None or cost < best_cost:
            best_cost, best_bitstring = cost, bitstring
        if improved:   # a cheaper timetable: lower the threshold, restart the k growth
            threshold = cost
            growth = 1.0
            misses = 0
        else:          # nothing cheaper: allow more iterations next time
            growth = min(growth * GROWTH, limit)
            misses += 1 if found_valid else 0
    run.best_cost, run.best_bitstring = best_cost, best_bitstring
    return run


def best_timetable(configuration: ProblemConfiguration, run: GasRun) -> Timetable | None:
    model = build_cost_model(configuration)
    return to_timetable(configuration, model, slots_from_bitstring(model, run.best_bitstring), "gas-best")


def simulate_gas(configuration: ProblemConfiguration, rounds_without_improvement: int = 6,
                 seed: int | None = None) -> GasRunResponse:
    """Run GAS on the ideal simulator and package the result for the API."""
    start = perf_counter()
    run = run_gas(configuration, rounds_without_improvement=rounds_without_improvement, seed=seed)
    model = build_cost_model(configuration)
    timetable = best_timetable(configuration, run)
    found_valid = run.best_cost < model.penalty
    result = GasResult(
        validSchedules=1 if found_valid else 0, executionMs=round((perf_counter() - start) * 1000, 3),
        effort=run.oracle_calls, effortUnit="oracle queries", bestCost=run.best_cost,
        bestBitstring=run.best_bitstring, penalty=model.penalty,
        dataQubits=run.data_qubits, costQubits=run.cost_qubits, circuitRuns=run.circuit_runs,
        rounds=[GasRoundResult(round=r.round, threshold=r.threshold, iterations=r.iterations, bitstring=r.bitstring,
                               cost=r.cost, improved=r.improved, oracleCalls=r.oracle_calls) for r in run.rounds])
    return GasRunResponse(result=result, timetables=[timetable] if timetable is not None and found_valid else [])
