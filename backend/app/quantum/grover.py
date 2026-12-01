from __future__ import annotations

from collections.abc import Collection

from qiskit import QuantumCircuit

from backend.app.quantum.circuit import create_diffusion_operator
from backend.app.quantum.oracle import create_phase_oracle


def build_grover_circuit(
    num_qubits: int,
    marked_states: Collection[str],
    iterations: int,
) -> QuantumCircuit:
    """Build and measure a Grover search circuit for the supplied bitstrings."""
    if num_qubits < 1:
        raise ValueError("num_qubits must be at least 1")
    if iterations < 0:
        raise ValueError("iterations must not be negative")

    circuit = QuantumCircuit(num_qubits, num_qubits, name="grover_search")
    circuit.h(range(num_qubits))

    if iterations:
        oracle = create_phase_oracle(num_qubits, marked_states)
        diffuser = create_diffusion_operator(num_qubits)
        for _ in range(iterations):
            circuit.compose(oracle, inplace=True)
            circuit.compose(diffuser, inplace=True)

    circuit.measure(range(num_qubits), range(num_qubits))
    return circuit