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
from backend.app.quantum.noise import (
    BASIS_GATES,
    MAX_NOISY_QUBITS,
    advantage_retention,
    build_noise_model,
    distribution_fidelity,
    ideal_distribution,
    readout_mitigated_success,
)
from backend.app.quantum.resources import estimate_resources
from backend.app.schemas.scheduling import (
    MeasurementResult,
    NoiseReport,
    ProblemConfiguration,
    QuantumResult,
    QuantumRunResponse,
    Timetable,
)

MAX_STATES = 65_536
IDEAL_SIMULATORS = {"ideal", "aer_simulator", "statevector", "aer_simulator_statevector",
                    "aer_statevector"}  # the last id is sent by the dashboard's simulator picker
NOISY_SIMULATORS = {"aer_noisy", "noisy"}


def simulate_grover(
    configuration: ProblemConfiguration,
    shots: int,
    iterations: int | None,
    simulator: str,
    cx_error: float = 1e-3,
    readout_error: float = 0.01,
) -> QuantumRunResponse:
    if not configuration.courses or not configuration.time_slots:
        raise ValueError("At least one course and one time slot are required")
    if shots < 1:
        raise ValueError("shots must be at least 1")
    if iterations is not None and iterations < 0:
        raise ValueError("iterations must not be negative")
    simulator_id = simulator.strip().lower()
    noisy = simulator_id in NOISY_SIMULATORS
    if not noisy and simulator_id not in IDEAL_SIMULATORS:
        raise ValueError(
            "Unsupported simulator; use 'aer_simulator' (ideal) or 'aer_noisy' "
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
    if noisy and num_qubits > MAX_NOISY_QUBITS:
        raise ValueError(
            f"Noisy simulation is limited to {MAX_NOISY_QUBITS} qubits; this problem needs {num_qubits}. "
            f"An exact noisy run stores a 2^n x 2^n density matrix ({num_qubits} qubits would need "
            f"{(1 << (2 * num_qubits)) * 16 / 2**30:,.0f} GB). Use the seed dataset (8 qubits) or fewer courses."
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
    if noisy:
        backend = AerSimulator(method="density_matrix", noise_model=build_noise_model(cx_error, readout_error))
        compiled = transpile(circuit, basis_gates=BASIS_GATES, optimization_level=1)
    else:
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
    baseline = marked_count / states
    resources = estimate_resources(num_qubits, marked_count, used_iterations)
    noise_report = None
    if noisy:
        noise_report = NoiseReport(
            cxError=cx_error,
            readoutError=readout_error,
            idealSuccess=theoretical_success,
            noisySuccess=measured_success,
            mitigatedSuccess=(
                readout_mitigated_success(counts, num_qubits, readout_error, marked_states)
                if readout_error > 0 else None
            ),
            advantageRetention=advantage_retention(measured_success, theoretical_success, baseline),
            hellingerFidelity=distribution_fidelity(counts, ideal_distribution(circuit)),
        )
    noise_text = (
        f" Noise: CX error {cx_error:g}, single-qubit error {cx_error / 10:g}, readout error {readout_error:g}."
        if noisy else " Ideal (noise-free) simulation."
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
        simulator="aer_noisy (density matrix)" if noisy else backend.name,
        measurements=measurements,
        markedStates=marked_count,
        totalStates=states,
        optimalIterations=optimal_iterations,
        measuredSuccessRate=measured_success,
        circuitText=(
            f"Qiskit Aer ({backend.name}): {num_qubits} search qubits, "
            f"{marked_count} marked states, {used_iterations} "
            f"oracle/diffusion iterations. Compiled to CX + single-qubit gates: "
            f"{resources.cx_count:,} CX, depth about {resources.depth:,}.{noise_text}"
        ),
        randomGuessProbability=baseline,
        cxCount=resources.cx_count,
        circuitDepth=resources.depth,
        noise=noise_report,
    )
    return QuantumRunResponse(result=result, timetables=returned_timetables)
