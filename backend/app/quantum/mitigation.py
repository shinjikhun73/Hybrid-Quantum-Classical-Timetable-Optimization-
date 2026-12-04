"""Error mitigation for the GAS circuits: a noise-aware cap on k, and zero-noise extrapolation (ZNE).

Readout mitigation (quantum/noise.py) and post-selection (every measured timetable is re-checked
classically, in algorithms/gas.py) are kept as they are.

Noise-aware cap on k
  Each gate fails with probability p (CX: p, single-qubit gates: p/10, as in quantum/noise.py).
  The expected number of gate errors in a circuit is  E = sum over gates of p_gate.
  Without errors the success rate grows with k; with errors the output drifts toward random guessing.
  We allow the largest k with E(k) <= 1 (predicted circuit fidelity about e^-1 = 0.37): beyond
  that, the extra iteration adds more noise than signal. It needs only the gate counts, not M.

Zero-noise extrapolation (Temme et al. 2017)
  Run the circuit U at noise scale 1, 3 and 5 by "folding" it: U, U U^-1 U, U U^-1 U U^-1 U.
  The folded circuits do the same thing but have 3x and 5x the gates, so 3x and 5x the noise.
  Fit the success rate against the scale and read the fit at scale 0.
  ZNE corrects AVERAGES (a success rate estimated from many shots), not single shots: it cannot
  turn one noisy measurement into a correct timetable.
"""
from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, transpile

from backend.app.engine.cost import CostModel, cost_of_bitstring
from backend.app.quantum.circuit import create_diffusion_operator
from backend.app.quantum.cost_oracle import cost_register_size, threshold_oracle
from backend.app.quantum.noise import BASIS_GATES

ZNE_SCALES = (1, 3, 5)


def to_basis(circuit: QuantumCircuit) -> QuantumCircuit:
    """Compile to the gates the noise model knows (cx, rz, sx, x)."""
    return transpile(circuit, basis_gates=BASIS_GATES, optimization_level=1)


def expected_gate_errors(circuit: QuantumCircuit, cx_error: float) -> float:
    """Expected number of gate errors: p per CX and p/10 per single-qubit gate (basis circuit)."""
    ops = circuit.count_ops()
    single = sum(ops.get(gate, 0) for gate in ("rz", "sx", "x"))
    return cx_error * ops.get("cx", 0) + cx_error / 10 * single


def gas_error_budget(model: CostModel, threshold: int, cx_error: float) -> tuple[float, float]:
    """(errors of the state preparation, errors of ONE Grover iteration = oracle + diffuser)."""
    n, m = model.num_qubits, cost_register_size(model)
    preparation = QuantumCircuit(n + m)
    preparation.h(range(n))
    iteration = QuantumCircuit(n + m)
    iteration.compose(threshold_oracle(model, threshold, m), inplace=True)
    iteration.compose(create_diffusion_operator(n), range(n), inplace=True)
    return (expected_gate_errors(to_basis(preparation), cx_error),
            expected_gate_errors(to_basis(iteration), cx_error))


def noise_aware_iteration_cap(model: CostModel, cx_error: float, threshold: int | None = None,
                              max_expected_errors: float = 1.0) -> int:
    """Largest k with expected gate errors E(k) = E_prep + k * E_iteration <= max_expected_errors."""
    if cx_error <= 0:
        return 1 << model.num_qubits  # no noise: no cap
    preparation, per_iteration = gas_error_budget(model, model.penalty if threshold is None else threshold, cx_error)
    k = 0
    while preparation + (k + 1) * per_iteration <= max_expected_errors:
        k += 1
    return k


def fold(circuit: QuantumCircuit, scale: int) -> QuantumCircuit:
    """Global folding: U -> U (U^-1 U)^((scale-1)/2). Same operation, `scale` times the gates.
    `circuit` must have no measurements. The result is compiled with optimization level 0 so the
    compiler does not cancel the folds."""
    if scale < 1 or scale % 2 == 0:
        raise ValueError("The noise scale must be an odd number >= 1")
    folded = circuit.copy()
    for _ in range((scale - 1) // 2):
        folded.barrier()
        folded.compose(circuit.inverse(), inplace=True)
        folded.barrier()
        folded.compose(circuit, inplace=True)
    return transpile(folded, basis_gates=BASIS_GATES, optimization_level=0)


def with_data_measurement(circuit: QuantumCircuit, data_qubits: int) -> QuantumCircuit:
    measured = circuit.copy()
    measured.add_register(ClassicalRegister(data_qubits, "timetable"))
    measured.measure(range(data_qubits), range(data_qubits))
    return measured


def zero_noise_extrapolate(scales, values) -> dict[str, float]:
    """Read the success rate at noise scale 0 from a straight-line fit and from the exact quadratic
    through the three points (Richardson). Both are clipped to [0, 1], since a rate cannot leave it."""
    scales, values = np.asarray(scales, float), np.asarray(values, float)
    linear = np.polyfit(scales, values, 1)[-1]
    richardson = np.polyfit(scales, values, len(scales) - 1)[-1]
    return {"linear": float(np.clip(linear, 0, 1)), "richardson": float(np.clip(richardson, 0, 1))}


def marked_bitstrings(model: CostModel, threshold: int) -> set[str]:
    """Every data-register bitstring with cost < threshold. ONLY for scoring experiments
    (it lists all timetables classically); GAS itself never uses it."""
    n = model.num_qubits
    return {format(x, f"0{n}b") for x in range(1 << n) if cost_of_bitstring(model, format(x, f"0{n}b")) < threshold}


def success_rate(counts: Mapping[str, int], marked: set[str]) -> float:
    """Share of shots that measured a timetable with cost below the threshold."""
    shots = sum(counts.values())
    return sum(count for bitstring, count in counts.items() if bitstring in marked) / shots
