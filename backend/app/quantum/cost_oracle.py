"""Rule-based threshold oracle: marks every timetable whose cost is below a threshold y.

It is built from the cost terms of engine/cost.py (the constraint list), NOT from a truth table:
no timetable is evaluated classically, and nobody needs to know how many timetables are marked.

Registers
  data register   2 qubits per course, the slot index (same bit order as engine/encoder.py)
  cost register   m qubits; after step 3 it holds f(x) - y in two's complement

Steps (Gilliam et al., "Grover Adaptive Search for Constrained Polynomial Binary Optimization", 2021)
  1. H on every cost qubit: the cost register holds every value k at once.
  2. For each cost term (weight w, conditions "course i in slot s ..."): on every cost qubit j,
     a phase rotation of 2*pi*w*2^j / 2^m, controlled on the term's conditions. Summed over the
     terms this writes the phase  e^(2*pi*i * f(x) * k / 2^m)  -- the cost is stored in the phase.
     One more (uncontrolled) rotation per cost qubit subtracts the threshold y.
  3. Inverse QFT: the phase becomes the number  (f(x) - y) mod 2^m  in the cost register.
  4. Z on the most significant cost qubit (the sign bit): it is 1 exactly when f(x) - y < 0,
     so the phase of every timetable with f(x) < y is flipped.
  5. Undo steps 1-3 in reverse order, so the cost register returns to |0>.

The cost register is big enough that f(x) - y never wraps around (sized from the cost terms
only, see cost_register_size), so the sign bit is always right.
"""
from __future__ import annotations

from math import pi

from qiskit import QuantumCircuit

from backend.app.engine.cost import CostModel


def cost_register_size(model: CostModel, max_threshold: int | None = None) -> int:
    """Smallest m with  -2^(m-1) <= f(x) - y <= 2^(m-1) - 1  for every timetable and threshold.

    f(x) is between 0 and model.max_cost (a bound from the terms, no enumeration); the threshold y
    is between 0 and max_threshold (default: the penalty P, the first threshold GAS uses)."""
    largest_threshold = model.penalty if max_threshold is None else max_threshold
    m = 1
    while not (model.max_cost <= (1 << (m - 1)) - 1 and largest_threshold <= (1 << (m - 1))):
        m += 1
    return m


def data_qubit(model: CostModel, course: int, bit: int) -> int:
    """Qubit of one bit of a course's slot index (bit 0 = most significant, as in the bitstring).
    Qiskit prints qubit 0 on the right, so bitstring position p is qubit (n - 1 - p)."""
    position = course * model.bits + bit
    return model.num_qubits - 1 - position


def condition_qubits(model: CostModel, conditions: tuple[tuple[int, int], ...]) -> tuple[list[int], list[int]]:
    """Control qubits of a term, and the ones that must be 0 (wrapped in X gates)."""
    controls, zeros = [], []
    for course, slot in conditions:
        pattern = format(slot, f"0{model.bits}b")
        for bit, value in enumerate(pattern):
            qubit = data_qubit(model, course, bit)
            controls.append(qubit)
            if value == "0":
                zeros.append(qubit)
    return controls, zeros


def grouped_terms(model: CostModel) -> dict[tuple[tuple[int, int], ...], int]:
    """Terms with the same conditions are merged (their weights add), so each group is written once."""
    groups: dict[tuple[tuple[int, int], ...], int] = {}
    for term in model.terms:
        key = tuple(sorted(term.conditions))
        groups[key] = groups.get(key, 0) + term.weight
    return {key: weight for key, weight in groups.items() if weight}


def qft(num_qubits: int) -> QuantumCircuit:
    """Quantum Fourier transform: |v> -> sum_k e^(2*pi*i*v*k / 2^m) |k> / sqrt(2^m) (qubit 0 = least significant)."""
    circuit = QuantumCircuit(num_qubits, name="QFT")
    for target in reversed(range(num_qubits)):
        circuit.h(target)
        for control in reversed(range(target)):
            circuit.cp(pi / (1 << (target - control)), control, target)
    for qubit in range(num_qubits // 2):
        circuit.swap(qubit, num_qubits - 1 - qubit)
    return circuit


def inverse_qft(num_qubits: int) -> QuantumCircuit:
    circuit = qft(num_qubits).inverse()
    circuit.name = "QFT†"
    return circuit


def add_cost(model: CostModel, cost_qubits: int, threshold: int) -> QuantumCircuit:
    """Steps 1-3: |x>|0>  ->  |x>|(f(x) - threshold) mod 2^m>."""
    n, m = model.num_qubits, cost_qubits
    circuit = QuantumCircuit(n + m, name="cost")
    cost = list(range(n, n + m))  # cost qubit j has value 2^j
    circuit.h(cost)
    for conditions, weight in grouped_terms(model).items():
        controls, zeros = condition_qubits(model, conditions)
        if zeros:
            circuit.x(zeros)
        for j, qubit in enumerate(cost):
            if (weight << j) % (1 << m) == 0:
                continue  # a rotation by a whole multiple of 2*pi does nothing
            circuit.mcp(2 * pi * weight * (1 << j) / (1 << m), controls, qubit)
        if zeros:
            circuit.x(zeros)
    for j, qubit in enumerate(cost):  # subtract the threshold
        circuit.p(-2 * pi * threshold * (1 << j) / (1 << m), qubit)
    circuit.compose(inverse_qft(m), cost, inplace=True)
    return circuit


def threshold_oracle(model: CostModel, threshold: int, cost_qubits: int | None = None) -> QuantumCircuit:
    """Flip the phase of every timetable with cost < threshold; the cost register ends in |0>."""
    m = cost_register_size(model) if cost_qubits is None else cost_qubits
    if not 0 <= threshold <= 1 << (m - 1):
        raise ValueError(f"Threshold {threshold} does not fit a {m}-qubit cost register")
    if model.max_cost > (1 << (m - 1)) - 1:
        raise ValueError(f"A {m}-qubit cost register is too small for costs up to {model.max_cost}")
    compute = add_cost(model, m, threshold)
    circuit = QuantumCircuit(model.num_qubits + m, name=f"oracle(y={threshold})")
    circuit.compose(compute, inplace=True)
    circuit.z(model.num_qubits + m - 1)           # step 4: sign bit = 1  <=>  f(x) < y
    circuit.compose(compute.inverse(), inplace=True)  # step 5: uncompute
    return circuit
