"""Tests for the noise-aware cap on k, gate folding and zero-noise extrapolation."""
from __future__ import annotations

import pytest
from qiskit import QuantumCircuit
from qiskit.quantum_info import Operator
from qiskit_aer import AerSimulator

from backend.app.algorithms.gas import run_gas
from backend.app.engine.cost import build_cost_model
from backend.app.quantum.mitigation import (
    expected_gate_errors,
    fold,
    gas_error_budget,
    marked_bitstrings,
    noise_aware_iteration_cap,
    success_rate,
    to_basis,
    zero_noise_extrapolate,
)
from backend.app.quantum.noise import build_noise_model
from backend.app.services.configuration import load_configuration


def small_circuit() -> QuantumCircuit:
    circuit = QuantumCircuit(3)
    circuit.h(0)
    circuit.cx(0, 1)
    circuit.ry(0.3, 2)
    circuit.ccx(0, 1, 2)
    return to_basis(circuit)


@pytest.mark.parametrize("scale", [1, 3, 5])
def test_folding_keeps_the_operation_and_multiplies_the_cx_count(scale):
    circuit = small_circuit()
    folded = fold(circuit, scale)
    assert Operator(folded).equiv(Operator(circuit))
    assert folded.count_ops()["cx"] == scale * circuit.count_ops()["cx"]


def test_folding_rejects_even_scales():
    with pytest.raises(ValueError):
        fold(small_circuit(), 2)


def test_extrapolation_recovers_exact_lines_and_parabolas():
    assert zero_noise_extrapolate([1, 3, 5], [0.8, 0.6, 0.4])["linear"] == pytest.approx(0.9)
    parabola = [0.5 + 0.1 * s - 0.02 * s * s for s in (1, 3, 5)]
    assert zero_noise_extrapolate([1, 3, 5], parabola)["richardson"] == pytest.approx(0.5)
    assert zero_noise_extrapolate([1, 3, 5], [0.2, 0.5, 0.8])["linear"] == pytest.approx(0.05)  # 0.05 is inside [0, 1]
    assert zero_noise_extrapolate([1, 3, 5], [0.1, 0.5, 0.9])["linear"] == 0.0   # clipped at 0


def test_expected_gate_errors_counts_cx_and_single_qubit_gates():
    circuit = QuantumCircuit(2)
    circuit.sx(0)
    circuit.x(1)
    circuit.cx(0, 1)
    assert expected_gate_errors(circuit, 1e-3) == pytest.approx(1e-3 + 2 * 1e-4)


def test_cap_is_the_largest_k_within_one_expected_error():
    model = build_cost_model(load_configuration("unitime-loose"))
    for p in (1e-5, 1e-4, 1e-3):
        cap = noise_aware_iteration_cap(model, p)
        preparation, per_iteration = gas_error_budget(model, model.penalty, p)
        assert preparation + cap * per_iteration <= 1 < preparation + (cap + 1) * per_iteration
    caps = [noise_aware_iteration_cap(model, p) for p in (1e-5, 1e-4, 1e-3)]
    assert caps == sorted(caps, reverse=True) and caps[-1] == 0  # more noise, fewer iterations
    assert noise_aware_iteration_cap(model, 0) >= 1 << 8


def test_noisy_gas_runs_on_basis_gates_and_respects_the_cap():
    configuration = load_configuration("unitime-loose")
    simulator = AerSimulator(method="statevector", noise_model=build_noise_model(1e-4, 0.01))
    run = run_gas(configuration, seed=0, simulator=simulator, max_iterations=1, rounds_without_improvement=3)
    assert max(r.iterations for r in run.rounds) <= 1
    assert run.best_cost < build_cost_model(configuration).penalty  # post-selection keeps only re-checked costs


def test_marked_set_and_success_rate():
    model = build_cost_model(load_configuration("unitime-loose"))
    marked = marked_bitstrings(model, model.penalty)
    assert len(marked) == 54
    some = next(iter(marked))
    assert success_rate({some: 3, "11111111": 1}, marked) == 0.75
