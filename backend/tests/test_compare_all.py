"""Tests for the comparison experiment's helpers and the compare endpoint."""
from __future__ import annotations

from math import asin, sin, sqrt

import pytest
from qiskit import QuantumCircuit

from backend.app.engine.cost import build_cost_model
from backend.app.services.configuration import load_configuration
from backend.experiments import compare_all


def test_gas_ideal_success_matches_the_grover_formula():
    """One GAS iteration at y = P is plain Grover with M = 54 of N = 256: success = sin^2(3 theta)."""
    model = build_cost_model(load_configuration("unitime-loose"))
    theta = asin(sqrt(54 / 256))
    assert compare_all.gas_ideal_success(model) == pytest.approx(sin(3 * theta) ** 2, abs=1e-9)


def test_noisy_valid_rate_returns_rates_between_0_and_1():
    model = build_cost_model(load_configuration("unitime-loose"))
    circuit = QuantumCircuit(model.num_qubits)
    circuit.h(range(model.num_qubits))  # random guessing: about 54/256 valid
    raw, mitigated = compare_all.noisy_valid_rate(model, circuit, shots=400)
    assert 0 <= raw <= 1 and 0 <= mitigated <= 1
    assert raw == pytest.approx(54 / 256, abs=0.07)


def test_missing_result_files_are_reported_not_invented():
    assert compare_all.read_csv("no_such_results_file.csv") is None
