from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from backend.app.algorithms.classical import backtracking, brute_force
from backend.app.engine.validator import validate
from backend.app.schemas.scheduling import AlgorithmRequest, AlgorithmRunResponse, Experiment, ProblemConfiguration, Timetable, ValidationRequest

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
    configuration = request.app.state.configuration.get()
    return [{"id": "active", "name": "Active timetable configuration", "courses": len(configuration.courses), "timeSlots": len(configuration.time_slots)}]


@router.get("/datasets/active", response_model=ProblemConfiguration)
def active_dataset(request: Request) -> ProblemConfiguration:
    return request.app.state.configuration.get()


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


QUANTUM_PENDING = "Quantum solver (Grover) is not implemented yet; only classical solvers are available."


@router.post("/scheduling/grover")
@router.post("/algorithms/grover")
def run_grover(payload: AlgorithmRequest) -> None:
    # Placeholder until backend/app/quantum provides a real Qiskit implementation.
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=QUANTUM_PENDING)


@router.post("/scheduling/compare", response_model=Experiment)
@router.post("/experiments/compare", response_model=Experiment)
def compare(payload: AlgorithmRequest, request: Request) -> Experiment:
    brute_result, _ = brute_force(payload.configuration)
    backtracking_result, _ = backtracking(payload.configuration)
    return request.app.state.experiments.create(payload.configuration, [brute_result, backtracking_result])


@router.get("/experiments", response_model=list[Experiment])
def list_experiments(request: Request) -> list[Experiment]:
    return request.app.state.experiments.list()


@router.get("/experiments/{experiment_id}", response_model=Experiment)
def get_experiment(experiment_id: str, request: Request) -> Experiment:
    experiment = request.app.state.experiments.get(experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return experiment
