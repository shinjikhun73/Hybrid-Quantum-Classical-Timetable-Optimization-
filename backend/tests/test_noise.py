"""Noisy Grover simulation, noise scores and compiled-circuit size."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from qiskit import transpile

from backend.app.algorithms.grover import simulate_grover
from backend.app.main import create_app
from backend.app.quantum.grover import build_grover_circuit
from backend.app.quantum.noise import BASIS_GATES, advantage_retention, readout_mitigated_success
from backend.app.quantum.resources import estimate_resources
from backend.app.services.configuration import load_configuration


@pytest.fixture(scope="module")
def seed():
    return load_configuration("seed")


def test_ideal_run_reports_baseline_and_circuit_size(seed):
    result = simulate_grover(seed, 256, None, "aer_simulator").result
    assert result.noise is None
    assert result.random_guess_probability == pytest.approx(24 / 256)
    assert result.cx_count == 8500  # same as a full transpile of the 2-iteration circuit


def test_resource_estimate_matches_full_transpile_for_cx():
    marked = {format(i, "06b") for i in (3, 17, 40)}
    compiled = transpile(build_grover_circuit(6, marked, 2), basis_gates=BASIS_GATES, optimization_level=1)
    estimate = estimate_resources(6, len(marked), 2)
    assert estimate.cx_count == compiled.count_ops()["cx"]
    assert abs(estimate.depth - compiled.depth()) / compiled.depth() < 0.05


def test_light_noise_keeps_most_of_the_advantage(seed):
    noise = simulate_grover(seed, 1024, None, "aer_noisy", cx_error=1e-5, readout_error=0).result.noise
    assert noise.noisy_success > 0.8 and noise.advantage_retention > 0.8
    assert noise.mitigated_success is None  # nothing to mitigate without readout error


def test_hardware_like_noise_falls_to_random_guessing(seed):
    result = simulate_grover(seed, 1024, None, "aer_noisy", cx_error=1e-3, readout_error=0.01).result
    assert result.noise.noisy_success < 0.15  # random guessing is 0.094
    assert result.noise.advantage_retention < 0.1


def test_readout_mitigation_recovers_success(seed):
    noise = simulate_grover(seed, 2048, None, "aer_noisy", cx_error=0, readout_error=0.03).result.noise
    assert noise.mitigated_success > noise.noisy_success + 0.05


def test_mitigation_and_retention_maths():
    assert readout_mitigated_success({"00": 90, "01": 10}, 2, 0.0, {"00"}) == pytest.approx(0.9)
    assert advantage_retention(0.5, 1.0, 0.0) == 0.5
    assert advantage_retention(0.1, 0.1, 0.1) is None


def test_noisy_simulator_rejects_16_qubits_with_explanation():
    client = TestClient(create_app())
    configuration = client.get("/api/configuration").json()
    response = client.post("/api/scheduling/grover", json={"configuration": configuration, "simulator": "aer_noisy"})
    assert response.status_code == 422
    assert "limited to 10 qubits" in response.json()["detail"]


def test_api_accepts_noise_parameters_and_rejects_bad_ones():
    client = TestClient(create_app("seed"))
    configuration = client.get("/api/configuration").json()
    ok = client.post("/api/scheduling/grover", json={"configuration": configuration, "simulator": "aer_noisy",
                                                     "shots": 256, "cxError": 1e-4, "readoutError": 0.02})
    assert ok.status_code == 200
    body = ok.json()["result"]
    assert body["noise"]["cxError"] == 1e-4 and 0 <= body["noise"]["hellingerFidelity"] <= 1
    bad = client.post("/api/scheduling/grover", json={"configuration": configuration, "simulator": "aer_noisy",
                                                      "cxError": 0.9})
    assert bad.status_code == 422
