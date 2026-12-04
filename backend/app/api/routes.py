from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from backend.app.algorithms.branch_and_bound import branch_and_bound
from backend.app.algorithms.classical import backtracking, brute_force
from backend.app.algorithms.gas import simulate_gas
from backend.app.algorithms.grover import simulate_grover
from backend.app.algorithms.qaoa import simulate_qaoa
from backend.app.engine.limits import SearchSpaceTooLarge, check_classical_search_space
from backend.app.engine.validator import validate
from backend.app.services.configuration import DATASETS, load_configuration
from backend.app.services.csv_dataset import CsvDatasetError, build_configuration
from backend.app.services.jobs import JobAlreadyRunning
from backend.app.schemas.scheduling import AlgorithmRequest, CsvUploadRequest, AlgorithmRunResponse, Experiment, GasRunResponse, Job, JobStarted, QaoaRunResponse, ProblemConfiguration, QuantumRunResponse, Timetable, ValidationRequest

router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": "backend"}


@router.get("/configuration", response_model=ProblemConfiguration)
def get_configuration(request: Request) -> ProblemConfiguration:
    return request.app.state.configuration.get()


@router.post("/configuration", response_model=ProblemConfiguration)
def save_configuration(configuration: ProblemConfiguration, request: Request) -> ProblemConfiguration:
    return request.app.state.configuration.save(configuration)


@router.get("/datasets")
def datasets(request: Request) -> list[dict[str, object]]:
    """Every dataset the backend can serve; `active` marks the one loaded at startup."""
    items = []
    for dataset_id, (name, _) in DATASETS.items():
        configuration = load_configuration(dataset_id)
        slots = len(configuration.time_slots)
        items.append({"id": dataset_id, "name": name, "courses": len(configuration.courses), "timeSlots": slots,
                      "qubits": len(configuration.courses) * max(1, (slots - 1).bit_length()),
                      "active": dataset_id == request.app.state.configuration.dataset})
    return items


@router.get("/datasets/active", response_model=ProblemConfiguration)
def active_dataset(request: Request) -> ProblemConfiguration:
    return request.app.state.configuration.get()


@router.post("/datasets/csv", response_model=ProblemConfiguration)
def dataset_from_csv(payload: CsvUploadRequest) -> ProblemConfiguration:
    """Build a dataset from an uploaded CSV file (sent as text); the dashboard loads it like any dataset."""
    try:
        return build_configuration(payload.csv)
    except CsvDatasetError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)) from error


@router.get("/datasets/{dataset_id}", response_model=ProblemConfiguration)
def dataset(dataset_id: str) -> ProblemConfiguration:
    """A fresh copy of one dataset; the dashboard loads it into its working configuration."""
    if dataset_id not in DATASETS:
        raise HTTPException(status_code=404, detail=f"Unknown dataset {dataset_id!r}")
    return load_configuration(dataset_id)


@router.post("/scheduling/validate", response_model=Timetable)
def validate_schedule(payload: ValidationRequest) -> Timetable:
    return validate(payload.configuration, payload.assignments)


CLASSICAL_SOLVERS = {"brute-force": brute_force, "backtracking": backtracking, "branch-and-bound": branch_and_bound}


def _check_classical(payload: AlgorithmRequest) -> None:
    """Classical solvers enumerate or search the whole space: refuse more than 2^20 timetables."""
    try:
        check_classical_search_space(payload.configuration)
    except SearchSpaceTooLarge as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)) from error


def _run_classical(payload: AlgorithmRequest, algorithm: str) -> AlgorithmRunResponse:
    _check_classical(payload)
    try:
        result, timetables = CLASSICAL_SOLVERS[algorithm](payload.configuration)
    except ValueError as error:  # e.g. a course without a fixed room
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)) from error
    return AlgorithmRunResponse(result=result, timetables=timetables)


@router.post("/scheduling/brute-force", response_model=AlgorithmRunResponse)
@router.post("/algorithms/brute-force", response_model=AlgorithmRunResponse)
def run_brute_force(payload: AlgorithmRequest) -> AlgorithmRunResponse:
    return _run_classical(payload, "brute-force")


@router.post("/scheduling/backtracking", response_model=AlgorithmRunResponse)
@router.post("/algorithms/backtracking", response_model=AlgorithmRunResponse)
def run_backtracking(payload: AlgorithmRequest) -> AlgorithmRunResponse:
    return _run_classical(payload, "backtracking")


