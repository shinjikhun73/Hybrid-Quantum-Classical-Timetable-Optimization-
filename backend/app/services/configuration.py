from __future__ import annotations

from backend.app.database.data.seed_loader import load_configuration as load_seed_configuration
from backend.app.schemas.scheduling import ProblemConfiguration


def load_configuration() -> ProblemConfiguration:
    """Load the seed-42 dataset shared with the classical solvers and tests.

    Empty ``availableSlots`` means "any slot" on the backend, but the dashboard's
    local constraint checker reads it as "no slot", so make it explicit here.
    """
    configuration = load_seed_configuration()
    slot_ids = [slot.id for slot in configuration.time_slots]
    for item in (*configuration.courses, *configuration.classrooms):
        if not item.available_slots:
            item.available_slots = list(slot_ids)
    for slot in configuration.time_slots:
        slot.day = slot.day or "Monday"
    return configuration


class ConfigurationStore:
    """In-memory editable configuration. Replace with a repository when Postgres is connected."""
    def __init__(self) -> None:
        self._value = load_configuration()

    def get(self) -> ProblemConfiguration:
        return self._value

    def save(self, value: ProblemConfiguration) -> ProblemConfiguration:
        self._value = value
        return value
