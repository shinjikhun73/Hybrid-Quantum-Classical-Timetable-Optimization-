from __future__ import annotations

import os

from backend.app.database.data.seed_loader import load_configuration as load_seed_configuration
from backend.app.database.data.unitime_loader import (
    load_unitime_configuration,
    load_unitime_loose_configuration,
    load_unitime_small_configuration,
)
from backend.app.schemas.scheduling import ProblemConfiguration

DATASETS = {
    # Real Purdue data, cleaned by backend/app/database/pipeline (the default).
    "unitime": ("UniTime Purdue CS Fall 2007 (real data, 8 classes)", load_unitime_configuration),
    # The same real data, 4 classes x 4 slots = 8 qubits (oracle correctness proofs).
    "unitime-small": ("UniTime Purdue CS Fall 2007 (real data, 4 classes)", load_unitime_small_configuration),
    # 4 real classes with many valid timetables, 8 qubits (noise experiments only).
    "unitime-loose": ("UniTime Purdue CS Fall 2007 (real data, 4 classes, loose)", load_unitime_loose_configuration),
    # The original synthetic seed-42 benchmark (4 courses, 4 slots).
    "seed": ("Synthetic seed-42 benchmark", load_seed_configuration),
}
DEFAULT_DATASET = "unitime"


def dataset_name(dataset: str | None = None) -> str:
    key = dataset or os.getenv("TIMETABLE_DATASET", DEFAULT_DATASET)
    if key not in DATASETS:
        raise ValueError(f"Unknown TIMETABLE_DATASET {key!r}; choose one of {', '.join(DATASETS)}")
    return key


def load_configuration(dataset: str | None = None) -> ProblemConfiguration:
    """Load the active dataset (TIMETABLE_DATASET env var, default: the real UniTime data).

    Empty ``availableSlots`` means "any slot" on the backend, but the dashboard's
    local constraint checker reads it as "no slot", so make it explicit here.
    """
    configuration = DATASETS[dataset_name(dataset)][1]()
    slot_ids = [slot.id for slot in configuration.time_slots]
    for item in (*configuration.courses, *configuration.classrooms):
        if not item.available_slots:
            item.available_slots = list(slot_ids)
    for slot in configuration.time_slots:
        slot.day = slot.day or "Monday"
    return configuration


class ConfigurationStore:
    """In-memory editable configuration. Replace with a repository when Postgres is connected."""
    def __init__(self, dataset: str | None = None) -> None:
        self.dataset = dataset_name(dataset)
        self.dataset_label = DATASETS[self.dataset][0]
        self._value = load_configuration(self.dataset)

    def get(self) -> ProblemConfiguration:
        return self._value

    def save(self, value: ProblemConfiguration) -> ProblemConfiguration:
        self._value = value
        return value
