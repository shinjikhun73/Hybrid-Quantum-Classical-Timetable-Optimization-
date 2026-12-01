from __future__ import annotations

from collections.abc import Collection
from math import pi

from qiskit import QuantumCircuit


def create_phase_oracle(num_qubits: int, marked_states: Collection[str]) -> QuantumCircuit:
    """Flip the phase of each marked big-endian computational-basis string."""
    if num_qubits < 1:
        raise ValueError("num_qubits must be at least 1")

    state_count = 1 << num_qubits
    marked = set(marked_states)
    for bitstring in marked:
        if len(bitstring) != num_qubits or set(bitstring) - {"0", "1"}:
            raise ValueError(f"Expected a {num_qubits}-bit binary string, got {bitstring!r}")

    oracle = QuantumCircuit(num_qubits, name="phase_oracle")
    if not marked:
        return oracle

    # Marking every state differs from the identity only by a global phase.
    if len(marked) == state_count:
        oracle.global_phase = pi
        return oracle

    # For dense marked sets, phase-flip the smaller unmarked set and apply
    # a global phase. This preserves the oracle while reducing its gate count.
    apply_global_phase = len(marked) > state_count // 2
    states_to_flip = (
        {format(state, f"0{num_qubits}b") for state in range(state_count)} - marked
        if apply_global_phase
        else marked
    )
    if apply_global_phase:
        oracle.global_phase = pi

    for bitstring in sorted(states_to_flip):
        zero_qubits = [
            qubit
            for qubit, bit in enumerate(reversed(bitstring))
            if bit == "0"
        ]
        if zero_qubits:
            oracle.x(zero_qubits)

        target = num_qubits - 1
        if num_qubits == 1:
            oracle.z(target)
        else:
            oracle.h(target)
            oracle.mcx(list(range(target)), target)
            oracle.h(target)

        if zero_qubits:
            oracle.x(zero_qubits)

    return oracle