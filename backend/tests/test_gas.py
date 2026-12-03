"""Tests for Grover Adaptive Search with the rule-based oracle (small real instances, ideal simulator)."""
from __future__ import annotations

from math import ceil, sqrt

import pytest
from fastapi.testclient import TestClient

from backend.app.algorithms import gas as gas_module
from backend.app.algorithms.bruteforce import exact_optimum
from backend.app.algorithms.gas import gas_circuit, run_gas
from backend.app.engine.cost import build_cost_model, cost_of_bitstring
from backend.app.main import create_app
from backend.app.quantum.cost_oracle import cost_register_size
from backend.app.schemas.scheduling import Course
from backend.app.services.configuration import load_configuration


@pytest.mark.parametrize("seed", range(5))
def test_gas_reaches_the_exact_minimum_on_the_small_instance(seed):
    configuration = load_configuration("unitime-small")
    run = run_gas(configuration, seed=seed)
    assert run.best_cost == exact_optimum(configuration).best_cost


def test_round_log_is_consistent():
    configuration = load_configuration("unitime-loose")
    model = build_cost_model(configuration)
    run = run_gas(configuration, seed=3, rounds_without_improvement=4)
    thresholds = [r.threshold for r in run.rounds]
    assert thresholds[0] == model.penalty                       # starts at y = P
    assert thresholds == sorted(thresholds, reverse=True)       # y only goes down
    assert run.oracle_calls == sum(r.iterations for r in run.rounds) == run.rounds[-1].oracle_calls
    for previous, current in zip(run.rounds, run.rounds[1:]):
        assert current.threshold == (previous.cost if previous.improved else previous.threshold)
    for r in run.rounds:
        assert r.cost == cost_of_bitstring(model, r.bitstring)   # measured timetables are re-checked
        assert r.improved == (r.cost < r.threshold)
    # stops after 4 rounds in a row without improvement, once a valid timetable is known
    assert [r.improved for r in run.rounds[-4:]] == [False] * 4 and run.best_cost < model.penalty
    assert run.best_cost == min(r.cost for r in run.rounds)


def test_iterations_follow_the_bbht_rule():
    """k is drawn from {0, ..., ceil(m) - 1}; m starts at 1, grows by 6/5 per miss, resets on improvement."""
    configuration = load_configuration("unitime-small")
    run = run_gas(configuration, seed=7, rounds_without_improvement=8)
    growth = 1.0
    for r in run.rounds:
        assert 0 <= r.iterations < ceil(growth)
        growth = 1.0 if r.improved else min(growth * 6 / 5, sqrt(256))


def test_iteration_cap_is_respected():
    run = run_gas(load_configuration("unitime-small"), seed=1, rounds_without_improvement=10, max_iterations=1)
    assert max(r.iterations for r in run.rounds) <= 1


def test_gas_never_counts_solutions_classically(monkeypatch):
    """GAS must not need M: it may not call brute force or build the truth-table marked set."""
    assert not hasattr(gas_module, "brute_force") and not hasattr(gas_module, "marked_states")
    from backend.app.algorithms import bruteforce

    def forbidden(*args, **kwargs):
        raise AssertionError("GAS must not enumerate timetables")

    monkeypatch.setattr(bruteforce, "brute_force", forbidden)
    monkeypatch.setattr(bruteforce, "exact_optimum", forbidden)
    monkeypatch.setattr(bruteforce, "marked_states", forbidden)
    assert run_gas(load_configuration("unitime-small"), seed=0).best_cost >= 0


def test_on_round_sees_every_round_as_it_happens():
    """The progress hook is called once per round, in order, with the same rounds the run returns."""
    seen = []
    run = run_gas(load_configuration("unitime-small"), seed=0, on_round=seen.append)
    assert seen == run.rounds
    assert [r.round for r in seen] == list(range(1, len(run.rounds) + 1))


def test_gas_runs_prints_one_progress_line_per_round(capsys):
    from backend.experiments.gas_runs import progress_printer
    run = run_gas(load_configuration("unitime-small"), seed=0, on_round=progress_printer(0, 11, 6))
    lines = [line for line in capsys.readouterr().out.splitlines() if "round" in line]
    assert len(lines) == len(run.rounds)
    assert "oracle calls so far" in lines[-1]


def test_gas_circuit_registers():
    model = build_cost_model(load_configuration("unitime-small"))
    m = cost_register_size(model)
    circuit = gas_circuit(model, model.penalty, 2, m)
    assert circuit.num_qubits == model.num_qubits + m and circuit.num_clbits == model.num_qubits
    assert gas_circuit(model, model.penalty, 0, m).count_ops().get("mcphase", 0) == 0  # k = 0: just sampling


def test_gas_endpoint_returns_rounds_and_effort():
    client = TestClient(create_app())
    configuration = client.get("/api/datasets/unitime-small").json()
    body = client.post("/api/algorithms/gas", json={"configuration": configuration, "seed": 2}).json()
    result = body["result"]
    assert result["algorithm"] == "gas" and result["effortUnit"] == "oracle queries"
    assert result["effort"] == sum(r["iterations"] for r in result["rounds"])
    assert result["dataQubits"] == 8 and result["costQubits"] == 8 and result["circuitRuns"] == len(result["rounds"])
    assert result["bestCost"] == 4 and body["timetables"][0]["valid"]


def test_gas_endpoint_rejects_more_than_16_data_qubits():
    client = TestClient(create_app())
    configuration = load_configuration("seed")
    configuration.courses = [Course(**{**configuration.courses[n % 4].model_dump(), "id": f"X{n}"}) for n in range(9)]
    response = client.post("/api/algorithms/gas", json={"configuration": configuration.model_dump(by_alias=True)})
    assert response.status_code == 422 and "18 data qubits" in response.json()["detail"]
