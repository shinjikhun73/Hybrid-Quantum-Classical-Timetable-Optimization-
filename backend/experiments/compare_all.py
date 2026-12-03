"""The 4-solver comparison on ONE instance and ONE cost function: one table, Markdown + CSV.

    python -m backend.experiments.compare_all unitime          # main instance (16 data qubits)
    python -m backend.experiments.compare_all unitime-loose    # 8-qubit instance with the noise columns

Brute force and branch-and-bound run here (seconds). GAS and QAOA results are read from the files
their own experiments wrote, so only results we actually got appear in the table:
    docs/results/gas_<dataset>.csv          python -m backend.experiments.gas_runs <dataset>
    docs/results/qaoa_<dataset>.csv         python -m backend.experiments.qaoa_runs <dataset>
    docs/results/noise_study_gas.csv        python -m backend.experiments.noise_study_gas   (unitime-loose only)
A missing file gives "not run yet" in the table, never an invented number.

Columns
  best cost        lowest cost found (over all runs/seeds for GAS and QAOA)
  optimal?         equals the exact minimum from brute force (for GAS / QAOA: runs that reached it)
  effort           evaluations / search nodes / oracle calls / circuit runs (mean over seeds)
  qubits, CX/depth compiled to cx, rz, sx, x; GAS: one Grover iteration (oracle + diffuser); QAOA: the whole circuit
  success ideal    probability that ONE shot returns a valid timetable (cost < P), noise-free
                   GAS: one circuit with k = 1 and y = P (exact);  QAOA: valid rate of the final run (4,096 shots)
  success at 1e-3  the same probability with CX error 1e-3 (readout error 0.01): raw -> mitigated
                   (mitigated = readout mitigation, then zero-noise extrapolation, linear fit)
Clock times of quantum methods are simulator times, labelled "simulated".
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
from statistics import mean

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator

from backend.app.algorithms.branch_and_bound import branch_and_bound
from backend.app.algorithms.bruteforce import brute_force, exact_optimum
from backend.app.algorithms.qaoa import qaoa_circuit, run_qaoa
from backend.app.quantum.circuit import create_diffusion_operator
from backend.app.quantum.cost_oracle import cost_register_size, threshold_oracle
from backend.app.quantum.mitigation import (
    ZNE_SCALES,
    fold,
    marked_bitstrings,
    success_rate,
    to_basis,
    with_data_measurement,
    zero_noise_extrapolate,
)
from backend.app.quantum.noise import build_noise_model, readout_mitigated_success
from backend.app.services.configuration import load_configuration

RESULTS = Path(__file__).resolve().parents[2] / "docs" / "results"
NOISE_DATASET = "unitime-loose"   # the noise experiments run on this 8-qubit instance
CX_ERROR, READOUT_ERROR = 1e-3, 0.01
QAOA_LAYERS = 3
NA = "N/A"


def read_csv(name: str) -> list[dict] | None:
    path = RESULTS / name
    if not path.exists():
        return None
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def compiled(circuit: QuantumCircuit) -> tuple[int, int]:
    circuit = to_basis(circuit)
    return circuit.count_ops().get("cx", 0), circuit.depth()


def gas_ideal_success(model) -> float:
    """Exact probability that one GAS circuit with k = 1 and y = P measures a valid timetable."""
    n, m = model.num_qubits, cost_register_size(model)
    circuit = QuantumCircuit(n + m)
    circuit.h(range(n))
    circuit.compose(threshold_oracle(model, model.penalty, m), inplace=True)
    circuit.compose(create_diffusion_operator(n), range(n), inplace=True)
    circuit.save_statevector()
    simulator = AerSimulator(method="statevector")
    state = np.asarray(simulator.run(transpile(circuit, simulator, optimization_level=1)).result().get_statevector())
    data = (np.abs(state) ** 2).reshape(-1, 1 << n).sum(axis=0)
    return float(sum(data[int(b, 2)] for b in marked_bitstrings(model, model.penalty)))


def gas_iteration_size(model) -> tuple[int, int]:
    n, m = model.num_qubits, cost_register_size(model)
    iteration = QuantumCircuit(n + m)
    iteration.compose(threshold_oracle(model, model.penalty, m), inplace=True)
    iteration.compose(create_diffusion_operator(n), range(n), inplace=True)
    return compiled(iteration)


def noisy_valid_rate(model, circuit_without_measurement: QuantumCircuit, shots: int) -> tuple[float, float]:
    """(raw, mitigated) valid rate at CX error 1e-3: readout mitigation, then ZNE (linear) over scales 1, 3, 5."""
    simulator = AerSimulator(method="statevector", noise_model=build_noise_model(CX_ERROR, READOUT_ERROR))
    marked = marked_bitstrings(model, model.penalty)
    unitary = to_basis(circuit_without_measurement)
    raw, mitigated = None, []
    for scale in ZNE_SCALES:
        circuit = with_data_measurement(fold(unitary, scale), model.num_qubits)
        counts = simulator.run(circuit, shots=shots, seed_simulator=scale).result().get_counts()
        if scale == 1:
            raw = success_rate(counts, marked)
        mitigated.append(readout_mitigated_success(counts, model.num_qubits, READOUT_ERROR, marked))
    return raw, zero_noise_extrapolate(ZNE_SCALES, mitigated)["linear"]


def fmt(value, digits: int = 4) -> str:
    return value if isinstance(value, str) else f"{value:.{digits}f}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dataset")
    parser.add_argument("--noise-shots", type=int, default=2000, help="shots per noise scale for QAOA at 1e-3")
    args = parser.parse_args()
    dataset = args.dataset
    configuration = load_configuration(dataset)
    optimum = exact_optimum(configuration)
    model = optimum.model
    n = model.num_qubits
    with_noise = dataset == NOISE_DATASET
    no_noise_reason = "N/A (noise study runs on the 8-qubit instance)"
    rows = []

    brute, _ = brute_force(configuration)
    rows.append({"method": "Brute force", "best_cost": brute.best_cost, "optimal": "yes (exact)",
                 "effort": f"{brute.effort:,} cost evaluations", "qubits": NA, "cx_depth": NA,
                 "success_ideal": NA, "success_noisy": NA, "time": f"{brute.execution_ms:.0f} ms"})
    bnb, _ = branch_and_bound(configuration)
    rows.append({"method": "Branch-and-bound", "best_cost": bnb.best_cost,
                 "optimal": "yes (proven)" if bnb.best_cost == optimum.best_cost else "no",
                 "effort": f"{bnb.effort:,} search nodes", "qubits": NA, "cx_depth": NA,
                 "success_ideal": NA, "success_noisy": NA, "time": f"{bnb.execution_ms:.0f} ms"})

    # GAS: results from gas_runs; circuit size and ideal success computed here.
    gas = read_csv(f"gas_{dataset}.csv")
    cx, depth = gas_iteration_size(model)
    gas_row = {"method": "GAS (rule-based oracle)", "qubits": n + cost_register_size(model),
               "cx_depth": f"{cx:,} / {depth:,} per iteration", "success_ideal": fmt(gas_ideal_success(model))}
    if gas is None:
        gas_row.update(best_cost="not run yet", optimal="not run yet",
                       effort=f"run `python -m backend.experiments.gas_runs {dataset}`", time=NA)
    else:
        seeds = sorted({r["seed"] for r in gas})
        per_seed = [[r for r in gas if r["seed"] == s] for s in seeds]
        best = [min(int(r["cost"]) for r in rounds) for rounds in per_seed]
        calls = [int(rounds[-1]["oracle_calls"]) for rounds in per_seed]
        gas_row.update(best_cost=min(best), optimal=f"{sum(b == optimum.best_cost for b in best)}/{len(best)} runs",
                       effort=f"{mean(calls):.1f} oracle calls, {mean(len(r) for r in per_seed):.1f} circuit runs (mean)",
                       time="see gas_" + dataset + ".md (simulated)")
    if with_noise:
        noise = read_csv("noise_study_gas.csv")
        point = [r for r in noise or [] if float(r["cx_error"]) == CX_ERROR and r["k"] == "1"]
        gas_row["success_noisy"] = (f"{float(point[0]['raw']):.4f} -> {float(point[0]['zne_linear']):.4f}" if point
                                    else "not run yet (python -m backend.experiments.noise_study_gas)")
    else:
        gas_row["success_noisy"] = no_noise_reason
    rows.append(gas_row)

    # QAOA: results from qaoa_runs; the noisy point is simulated here (small circuit).
    qaoa = read_csv(f"qaoa_{dataset}.csv")
    cx, depth = compiled(qaoa_circuit(model, [0.5] * QAOA_LAYERS, [0.5] * QAOA_LAYERS, measure=False))
    qaoa_row = {"method": f"QAOA (p = {QAOA_LAYERS})", "qubits": n, "cx_depth": f"{cx:,} / {depth:,}"}
    runs = [r for r in qaoa or [] if r["p"] == str(QAOA_LAYERS)]
    if not runs:
        qaoa_row.update(best_cost="not run yet", optimal="not run yet", success_ideal="not run yet",
                        effort=f"run `python -m backend.experiments.qaoa_runs {dataset}`", time=NA)
    else:
        qaoa_row.update(best_cost=min(int(r["best_cost"]) for r in runs),
                        optimal=f"{sum(r['optimal'] == 'True' for r in runs)}/{len(runs)} runs",
                        effort=f"{mean(int(r['circuit_runs']) for r in runs):.1f} circuit runs x 512 shots (mean)",
                        success_ideal=fmt(mean(float(r["valid_rate"]) for r in runs)),
                        time=f"{mean(float(r['simulated_seconds']) for r in runs):.1f} s (simulated)")
    if with_noise:
        run = run_qaoa(configuration, layers=QAOA_LAYERS, seed=0)  # angles for the noisy point
        raw, mitigated = noisy_valid_rate(model, qaoa_circuit(model, run.gammas, run.betas, measure=False), args.noise_shots)
        qaoa_row["success_noisy"] = f"{raw:.4f} -> {mitigated:.4f}"
    else:
        qaoa_row["success_noisy"] = no_noise_reason
    rows.append(qaoa_row)

    header = ["Method", "Best cost", "Optimal?", "Effort", "Qubits", "CX / depth", "Success ideal",
              f"Success at {CX_ERROR:g} noise (raw -> mitigated)", "Time"]
    keys = ["method", "best_cost", "optimal", "effort", "qubits", "cx_depth", "success_ideal", "success_noisy", "time"]
    RESULTS.mkdir(parents=True, exist_ok=True)
    with open(RESULTS / f"comparison_{dataset}.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows([[row[k] for k in keys] for row in rows])
    lines = [f"# Four solvers, one cost function: `{dataset}`", "",
             f"Generated by `python -m backend.experiments.compare_all {dataset}`. {n} data qubits, "
             f"{1 << n:,} timetables, {len(optimum.valid_slots)} valid. Exact optimum: cost {optimum.best_cost} "
             f"(penalty P = {model.penalty}). Random guessing finds a valid timetable with probability "
             f"{len(optimum.valid_slots) / (1 << n):.5f}.", "",
             "| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(row[k]) for k in keys) + " |" for row in rows]
    lines += ["", "- Success = probability that one shot returns a valid timetable (cost < P). GAS: one circuit "
              "with k = 1 at y = P, exact. QAOA: mean valid rate of the final runs.",
              f"- Mitigated = readout mitigation, then zero-noise extrapolation (gate folding 1x/3x/5x, linear fit). "
              "ZNE corrects averages over many shots, not single shots.",
              "- Brute force and branch-and-bound times are real; quantum times are simulator times."]
    (RESULTS / f"comparison_{dataset}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
