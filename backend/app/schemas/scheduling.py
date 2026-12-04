from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class APIModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class Course(APIModel):
    id: str
    name: str
    lecturer_id: str = Field(alias="lecturerId")
    classroom_id: str | None = Field(default=None, alias="classroomId")
    duration: int = 1
    available_slots: list[str] = Field(default_factory=list, alias="availableSlots")
    # Real UniTime preferences (soft costs). Negative = preferred, positive = discouraged, 0 = neutral.
    # time_prefs maps slot id -> preference of the class's meeting in that slot.
    time_prefs: dict[str, float] = Field(default_factory=dict, alias="timePrefs")
    room_pref: float = Field(default=0.0, alias="roomPref")


class Lecturer(APIModel):
    id: str
    name: str
    available_slots: list[str] = Field(default_factory=list, alias="availableSlots")


class Classroom(APIModel):
    id: str
    name: str
    capacity: int | None = None
    available_slots: list[str] = Field(default_factory=list, alias="availableSlots")


class TimeSlot(APIModel):
    id: str
    label: str
    day: str = ""
    start: str = ""
    end: str = ""


ConstraintId = Literal[
    "lecturer_conflict", "classroom_conflict", "one_slot_per_course", "lecturer_availability", "student_conflict"
]


class SchedulingConstraint(APIModel):
    id: ConstraintId
    label: str
    description: str = ""
    enabled: bool = True


class StudentGroup(APIModel):
    """Courses attended by the same students: no two of them may share a time slot."""
    id: str
    label: str = ""
    course_ids: list[str] = Field(alias="courseIds")


class ProblemConfiguration(APIModel):
    courses: list[Course]
    lecturers: list[Lecturer]
    classrooms: list[Classroom]
    time_slots: list[TimeSlot] = Field(alias="timeSlots")
    constraints: list[SchedulingConstraint]
    student_groups: list[StudentGroup] = Field(default_factory=list, alias="studentGroups")

    @model_validator(mode="after")
    def require_unique_ids(self) -> "ProblemConfiguration":
        collections = (self.courses, self.lecturers, self.classrooms, self.time_slots)
        names = ("course", "lecturer", "classroom", "time slot")
        for values, name in zip(collections, names):
            if len({item.id for item in values}) != len(values):
                raise ValueError(f"Duplicate {name} IDs are not allowed")
        return self


class CsvUploadRequest(APIModel):
    """The text of an uploaded dataset CSV file (format: backend/app/services/csv_dataset.py)."""
    csv: str


class ScheduleAssignment(APIModel):
    course_id: str = Field(alias="courseId")
    lecturer_id: str | None = Field(default=None, alias="lecturerId")
    classroom_id: str | None = Field(default=None, alias="classroomId")
    slot_id: str = Field(alias="slotId")


class Timetable(APIModel):
    id: str
    assignments: list[ScheduleAssignment]
    valid: bool
    conflicts: list[str] = Field(default_factory=list)
    conflict_courses: list[str] = Field(default_factory=list, alias="conflictCourses")
    bitstring: str | None = None
    count: int | None = None


class ValidationRequest(APIModel):
    configuration: ProblemConfiguration
    assignments: list[ScheduleAssignment]


class AlgorithmResult(APIModel):
    algorithm: Literal["brute-force", "backtracking", "branch-and-bound", "grover", "gas", "qaoa"]
    valid_schedules: int = Field(alias="validSchedules")
    execution_ms: float = Field(alias="executionMs")
    effort: int
    effort_unit: Literal["candidate evaluations", "search nodes", "oracle queries", "circuit runs"] = Field(alias="effortUnit")
    success_probability: float | None = Field(default=None, alias="successProbability")
    iterations: int | None = None
    first_valid_effort: int | None = Field(default=None, alias="firstValidEffort")
    # Cost-function results (engine/cost.py): lowest cost found, whether it is proven optimal,
    # one timetable with that cost, and the penalty P (cost < P means valid).
    best_cost: int | None = Field(default=None, alias="bestCost")
    optimal: bool | None = None
    best_bitstring: str | None = Field(default=None, alias="bestBitstring")
    penalty: int | None = None


