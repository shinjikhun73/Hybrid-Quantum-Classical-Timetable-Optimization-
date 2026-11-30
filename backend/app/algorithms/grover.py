"""Backend Grover search simulator.

It computes the marked basis states through the shared validator, then applies
Grover's ideal amplitude formula. This is a real backend experiment path, not
browser mock data. A Qiskit Aer circuit can later replace the measurement
implementation while preserving this public contract.
"""
from __future__ import annotations

from math import asin, ceil, log2, pi, sin, sqrt
from time import perf_counter

from backend.app.algorithms.classical import _allocate_rooms
from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import MeasurementResult, ProblemConfiguration, QuantumResult, QuantumRunResponse, Timetable


MAX_STATES = 65_536


def _bitstring(timetable: Timetable, configuration: ProblemConfiguration) -> str:
    width = max(1, ceil(log2(max(2, len(configuration.time_slots)))))
    indexes = {slot.id: index for index, slot in enumerate(configuration.time_slots)}
    return "".join(format(indexes[assignment.slot_id], f"0{width}b") for assignment in timetable.assignments)


def simulate_grover(configuration: ProblemConfiguration, shots: int, iterations: int | None, simulator: str) -> QuantumRunResponse:
    if not configuration.courses or not configuration.time_slots:
        raise ValueError("At least one course and one time slot are required")
    states = len(configuration.time_slots) ** len(configuration.courses)
    if states > MAX_STATES:
        raise ValueError(f"The backend Grover simulator supports at most {MAX_STATES:,} states; this configuration has {states:,}")
    if shots < 1:
        raise ValueError("shots must be at least 1")

    started = perf_counter()
    slot_ids = [slot.id for slot in configuration.time_slots]
    valid: list[Timetable] = []
    choices = [0] * len(configuration.courses)

    def enumerate_states(index: int) -> None:
        if index == len(choices):
            allocated = _allocate_rooms(configuration, tuple(slot_ids[value] for value in choices))
            if allocated is None:
                return
            timetable = validate(configuration, allocated, f"grover-{len(valid) + 1}")
            if timetable.valid:
                timetable.bitstring = _bitstring(timetable, configuration)
                valid.append(timetable)
            return
        for value in range(len(slot_ids)):
            choices[index] = value
            enumerate_states(index + 1)

    enumerate_states(0)
    marked = len(valid)
    qubits = len(configuration.courses) * max(1, ceil(log2(max(2, len(slot_ids)))))
    optimal = max(0, round((pi / 4) * sqrt(states / marked) - 0.5)) if marked else 0
    used_iterations = optimal if iterations is None else max(0, iterations)
    theta = asin(sqrt(marked / states)) if marked else 0.0
    success = min(1.0, sin((2 * used_iterations + 1) * theta) ** 2) if marked else 0.0
    successful_shots = round(shots * success)
    base, extra = divmod(successful_shots, marked) if marked else (0, 0)
    measurements: list[MeasurementResult] = []
    returned: list[Timetable] = []
    for index, timetable in enumerate(valid):
        count = base + (1 if index < extra else 0)
        if count:
            timetable.count = count
            returned.append(timetable)
            measurements.append(MeasurementResult(bitstring=timetable.bitstring or "", count=count, probability=count / shots, valid=True))
    invalid_shots = shots - successful_shots
    if invalid_shots:
        measurements.append(MeasurementResult(bitstring="other-unmarked-states", count=invalid_shots, probability=invalid_shots / shots, valid=False))

    result = QuantumResult(
        validSchedules=marked,
        executionMs=round((perf_counter() - started) * 1000, 3),
        effort=used_iterations,
        effortUnit="oracle queries",
        successProbability=success,
        iterations=used_iterations,
        qubits=qubits,
        shots=shots,
        simulator=simulator,
        measurements=measurements,
        markedStates=marked,
        totalStates=states,
        optimalIterations=optimal,
        measuredSuccessRate=successful_shots / shots,
        circuitText=f"Ideal Grover simulation: {qubits} search qubits, {marked} marked states, {used_iterations} oracle/diffusion iterations.",
    )
    return QuantumRunResponse(result=result, timetables=returned)
