"""Test run: brute force, backtracking and Grover on the real UniTime data.

Uses the cleaned dataset made by: python -m backend.app.database.pipeline
Run from the repository root:
    python -m backend.app.database.data.try_unitime
"""
from __future__ import annotations

from backend.app.algorithms.backtracking import backtracking
from backend.app.algorithms.bruteforce import brute_force
from backend.app.algorithms.grover import simulate_grover
from backend.app.database.data.unitime_loader import load_unitime_configuration, load_unitime_data


def main() -> None:
    data = load_unitime_data()
    config = load_unitime_configuration()
    print(data["dataset"]["name"])
    print(f"{len(config.courses)} classes, {len(config.time_slots)} slots: "
          + ", ".join(s.label for s in config.time_slots))
    print()

    bf, bf_valid = brute_force(config)
    print(f"Brute force : {bf.valid_schedules} valid | {bf.effort} {bf.effort_unit} "
          f"(first valid at {bf.first_valid_effort}) | {bf.execution_ms} ms")

    bt, _ = backtracking(config)
    print(f"Backtracking: {bt.valid_schedules} valid | {bt.effort} {bt.effort_unit} "
          f"(first valid at {bt.first_valid_effort}) | {bt.execution_ms} ms")

    gr = simulate_grover(config, shots=1024, iterations=None, simulator="aer_simulator").result
    print(f"Grover      : {gr.marked_states} marked of {gr.total_states} | {gr.qubits} qubits | "
          f"{gr.iterations} iterations | success theory {gr.success_probability:.3f}, "
          f"measured {gr.measured_success_rate:.3f} | {gr.execution_ms} ms")

    # Compare with where Purdue really placed these classes
    reference = data.get("reference_solution", {})
    placed = {course: slot for course, slot in reference.items() if slot is not None}
    matches = [t for t in bf_valid
               if all(a.slot_id == str(placed[a.course_id]) for a in t.assignments if a.course_id in placed)]
    print()
    print(f"Purdue placed {len(placed)} of {len(reference)} classes in these slots; "
          f"{len(matches)} valid timetable(s) agree with all of them.")


if __name__ == "__main__":
    main()
