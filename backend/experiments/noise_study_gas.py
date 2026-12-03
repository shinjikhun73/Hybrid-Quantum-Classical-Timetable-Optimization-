"""Noise study of the GAS circuit on the loose 8-qubit real instance (Aer trajectory simulation).

For each CX error p and each number of Grover iterations k (threshold y = P: "find a valid timetable"):
  ideal success      exact, from the noise-free statevector
  raw                share of noisy shots that measured a valid timetable
  readout-mitigated  raw after undoing the known readout error
  ZNE                readout-mitigated success at noise scales 1, 3, 5 (gate folding), extrapolated to 0
  cap                the noise-aware cap on k (expected gate errors <= 1)
Then noisy GAS itself, with and without the cap.

Aer's trajectory method: a statevector simulation where every shot draws its own random errors
(statevector + noise model). Every shot simulates the full 16-qubit circuit, so this is slow.

    python -m backend.experiments.noise_study_gas --quick        # tiny run, about 2 minutes
    python -m backend.experiments.noise_study_gas --shots 1000   # full study, a few hours

Writes docs/results/noise_study_gas.md and .csv. ZNE corrects averages over many shots, not single shots.
"""
from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator

from backend.app.algorithms.bruteforce import exact_optimum
from backend.app.algorithms.gas import run_gas
from backend.app.quantum.circuit import create_diffusion_operator
from backend.app.quantum.cost_oracle import cost_register_size, threshold_oracle
from backend.app.quantum.mitigation import (
    ZNE_SCALES,
    expected_gate_errors,
    fold,
    marked_bitstrings,
    noise_aware_iteration_cap,
    success_rate,
    to_basis,
    with_data_measurement,
    zero_noise_extrapolate,
)
from backend.app.quantum.noise import build_noise_model, readout_mitigated_success
from backend.app.services.configuration import load_configuration

DATASET = "unitime-loose"
READOUT_ERROR = 0.01
RESULTS = Path(__file__).resolve().parents[2] / "docs" / "results"


def grover_unitary(model, threshold: int, k: int) -> QuantumCircuit:
    """H on the data register, then k x (threshold oracle, diffuser); no measurement."""
    n, m = model.num_qubits, cost_register_size(model)
    circuit = QuantumCircuit(n + m)
    circuit.h(range(n))
    oracle, diffuser = threshold_oracle(model, threshold, m), create_diffusion_operator(n)
    for _ in range(k):
        circuit.compose(oracle, inplace=True)
        circuit.compose(diffuser, range(n), inplace=True)
    return circuit


