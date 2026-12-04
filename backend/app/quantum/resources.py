"""Size of the Grover circuit once compiled to the CX + single-qubit basis real devices use.

Transpiling the full 16-qubit circuit takes about 40 seconds, too slow for an API call.
Every multi-controlled gate on n qubits compiles to the same CX count, so we transpile one
such gate per qubit count (cached) and multiply. The CX count is exact; the depth is a close
estimate (within about 2% of a full transpile for this project's circuits).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from qiskit import QuantumCircuit, transpile

from backend.app.quantum.noise import BASIS_GATES


@dataclass(frozen=True)
class CircuitResources:
    cx_count: int
    depth: int


@lru_cache(maxsize=32)
def _multi_controlled_cost(num_qubits: int) -> tuple[int, int]:
    circuit = QuantumCircuit(num_qubits)
    circuit.mcx(list(range(num_qubits - 1)), num_qubits - 1)
    compiled = transpile(circuit, basis_gates=BASIS_GATES, optimization_level=1)
    return compiled.count_ops().get("cx", 0), compiled.depth()


def estimate_resources(num_qubits: int, marked_count: int, iterations: int) -> CircuitResources:
    """One multi-controlled Z per oracle term plus one in the diffuser, per iteration.
    The oracle flips min(M, N - M) states (see quantum/oracle.py)."""
    if num_qubits < 2 or iterations == 0:
        return CircuitResources(cx_count=0, depth=2)
    states = 1 << num_qubits
    oracle_terms = 0 if marked_count in (0, states) else min(marked_count, states - marked_count)
    gates = iterations * (oracle_terms + 1)
    cx, depth = _multi_controlled_cost(num_qubits)
    return CircuitResources(cx_count=gates * cx, depth=gates * depth + 2)
