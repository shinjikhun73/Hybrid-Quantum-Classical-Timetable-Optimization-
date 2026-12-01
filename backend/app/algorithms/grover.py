"""Run Grover search on Qiskit Aer and decode measured timetable candidates."""
from __future__ import annotations

from math import asin, ceil, log2, pi, sin, sqrt
from time import perf_counter

from qiskit import transpile
from qiskit_aer import AerSimulator

from backend.app.engine.allocate import allocate_rooms
from backend.app.engine.encoder import decode
from backend.app.engine.validator import validate
from backend.app.quantum.grover import build_grover_circuit
from backend.app.schemas.scheduling import (
    MeasurementResult,
    ProblemConfiguration,
    QuantumResult,
    QuantumRunResponse,
    Timetable,
)

MAX_STATES = 65_536


def simulate_grover(
    configuration: ProblemConfiguration,
    shots: int,
    iterations: int | None,
    simulator: str,
) -> QuantumRunResponse:
    if not configuration.courses or not configuration.time_slots:
        raise ValueError("At least one course and one time slot are required")
    if shots < 1:
        raise ValueError("shots must be at least 1")
    if iterations is not None and iterations < 0:
        raise ValueError("iterations must not be negative")
    if simulator.strip().lower() not in {
        "ideal",
        "aer_simulator",
        "statevector",
        "aer_simulator_statevector",
        "aer_statevector",  # id sent by the dashboard's simulator picker
    }:
        raise ValueError(
            "Unsupported simulator; use 'aer_simulator' "
            "(the legacy 'ideal' value is also accepted)"
        )

    started = perf_counter()
    bits_per_course = max(1, ceil(log2(len(configuration.time_slots))))
    num_qubits = len(configuration.courses) * bits_per_course
    max_qubits = MAX_STATES.bit_length() - 1
    if num_qubits > max_qubits:
        raise ValueError(
            f"The backend Grover simulator supports at most {MAX_STATES:,} states"
        )
    states = 1 << num_qubits

    # Build a truth-table oracle from the same allocator and validator used by
    # the classical solvers. Unused binary encodings remain unmarked.
    valid_timetables: dict[str, Timetable] = {}
    for state in range(states):
        bitstring = format(state, f"0{num_qubits}b")
        slot_ids = decode(configuration, bitstring)
        if slot_ids is None:
            continue
        assignments = allocate_rooms(configuration, slot_ids)
        if assignments is None:
            continue
        timetable = validate(
            configuration, assignments, f"grover-{len(valid_timetables) + 1}"
        )
        if timetable.valid:
            timetable.bitstring = bitstring
            valid_timetables[bitstring] = timetable

    marked_states = set(valid_timetables)
    marked_count = len(marked_states)
    theta = asin(sqrt(marked_count / states)) if marked_count else 0.0
    optimal_iterations = (
        max(0, round(pi / (4 * theta) - 0.5)) if marked_count else 0
    )
    used_iterations = (
        optimal_iterations if iterations is None else iterations
    )
    theoretical_success = (
        sin((2 * used_iterations + 1) * theta) ** 2 if marked_count else 0.0
    )

    circuit = build_grover_circuit(
        num_qubits, marked_states, used_iterations
    )
    backend = AerSimulator(method="statevector")
    compiled = transpile(circuit, backend)
    counts = backend.run(compiled, shots=shots).result().get_counts(compiled)

    measurements = [
        MeasurementResult(
            bitstring=bitstring,
            count=count,
            probability=count / shots,
            valid=bitstring in marked_states,
        )
        for bitstring, count in sorted(
            counts.items(), key=lambda item: (-item[1], item[0])
        )
    ]

    # Decode actual measured bitstrings, then validate them again before
    # returning schedules to the API consumer.
    returned_timetables: list[Timetable] = []
    for measurement in measurements:
        if not measurement.valid:
            continue
        slot_ids = decode(configuration, measurement.bitstring)
        if slot_ids is None:
            continue
        assignments = allocate_rooms(configuration, slot_ids)
        if assignments is None:
            continue
        timetable = validate(
            configuration,
            assignments,
            f"grover-measured-{measurement.bitstring}",
        )
        if timetable.valid:
            timetable.bitstring = measurement.bitstring
            timetable.count = measurement.count
            returned_timetables.append(timetable)

    measured_success = (
        sum(item.count for item in measurements if item.valid) / shots
    )
    result = QuantumResult(
        validSchedules=marked_count,
        executionMs=round((perf_counter() - started) * 1000, 3),
        effort=used_iterations,
        effortUnit="oracle queries",
        successProbability=theoretical_success,
        iterations=used_iterations,
        qubits=num_qubits,
        shots=shots,
        simulator=backend.name,
        measurements=measurements,
        markedStates=marked_count,
        totalStates=states,
        optimalIterations=optimal_iterations,
        measuredSuccessRate=measured_success,
        circuitText=(
            f"Qiskit Aer ({backend.name}): {num_qubits} search qubits, "
            f"{marked_count} marked states, {used_iterations} "
            "oracle/diffusion iterations."
        ),
    )
    return QuantumRunResponse(result=result, timetables=returned_timetables)
