"""Tests for QAOA on the shared cost function."""
from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient
from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator

from backend.app.algorithms.bruteforce import exact_optimum
from backend.app.algorithms.qaoa import approximation_ratio, cost_layer, optimal_rate, qaoa_circuit, run_qaoa
from backend.app.engine.cost import build_cost_model, cost_of_bitstring
from backend.app.main import create_app
from backend.app.services.configuration import load_configuration


def test_cost_layer_applies_minus_gamma_cost_over_p_to_every_timetable():
    """The QAOA cost layer is exp(-i gamma C(x) / P) for EVERY timetable: same cost function as GAS."""
    model = build_cost_model(load_configuration("unitime-small"))
    gamma = 0.37
    circuit = QuantumCircuit(model.num_qubits)
    circuit.h(range(model.num_qubits))
    circuit.compose(cost_layer(model, gamma), inplace=True)
    circuit.save_statevector()
    simulator = AerSimulator(method="statevector")
    state = np.asarray(simulator.run(transpile(circuit, simulator, optimization_level=1)).result().get_statevector())
    for x in range(1 << model.num_qubits):
        cost = cost_of_bitstring(model, format(x, f"0{model.num_qubits}b"))
        expected = np.exp(-1j * gamma * cost / model.penalty) / np.sqrt(1 << model.num_qubits)
        assert state[x] == pytest.approx(expected, abs=1e-9)


def test_qaoa_circuit_shape():
    model = build_cost_model(load_configuration("unitime"))
    circuit = qaoa_circuit(model, [0.1, 0.2], [0.3, 0.4])
    assert circuit.num_qubits == 16 and circuit.num_clbits == 16  # data register only, no cost register
    assert circuit.count_ops()["rx"] == 2 * 16


def test_qaoa_on_the_small_instance_beats_random_guessing():
    configuration = load_configuration("unitime-small")
    optimum = exact_optimum(configuration)
    run = run_qaoa(configuration, layers=1, seed=0)
    ratio = approximation_ratio(run.expected_cost, optimum.best_cost, optimum.worst_cost)
    assert 0 <= ratio <= 1 and 0 <= run.valid_rate <= 1
    assert run.best_cost >= optimum.best_cost
    assert run.valid_rate > len(optimum.valid_slots) / 256           # better than random guessing
    assert run.circuit_runs == run.optimizer_evaluations + 1 and sum(run.final_counts.values()) == run.final_shots
    assert 0 <= optimal_rate(optimum.model, run.final_counts, optimum.best_cost) <= run.valid_rate


def test_approximation_ratio_end_points():
    assert approximation_ratio(3, 3, 110) == 1 and approximation_ratio(110, 3, 110) == 0
    assert approximation_ratio(5, 5, 5) == 1


def test_qaoa_endpoint():
    client = TestClient(create_app())
    configuration = client.get("/api/datasets/unitime-small").json()
    body = client.post("/api/algorithms/qaoa", json={"configuration": configuration, "layers": 1, "seed": 1}).json()
    result = body["result"]
    assert result["algorithm"] == "qaoa" and result["effortUnit"] == "circuit runs" and result["layers"] == 1
    assert len(result["gammas"]) == len(result["betas"]) == 1 and result["qubits"] == 8
    assert client.post("/api/algorithms/qaoa", json={"configuration": configuration, "layers": 4}).status_code == 422