def ideal_success(model, circuit: QuantumCircuit, marked: set[str]) -> float:
    state = circuit.copy()
    state.save_statevector()
    simulator = AerSimulator(method="statevector")
    amplitudes = np.asarray(simulator.run(transpile(state, simulator, optimization_level=1)).result().get_statevector())
    n = model.num_qubits
    data_probabilities = (np.abs(amplitudes) ** 2).reshape(-1, 1 << n).sum(axis=0)  # sum out the cost register
    return float(sum(data_probabilities[int(b, 2)] for b in marked))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--quick", action="store_true", help="tiny run: 1e-3 only, k <= 1, 30 shots, 2 GAS seeds")
    parser.add_argument("--gas-seeds", type=int, default=10)
    args = parser.parse_args()
    errors = [1e-3] if args.quick else [1e-4, 1e-3]
    iterations = [0, 1] if args.quick else [0, 1, 2, 3]
    shots = 30 if args.quick else args.shots
    gas_seeds = 2 if args.quick else args.gas_seeds

    configuration = load_configuration(DATASET)
    optimum = exact_optimum(configuration)
    model = optimum.model
    n = model.num_qubits
    threshold = model.penalty
    marked = marked_bitstrings(model, threshold)
    baseline = len(marked) / (1 << n)
    print(f"{DATASET}: {n} data qubits, {len(marked)} valid of {1 << n} (random guess {baseline:.3f}), {shots} shots")

    rows = []
    for p in errors:
        simulator = AerSimulator(method="statevector", noise_model=build_noise_model(p, READOUT_ERROR))
        cap = noise_aware_iteration_cap(model, p)
        for k in iterations:
            start = time.perf_counter()
            unitary = to_basis(grover_unitary(model, threshold, k))
            ideal = ideal_success(model, unitary, marked)
            raw_by_scale, mitigated_by_scale = [], []
            for scale in ZNE_SCALES:
                circuit = with_data_measurement(fold(unitary, scale), n)
                counts = simulator.run(circuit, shots=shots, seed_simulator=1000 * k + scale).result().get_counts()
                raw_by_scale.append(success_rate(counts, marked))
                mitigated_by_scale.append(readout_mitigated_success(counts, n, READOUT_ERROR, marked))
            zne = zero_noise_extrapolate(ZNE_SCALES, mitigated_by_scale)
            row = {"cx_error": p, "k": k, "within_cap": k <= cap, "expected_errors": round(expected_gate_errors(unitary, p), 3),
                   "ideal": round(ideal, 4), "raw": round(raw_by_scale[0], 4),
                   "readout_mitigated": round(mitigated_by_scale[0], 4),
                   "zne_linear": round(zne["linear"], 4), "zne_richardson": round(zne["richardson"], 4),
                   "raw_scale3": round(raw_by_scale[1], 4), "raw_scale5": round(raw_by_scale[2], 4),
                   "seconds": round(time.perf_counter() - start, 1)}
            rows.append(row)
            print(row, flush=True)

    gas_rows = []
    for p in errors:
        simulator = AerSimulator(method="statevector", noise_model=build_noise_model(p, READOUT_ERROR))
        cap = noise_aware_iteration_cap(model, p)
        for label, limit in (("no cap", None), (f"cap k <= {cap}", cap)):
            runs = [run_gas(configuration, seed=seed, simulator=simulator, max_iterations=limit) for seed in range(gas_seeds)]
            gas_rows.append({"cx_error": p, "variant": label,
                             "optimal_runs": sum(r.best_cost == optimum.best_cost for r in runs),
                             "valid_runs": sum(r.best_cost < model.penalty for r in runs), "runs": len(runs),
                             "mean_oracle_calls": round(sum(r.oracle_calls for r in runs) / len(runs), 1),
                             "mean_circuit_runs": round(sum(r.circuit_runs for r in runs) / len(runs), 1)})
            print(gas_rows[-1], flush=True)

    RESULTS.mkdir(parents=True, exist_ok=True)
    suffix = "_quick" if args.quick else ""
    with open(RESULTS / f"noise_study_gas{suffix}.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    lines = [f"# Noise study: GAS circuit on `{DATASET}`", "",
             f"Generated by `python -m backend.experiments.noise_study_gas{' --quick' if args.quick else f' --shots {shots}'}`. "
             f"Aer trajectory simulation (statevector + noise). Depolarizing error p on CX, p/10 on single-qubit gates, "
             f"readout error {READOUT_ERROR}. Threshold y = P (a shot succeeds if it measures a valid timetable). "
             f"{len(marked)} of {1 << n} timetables are valid: random guessing succeeds with {baseline:.3f}. {shots} shots per point.", "",
             "| CX error | k | Within cap? | Expected gate errors | Ideal | Raw | Readout-mitigated | ZNE linear | ZNE Richardson |",
             "|---:|---:|---|---:|---:|---:|---:|---:|---:|"]
    lines += [f"| {r['cx_error']:g} | {r['k']} | {'yes' if r['within_cap'] else 'no'} | {r['expected_errors']} | {r['ideal']:.3f} | "
              f"{r['raw']:.3f} | {r['readout_mitigated']:.3f} | {r['zne_linear']:.3f} | {r['zne_richardson']:.3f} |" for r in rows]
    lines += ["", "## Noisy GAS with and without the noise-aware cap", "",
              f"Exact optimum: cost {optimum.best_cost}. Every measured timetable is re-checked classically (post-selection).", "",
              "| CX error | Variant | Optimal runs | Valid runs | Mean oracle calls | Mean circuit runs |", "|---:|---|---:|---:|---:|---:|"]
    lines += [f"| {r['cx_error']:g} | {r['variant']} | {r['optimal_runs']}/{r['runs']} | {r['valid_runs']}/{r['runs']} | "
              f"{r['mean_oracle_calls']} | {r['mean_circuit_runs']} |" for r in gas_rows]
    lines += ["", "ZNE corrects averages (success rates over many shots), not single shots.", ""]
    (RESULTS / f"noise_study_gas{suffix}.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {RESULTS / f'noise_study_gas{suffix}.md'}")


if __name__ == "__main__":
    main()
