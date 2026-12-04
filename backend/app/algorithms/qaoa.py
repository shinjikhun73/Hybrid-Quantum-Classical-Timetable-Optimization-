"""QAOA on the same cost function (Farhi, Goldstone, Gutmann 2014).

Circuit with p layers, on the data register only (2 qubits per course, no cost register):
  H on every qubit, then p times:
    cost layer   exp(-i * gamma * C(x) / P): every cost-term group (conditions, weight w) becomes ONE
                 multi-controlled phase gate of angle -gamma * w / P on its condition qubits, so the
                 layer is built from the same terms as the GAS oracle. Dividing by the penalty P only
                 rescales the angle (a penalty term turns by gamma); the cost itself is unchanged.
    mixer layer  RX(2 * beta) on every qubit.
  Measure.

Classical loop: COBYLA (scipy) chooses the 2p angles to minimise the average cost of the measured
timetables (each sample is costed classically, the same evaluation every solver uses). Each
evaluation is one circuit run with `shots` shots. After optimising, one final run with more shots
gives the reported numbers.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from time import perf_counter

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, transpile
from qiskit_aer import AerSimulator
from scipy.optimize import minimize

from backend.app.engine.cost import CostModel, build_cost_model, cost_of_bitstring, slots_from_bitstring, to_timetable
from backend.app.quantum.cost_oracle import condition_qubits, grouped_terms
from backend.app.schemas.scheduling import QaoaResult, QaoaRunResponse

MAX_DATA_QUBITS = 16


@dataclass
class QaoaRun:
    layers: int
    gammas: list[float]
    betas: list[float]
    expected_cost: float          # average cost in the final run
    best_cost: int                # cheapest timetable measured in the final run
    best_bitstring: str
    valid_rate: float             # share of final shots with cost < P
    optimizer_evaluations: int
    circuit_runs: int             # optimizer evaluations + the final run
    shots_per_run: int
    final_shots: int
    final_counts: dict[str, int]


def cost_layer(model: CostModel, gamma: float) -> QuantumCircuit:
    """exp(-i gamma C(x) / P) as one multi-controlled phase gate per cost-term group."""
    circuit = QuantumCircuit(model.num_qubits, name="cost layer")
    for conditions, weight in grouped_terms(model).items():
        controls, zeros = condition_qubits(model, conditions)
        if zeros:
            circuit.x(zeros)
        angle = -gamma * weight / model.penalty
        circuit.mcp(angle, controls[:-1], controls[-1])  # phase on the state where all controls are 1
        if zeros:
            circuit.x(zeros)
    return circuit


def qaoa_circuit(model: CostModel, gammas: list[float], betas: list[float], measure: bool = True) -> QuantumCircuit:
    n = model.num_qubits
    circuit = QuantumCircuit(n, name=f"qaoa(p={len(gammas)})")
    circuit.h(range(n))
    for gamma, beta in zip(gammas, betas):
        circuit.compose(cost_layer(model, gamma), inplace=True)
        circuit.rx(2 * beta, range(n))
    if measure:
        circuit.add_register(ClassicalRegister(n, "timetable"))
        circuit.measure(range(n), range(n))
    return circuit


def average_cost(model: CostModel, counts: dict[str, int]) -> float:
    shots = sum(counts.values())
    return sum(cost_of_bitstring(model, bitstring) * count for bitstring, count in counts.items()) / shots


def check_size(configuration) -> CostModel:
    model = build_cost_model(configuration)
    if model.num_qubits > MAX_DATA_QUBITS:
        raise ValueError(f"QAOA needs {model.num_qubits} data qubits; the limit is {MAX_DATA_QUBITS} "
                         f"(8 courses x 4 slots). Reduce courses or slots.")
    return model


def run_qaoa(configuration, layers: int = 1, shots: int = 512, final_shots: int = 4096,
             max_evaluations: int = 60, seed: int | None = 0, simulator: AerSimulator | None = None) -> QaoaRun:
    """Optimise the 2p angles with COBYLA, then sample the best circuit once more."""
    model = check_size(configuration)
    backend = simulator or AerSimulator(method="statevector")
    rng = random.Random(seed)
    evaluations = 0

    def sample(parameters: np.ndarray, number_of_shots: int) -> dict[str, int]:
        gammas, betas = list(parameters[:layers]), list(parameters[layers:])
        circuit = transpile(qaoa_circuit(model, gammas, betas), backend, optimization_level=1)
        return backend.run(circuit, shots=number_of_shots, seed_simulator=rng.randrange(1 << 30)).result().get_counts()

    def objective(parameters: np.ndarray) -> float:
        nonlocal evaluations
        evaluations += 1
        return average_cost(model, sample(parameters, shots))

    # Start like a slow anneal: gamma grows and beta shrinks from layer to layer.
    start = np.array([0.8 * (i + 1) / layers for i in range(layers)] + [0.6 * (1 - i / layers) for i in range(layers)])
    result = minimize(objective, start, method="COBYLA", options={"maxiter": max_evaluations, "rhobeg": 0.4})
    counts = sample(result.x, final_shots)
    best_bitstring = min(counts, key=lambda bitstring: cost_of_bitstring(model, bitstring))
    valid = sum(count for bitstring, count in counts.items() if cost_of_bitstring(model, bitstring) < model.penalty)
    return QaoaRun(layers=layers, gammas=[float(g) for g in result.x[:layers]], betas=[float(b) for b in result.x[layers:]],
                   expected_cost=average_cost(model, counts), best_cost=cost_of_bitstring(model, best_bitstring),
                   best_bitstring=best_bitstring, valid_rate=valid / final_shots, optimizer_evaluations=evaluations,
                   circuit_runs=evaluations + 1, shots_per_run=shots, final_shots=final_shots, final_counts=counts)


def approximation_ratio(expected_cost: float, best_possible: int, worst_possible: int) -> float:
    """1 = always the optimum, 0 = always the worst timetable. Needs the true best and worst costs,
    which only an exhaustive scan gives: an analysis number, not something QAOA uses."""
    if worst_possible == best_possible:
        return 1.0
    return (worst_possible - expected_cost) / (worst_possible - best_possible)


def optimal_rate(model: CostModel, counts: dict[str, int], best_possible: int) -> float:
    shots = sum(counts.values())
    return sum(count for bitstring, count in counts.items() if cost_of_bitstring(model, bitstring) == best_possible) / shots


def timed_run(configuration, **options) -> tuple[QaoaRun, float]:
    start = perf_counter()
    run = run_qaoa(configuration, **options)
    return run, perf_counter() - start


def simulate_qaoa(configuration, layers: int = 1, seed: int | None = 0) -> QaoaRunResponse:
    """Run QAOA on the ideal simulator and package the result for the API."""
    run, seconds = timed_run(configuration, layers=layers, seed=seed)
    model = build_cost_model(configuration)
    found_valid = run.best_cost < model.penalty
    timetable = to_timetable(configuration, model, slots_from_bitstring(model, run.best_bitstring), "qaoa-best")
    result = QaoaResult(
        validSchedules=1 if found_valid else 0, executionMs=round(seconds * 1000, 3), effort=run.circuit_runs,
        effortUnit="circuit runs", bestCost=run.best_cost, bestBitstring=run.best_bitstring, penalty=model.penalty,
        layers=layers, qubits=model.num_qubits, gammas=run.gammas, betas=run.betas, expectedCost=run.expected_cost,
        validRate=run.valid_rate, shotsPerRun=run.shots_per_run, finalShots=run.final_shots)
    return QaoaRunResponse(result=result, timetables=[timetable] if timetable is not None and found_valid else [])
