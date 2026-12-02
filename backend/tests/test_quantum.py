from math import sqrt

import pytest
from qiskit import transpile
from qiskit_aer import AerSimulator
from qiskit.quantum_info import Statevector

from backend.app.algorithms.grover import simulate_grover
from backend.app.database.data.seed_loader import load_configuration
from backend.app.quantum.circuit import create_diffusion_operator
from backend.app.quantum.encoding import (
    decode_from_integer,
    decode_schedule,
    encode_schedule,
    encode_to_integer,
)
from backend.app.quantum.oracle import create_phase_oracle
from backend.app.quantum.grover import build_grover_circuit
from backend.app.schemas.scheduling import (
    Classroom,
    Course,
    Lecturer,
    ProblemConfiguration,
    SchedulingConstraint,
    TimeSlot,
)


def test_phase_oracle_flips_only_marked_basis_state():
    oracle = create_phase_oracle(2, {"01"})

    marked = Statevector.from_label("01").evolve(oracle)
    unmarked = Statevector.from_label("00").evolve(oracle)

    assert abs(marked.data[1] + 1) < 1e-12
    assert abs(unmarked.data[0] - 1) < 1e-12


def test_encoding_round_trips_course_order_slot_indexes():
    schedule = [0, 2, 1, 3]

    assert encode_schedule(schedule) == "00100111"
    assert decode_schedule("00100111") == schedule
    assert encode_to_integer(schedule) == int("00100111", 2)
    assert decode_from_integer(int("00100111", 2), 4) == schedule


def test_phase_oracle_handles_dense_marked_sets_and_rejects_bad_encodings():
    dense_oracle = create_phase_oracle(2, {"00", "01", "10"})
    all_marked_oracle = create_phase_oracle(2, {"00", "01", "10", "11"})

    for label, marked in (("00", True), ("01", True), ("10", True), ("11", False)):
        output = Statevector.from_label(label).evolve(dense_oracle)
        amplitude = output.data[int(label, 2)]
        assert abs(amplitude - (-1 if marked else 1)) < 1e-12

    output = Statevector.from_label("10").evolve(all_marked_oracle)
    assert abs(output.data[2] + 1) < 1e-12

    with pytest.raises(ValueError, match="Expected a 2-bit"):
        create_phase_oracle(2, {"2x"})


def test_diffusion_reflects_about_uniform_superposition():
    diffuser = create_diffusion_operator(3)
    uniform = Statevector([1 / sqrt(8)] * 8)

    assert uniform.evolve(diffuser).equiv(uniform)


def test_grover_builder_applies_requested_number_of_iterations_and_measures():
    circuit = build_grover_circuit(2, {"01"}, iterations=3)

    assert circuit.count_ops()["measure"] == 2
    assert circuit.count_ops()["h"] == 2 + 3 * 8
    assert circuit.count_ops()["cx"] == 3 * 2


def test_grover_circuit_amplifies_the_expected_big_endian_bitstring():
    circuit = build_grover_circuit(2, {"01"}, iterations=1)
    backend = AerSimulator()
    counts = backend.run(transpile(circuit, backend), shots=128).result().get_counts()

    assert counts == {"01": 128}


def test_grover_runs_aer_circuit_and_returns_valid_measured_schedules():
    response = simulate_grover(load_configuration(), shots=512, iterations=None, simulator="aer_simulator")

    assert response.result.total_states == 256
    assert response.result.marked_states == 24
    assert response.result.iterations == response.result.optimal_iterations == 2
    assert sum(item.count for item in response.result.measurements) == 512
    assert response.result.measured_success_rate > 0.9
    assert response.timetables
    assert all(timetable.valid and timetable.count for timetable in response.timetables)


def test_grover_counts_padded_encodings_as_unmarked_states():
    configuration = ProblemConfiguration(
        courses=[Course(id="course-1", name="Course", lecturer_id="lecturer-1")],
        lecturers=[Lecturer(id="lecturer-1", name="Lecturer")],
        classrooms=[Classroom(id="room-1", name="Room")],
        timeSlots=[TimeSlot(id=f"slot-{index}", label=f"Slot {index}") for index in range(3)],
        constraints=[SchedulingConstraint(id="one_slot_per_course", label="One slot per course")],
    )

    response = simulate_grover(configuration, shots=512, iterations=None, simulator="aer_simulator")
    measurements = {item.bitstring: item for item in response.result.measurements}

    assert response.result.qubits == 2
    assert response.result.total_states == 4
    assert response.result.marked_states == 3
    assert measurements["11"].valid is False


def test_grover_handles_a_problem_with_no_valid_schedules():
    configuration = load_configuration()
    configuration.classrooms = []

    response = simulate_grover(configuration, shots=64, iterations=None, simulator="aer_simulator")

    assert response.result.marked_states == 0
    assert response.result.success_probability == 0
    assert response.result.measured_success_rate == 0
    assert response.timetables == []
    assert sum(item.count for item in response.result.measurements) == 64


def test_report_figure_circuit_is_the_circuit_the_solver_runs():
    """docs/figures draws the oracle and diffuser as labelled boxes; the solver inlines the same gates.
    Both must be the same unitary, so the report figures are faithful to the code."""
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Operator

    from backend.app.quantum.circuit import create_diffusion_operator
    from backend.app.quantum.grover import build_grover_circuit
    from backend.app.quantum.oracle import create_phase_oracle

    n, marked, iterations = 6, {"000011", "010110", "111000"}, 2
    boxed = QuantumCircuit(n)
    boxed.h(range(n))
    oracle = create_phase_oracle(n, marked).to_gate(label="Oracle")
    diffuser = create_diffusion_operator(n).to_gate(label="Diffuser")
    for _ in range(iterations):
        boxed.append(oracle, range(n))
        boxed.append(diffuser, range(n))
    solver = build_grover_circuit(n, marked, iterations).remove_final_measurements(inplace=False)
    assert Operator(boxed).equiv(Operator(solver))