class AlgorithmRequest(APIModel):
    configuration: ProblemConfiguration
    iterations: int | None = None
    shots: int = 1024
    simulator: str = "aer_simulator"
    # Used only by the noisy simulator ("aer_noisy"); defaults are hardware-like.
    cx_error: float = Field(default=1e-3, ge=0, le=0.5, alias="cxError")
    readout_error: float = Field(default=0.01, ge=0, lt=0.5, alias="readoutError")
    # Used only by Grover Adaptive Search.
    seed: int | None = None
    rounds_without_improvement: int = Field(default=6, ge=1, le=100, alias="roundsWithoutImprovement")
    # Used only by QAOA: number of layers p.
    layers: int = Field(default=1, ge=1, le=3)


class AlgorithmRunResponse(APIModel):
    result: AlgorithmResult
    timetables: list[Timetable]


class MeasurementResult(APIModel):
    bitstring: str
    count: int
    probability: float
    valid: bool


class NoiseReport(APIModel):
    """Noise scores for one noisy run (see docs/project-qa-guide.md, B12)."""
    cx_error: float = Field(alias="cxError")
    readout_error: float = Field(alias="readoutError")
    ideal_success: float = Field(alias="idealSuccess")
    noisy_success: float = Field(alias="noisySuccess")
    mitigated_success: float | None = Field(default=None, alias="mitigatedSuccess")
    advantage_retention: float | None = Field(default=None, alias="advantageRetention")
    hellinger_fidelity: float = Field(alias="hellingerFidelity")


class QuantumResult(AlgorithmResult):
    algorithm: Literal["grover"] = "grover"
    qubits: int
    shots: int
    simulator: str
    measurements: list[MeasurementResult]
    marked_states: int = Field(alias="markedStates")
    total_states: int = Field(alias="totalStates")
    optimal_iterations: int = Field(alias="optimalIterations")
    measured_success_rate: float = Field(alias="measuredSuccessRate")
    circuit_text: str | None = Field(default=None, alias="circuitText")
    random_guess_probability: float | None = Field(default=None, alias="randomGuessProbability")
    cx_count: int | None = Field(default=None, alias="cxCount")
    circuit_depth: int | None = Field(default=None, alias="circuitDepth")
    noise: NoiseReport | None = None


class QuantumRunResponse(APIModel):
    result: QuantumResult
    timetables: list[Timetable]


class Experiment(APIModel):
    id: str
    created_at: str = Field(alias="createdAt")
    origin: Literal["backend"] = "backend"
    label: str
    courses: int
    slots: int
    search_space: int = Field(alias="searchSpace")
    results: list[AlgorithmResult]


class GasRoundResult(APIModel):
    """One Grover Adaptive Search round: threshold y, iterations k, the measured timetable and its cost."""
    round: int
    threshold: int
    iterations: int
    bitstring: str
    cost: int
    improved: bool
    oracle_calls: int = Field(alias="oracleCalls")


class GasResult(AlgorithmResult):
    algorithm: Literal["gas"] = "gas"
    data_qubits: int = Field(alias="dataQubits")
    cost_qubits: int = Field(alias="costQubits")
    circuit_runs: int = Field(alias="circuitRuns")
    rounds: list[GasRoundResult]


class GasRunResponse(APIModel):
    result: GasResult
    timetables: list[Timetable]


class QaoaResult(AlgorithmResult):
    algorithm: Literal["qaoa"] = "qaoa"
    layers: int
    qubits: int
    gammas: list[float]
    betas: list[float]
    expected_cost: float = Field(alias="expectedCost")
    valid_rate: float = Field(alias="validRate")
    shots_per_run: int = Field(alias="shotsPerRun")
    final_shots: int = Field(alias="finalShots")


class QaoaRunResponse(APIModel):
    result: QaoaResult
    timetables: list[Timetable]


class Job(APIModel):
    """A background GAS or QAOA simulation. `result` is the run response once the job is done."""
    id: str
    algorithm: Literal["gas", "qaoa"]
    status: Literal["queued", "running", "done", "failed"]
    result: dict | None = None
    error: str | None = None
    created_at: str = Field(alias="createdAt")
    finished_at: str | None = Field(default=None, alias="finishedAt")


class JobStarted(APIModel):
    job_id: str = Field(alias="jobId")
