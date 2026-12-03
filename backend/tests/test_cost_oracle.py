"""Proof that the rule-based oracle marks exactly the timetables the classical cost function says it should."""
from __future__ import annotations

import numpy as np
import pytest
from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import Statevector
from qiskit_aer import AerSimulator

from backend.app.algorithms.bruteforce import exact_optimum
from backend.app.engine import cost as cost_module
from backend.app.engine.cost import build_cost_model, cost_of_bitstring
from backend.app.quantum.cost_oracle import add_cost, cost_register_size, qft, threshold_oracle
from backend.app.services.configuration import load_configuration

SIMULATOR = AerSimulator(method="statevector")


def final_state(model, circuit_body: QuantumCircuit) -> np.ndarray:
    """Statevector after H on the data register (every timetable at once) and then `circuit_body`."""
    m = circuit_body.num_qubits - model.num_qubits
    circuit = QuantumCircuit(model.num_qubits + m)
    circuit.h(range(model.num_qubits))
    circuit.compose(circuit_body, inplace=True)
    circuit.save_statevector()
    # optimization_level=1: level 2 (the default) may drop the QFT's SWAP gates and relabel qubits
    # instead, which leaves a saved statevector in a permuted qubit order.
    compiled = transpile(circuit, SIMULATOR, optimization_level=1)
    return np.asarray(SIMULATOR.run(compiled).result().get_statevector())


def classical_costs(model) -> list[int]:
    """Classical cost of every basis state; index = the data register as an integer."""
    return [cost_of_bitstring(model, format(x, f"0{model.num_qubits}b")) for x in range(1 << model.num_qubits)]


@pytest.mark.parametrize("dataset", ["unitime-small", "unitime-loose", "seed"])
def test_oracle_phase_equals_the_classical_cost_test_for_every_state(dataset):
    """For every one of the 256 timetables and many thresholds y:
    the oracle multiplies |x> by -1 exactly when cost(x) < y, and the cost register returns to |0>."""
    model = build_cost_model(load_configuration(dataset))
    costs = classical_costs(model)
    amplitude = 1 / np.sqrt(1 << model.num_qubits)
    best = exact_optimum(load_configuration(dataset)).best_cost
    for threshold in sorted({0, best, best + 1, best + 2, model.penalty - 1, model.penalty}):
        state = final_state(model, threshold_oracle(model, threshold))
        expected = np.array([-amplitude if c < threshold else amplitude for c in costs])
        assert np.allclose(state[:1 << model.num_qubits], expected, atol=1e-9), threshold
        assert np.allclose(state[1 << model.num_qubits:], 0, atol=1e-9)  # cost register is back to |0>


def test_oracle_is_exact_on_the_16_qubit_main_instance():
    """The same proof on all 65,536 timetables of the main instance (24 qubits with the cost register)."""
    model = build_cost_model(load_configuration("unitime"))
    state = final_state(model, threshold_oracle(model, model.penalty))
    marked = state[:1 << model.num_qubits].real < 0
    costs = np.array(classical_costs(model))
    assert np.array_equal(marked, costs < model.penalty) and marked.sum() == 4
    assert np.allclose(state[1 << model.num_qubits:], 0, atol=1e-9)


def test_cost_register_holds_cost_minus_threshold_before_uncompute():
    model = build_cost_model(load_configuration("unitime-small"))
    m = cost_register_size(model)
    threshold = 7
    probabilities = np.abs(final_state(model, add_cost(model, m, threshold))) ** 2
    for x, cost in enumerate(classical_costs(model)):
        value = (cost - threshold) % (1 << m)  # two's complement
        assert probabilities[x + (value << model.num_qubits)] == pytest.approx(1 / (1 << model.num_qubits))


@pytest.mark.parametrize("dataset", ["seed", "unitime-small", "unitime-loose", "unitime"])
def test_cost_register_never_wraps(dataset):
    model = build_cost_model(load_configuration(dataset))
    m = cost_register_size(model)
    assert model.max_cost <= (1 << (m - 1)) - 1 and model.penalty <= 1 << (m - 1)
    assert m == 1 or model.max_cost > (1 << (m - 2)) - 1 or model.penalty > 1 << (m - 2)  # and is the smallest


def test_oracle_rejects_thresholds_that_do_not_fit():
    model = build_cost_model(load_configuration("unitime-small"))
    m = cost_register_size(model)
    with pytest.raises(ValueError, match="does not fit"):
        threshold_oracle(model, (1 << (m - 1)) + 1)
    with pytest.raises(ValueError, match="too small"):
        threshold_oracle(model, 1, cost_qubits=m - 1)


def test_oracle_is_built_without_evaluating_any_timetable(monkeypatch):
    """No classical enumeration inside the oracle: building it must not call the cost evaluators."""
    model = build_cost_model(load_configuration("unitime"))

    def forbidden(*args, **kwargs):
        raise AssertionError("the oracle must not evaluate timetables classically")

    for name in ("evaluate_cost", "cost_term_by_term", "cost_of_bitstring", "cost_breakdown"):
        monkeypatch.setattr(cost_module, name, forbidden)
    circuit = threshold_oracle(model, model.penalty)
    assert circuit.num_qubits == model.num_qubits + cost_register_size(model)


def test_qft_matches_its_definition():
    m = 3
    for value in range(1 << m):
        circuit = QuantumCircuit(m)
        for j in range(m):
            if value >> j & 1:
                circuit.x(j)
        circuit.compose(qft(m), inplace=True)
        expected = np.exp(2j * np.pi * value * np.arange(1 << m) / (1 << m)) / np.sqrt(1 << m)
        assert np.allclose(Statevector(circuit).data, expected)