@router.post("/scheduling/branch-and-bound", response_model=AlgorithmRunResponse)
@router.post("/algorithms/branch-and-bound", response_model=AlgorithmRunResponse)
def run_branch_and_bound(payload: AlgorithmRequest) -> AlgorithmRunResponse:
    """Exact minimum-cost timetable (the classical solver of the 4-solver comparison)."""
    return _run_classical(payload, "branch-and-bound")


def _run_grover(payload: AlgorithmRequest) -> QuantumRunResponse:
    try:
        return simulate_grover(payload.configuration, payload.shots, payload.iterations, payload.simulator,
                               cx_error=payload.cx_error, readout_error=payload.readout_error)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)) from error


@router.post("/scheduling/grover", response_model=QuantumRunResponse)
@router.post("/algorithms/grover", response_model=QuantumRunResponse)
def run_grover(payload: AlgorithmRequest) -> QuantumRunResponse:
    return _run_grover(payload)


@router.post("/scheduling/gas", response_model=GasRunResponse)
@router.post("/algorithms/gas", response_model=GasRunResponse)
def run_gas_route(payload: AlgorithmRequest) -> GasRunResponse:
    """Grover Adaptive Search with the rule-based oracle (ideal simulator). Max 16 data qubits.
    The 16-qubit instance needs a 24-qubit simulation and can take many minutes."""
    try:
        return simulate_gas(payload.configuration, payload.rounds_without_improvement, payload.seed)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)) from error


@router.post("/scheduling/qaoa", response_model=QaoaRunResponse)
@router.post("/algorithms/qaoa", response_model=QaoaRunResponse)
def run_qaoa_route(payload: AlgorithmRequest) -> QaoaRunResponse:
    """QAOA with `layers` (p = 1..3) on the same cost function (ideal simulator). Max 16 data qubits."""
    try:
        return simulate_qaoa(payload.configuration, payload.layers, payload.seed)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)) from error


# Heavy simulations as background jobs: the start request returns at once and the client polls the job.
# This keeps the small server answering other requests (and /api/health) while a simulation runs.
QUANTUM_JOBS = {
    "gas": lambda payload: simulate_gas(payload.configuration, payload.rounds_without_improvement, payload.seed),
    "qaoa": lambda payload: simulate_qaoa(payload.configuration, payload.layers, payload.seed),
}


def _start_job(algorithm: str, payload: AlgorithmRequest, request: Request) -> JobStarted:
    """Start one GAS or QAOA job; answer 409 if another heavy job is still running."""
    try:
        job = request.app.state.jobs.start(algorithm, lambda: QUANTUM_JOBS[algorithm](payload))
    except JobAlreadyRunning as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    return JobStarted(jobId=job.id)


@router.post("/jobs/gas", response_model=JobStarted, status_code=status.HTTP_202_ACCEPTED)
def start_gas_job(payload: AlgorithmRequest, request: Request) -> JobStarted:
    """Start Grover Adaptive Search in the background; poll GET /api/jobs/{jobId} for the result."""
    return _start_job("gas", payload, request)


@router.post("/jobs/qaoa", response_model=JobStarted, status_code=status.HTTP_202_ACCEPTED)
def start_qaoa_job(payload: AlgorithmRequest, request: Request) -> JobStarted:
    """Start QAOA in the background; poll GET /api/jobs/{jobId} for the result."""
    return _start_job("qaoa", payload, request)


@router.get("/jobs/{job_id}", response_model=Job, response_model_exclude_none=True)
def get_job(job_id: str, request: Request) -> Job:
    """Status of one job, with `result` when done or `error` when failed."""
    job = request.app.state.jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/scheduling/compare", response_model=Experiment)
@router.post("/experiments/compare", response_model=Experiment)
def compare(payload: AlgorithmRequest, request: Request) -> Experiment:
    _check_classical(payload)
    brute_result, _ = brute_force(payload.configuration)
    backtracking_result, _ = backtracking(payload.configuration)
    grover_result = _run_grover(payload).result
    return request.app.state.experiments.create(payload.configuration, [brute_result, backtracking_result, grover_result])


@router.get("/experiments", response_model=list[Experiment])
def list_experiments(request: Request) -> list[Experiment]:
    return request.app.state.experiments.list()


@router.get("/experiments/{experiment_id}", response_model=Experiment)
def get_experiment(experiment_id: str, request: Request) -> Experiment:
    experiment = request.app.state.experiments.get(experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return experiment
