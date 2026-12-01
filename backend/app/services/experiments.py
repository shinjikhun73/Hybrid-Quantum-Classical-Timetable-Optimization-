from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from backend.app.schemas.scheduling import AlgorithmResult, Experiment, ProblemConfiguration


class ExperimentStore:
    """Repository boundary; intentionally in-memory until a PostgreSQL repository is plugged in."""
    def __init__(self) -> None:
        self._items: dict[str, Experiment] = {}

    def create(self, configuration: ProblemConfiguration, results: list[AlgorithmResult]) -> Experiment:
        item = Experiment(id=str(uuid4()), createdAt=datetime.now(timezone.utc).isoformat(), label="Algorithm comparison", courses=len(configuration.courses), slots=len(configuration.time_slots), searchSpace=len(configuration.time_slots) ** len(configuration.courses), results=results)
        self._items[item.id] = item
        return item

    def list(self) -> list[Experiment]:
        return sorted(self._items.values(), key=lambda item: item.created_at, reverse=True)

    def get(self, experiment_id: str) -> Experiment | None:
        return self._items.get(experiment_id)
