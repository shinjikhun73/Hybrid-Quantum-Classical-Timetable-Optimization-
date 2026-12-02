"""Hardware-like noise for the Grover circuit, readout mitigation and noise scores.

Noise model (applied after transpiling to the CX + single-qubit basis real devices use):
  - two-qubit depolarizing error `cx_error` on every CX gate
  - single-qubit depolarizing error `cx_error / 10` on every sx, x, rz gate
  - symmetric readout error `readout_error` on every measured qubit
"""
from __future__ import annotations

from collections.abc import Collection, Mapping

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector, hellinger_fidelity
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error

BASIS_GATES = ["cx", "rz", "sx", "x"]
# Exact noisy simulation stores a 2^n x 2^n density matrix: 10 qubits = 16 MB, 16 qubits = 64 GB.
MAX_NOISY_QUBITS = 10


def build_noise_model(cx_error: float, readout_error: float) -> NoiseModel:
    model = NoiseModel(basis_gates=BASIS_GATES)
    if cx_error > 0:
        model.add_all_qubit_quantum_error(depolarizing_error(cx_error / 10, 1), ["sx", "x", "rz"])
        model.add_all_qubit_quantum_error(depolarizing_error(cx_error, 2), ["cx"])
    if readout_error > 0:
        model.add_all_qubit_readout_error(
            ReadoutError([[1 - readout_error, readout_error], [readout_error, 1 - readout_error]])
        )
    return model


def ideal_distribution(circuit: QuantumCircuit) -> dict[str, float]:
    """Exact noise-free output probabilities (keys use the same bit order as measured counts)."""
    return Statevector(circuit.remove_final_measurements(inplace=False)).probabilities_dict()


def readout_mitigated_success(
    counts: Mapping[str, int], num_qubits: int, readout_error: float, marked: Collection[str]
) -> float:
    """Tensored readout mitigation: undo the same 2x2 confusion matrix on every qubit,
    clip negative quasi-probabilities, renormalise, and return the valid share."""
    inverse = np.linalg.inv(np.array([[1 - readout_error, readout_error], [readout_error, 1 - readout_error]]))
    shots = sum(counts.values())
    vector = np.zeros(1 << num_qubits)
    for bitstring, count in counts.items():
        vector[int(bitstring, 2)] = count / shots
    tensor = vector.reshape([2] * num_qubits)
    for axis in range(num_qubits):
        tensor = np.moveaxis(np.tensordot(inverse, tensor, axes=([1], [axis])), 0, axis)
    mitigated = np.clip(tensor.reshape(-1), 0, None)
    mitigated /= mitigated.sum()
    return float(sum(mitigated[int(bitstring, 2)] for bitstring in marked))


def advantage_retention(noisy: float, ideal: float, baseline: float) -> float | None:
    """1 = noise changed nothing, 0 = no better than random guessing (can dip slightly below 0)."""
    if ideal - baseline <= 1e-12:
        return None
    return (noisy - baseline) / (ideal - baseline)


def distribution_fidelity(counts: Mapping[str, int], ideal: Mapping[str, float]) -> float:
    return float(hellinger_fidelity(dict(counts), dict(ideal)))
