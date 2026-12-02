from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from backend.app.algorithms.classical import backtracking, brute_force
from backend.app.algorithms.grover import simulate_grover
from backend.app.engine.validator import validate
from backend.app.services.configuration import DATASETS, load_configuration
from backend.app.schemas.scheduling import AlgorithmRequest, AlgorithmRunResponse, Experiment, ProblemConfiguration, QuantumRunResponse, Timetable, ValidationRequest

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


@router.get("/datasets/{dataset_id}", response_model=ProblemConfiguration)
def dataset(dataset_id: str) -> ProblemConfiguration:
    """A fresh copy of one dataset; the dashboard loads it into its working configuration."""
    if dataset_id not in DATASETS:
        raise HTTPException(status_code=404, detail=f"Unknown dataset {dataset_id!r}")
    return load_configuration(dataset_id)


@router.post("/scheduling/validate", response_model=Timetable)
def validate_schedule(payload: ValidationRequest) -> Timetable:
    return validate(payload.configuration, payload.assignments)


def _run_classical(payload: AlgorithmRequest, algorithm: str) -> AlgorithmRunResponse:
    result, timetables = brute_force(payload.configuration) if algorithm == "brute-force" else backtracking(payload.configuration)
    return AlgorithmRunResponse(result=result, timetables=timetables)


@router.post("/scheduling/brute-force", response_model=AlgorithmRunResponse)
@router.post("/algorithms/brute-force", response_model=AlgorithmRunResponse)
def run_brute_force(payload: AlgorithmRequest) -> AlgorithmRunResponse:
    return _run_classical(payload, "brute-force")


@router.post("/scheduling/backtracking", response_model=AlgorithmRunResponse)
@router.post("/algorithms/backtracking", response_model=AlgorithmRunResponse)
def run_backtracking(payload: AlgorithmRequest) -> AlgorithmRunResponse:
    return _run_classical(payload, "backtracking")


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


@router.post("/scheduling/compare", response_model=Experiment)
@router.post("/experiments/compare", response_model=Experiment)
def compare(payload: AlgorithmRequest, request: Request) -> Experiment:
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
