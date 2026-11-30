from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from backend.app.schemas.scheduling import AlgorithmResult, Experiment, ProblemConfiguration

DB_PATH_ENV = "EXPERIMENTS_DB_PATH"
DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / ".data" / "experiments.sqlite3"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    experiment_json TEXT NOT NULL,
    configuration_json TEXT NOT NULL
)
"""


class ExperimentStore:
    """Experiment repository backed by a local SQLite file.

    Records survive a server restart. Each row keeps the API-shaped experiment
    plus a snapshot of the configuration it was run on, so results can be reproduced.
    The path comes from ``EXPERIMENTS_DB_PATH`` or defaults to ``backend/.data/experiments.sqlite3``.
    """

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._path = Path(db_path or os.getenv(DB_PATH_ENV) or DEFAULT_DB_PATH)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(_SCHEMA)
            connection.commit()

    def _connect(self) -> closing[sqlite3.Connection]:
        # One short-lived connection per call: safe with FastAPI's thread pool and
        # releases the file on Windows as soon as the call ends.
        return closing(sqlite3.connect(self._path))

    def create(self, configuration: ProblemConfiguration, results: list[AlgorithmResult]) -> Experiment:
        item = Experiment(id=str(uuid4()), createdAt=datetime.now(timezone.utc).isoformat(), label="Algorithm comparison", courses=len(configuration.courses), slots=len(configuration.time_slots), searchSpace=len(configuration.time_slots) ** len(configuration.courses), results=results)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO experiments (id, created_at, experiment_json, configuration_json) VALUES (?, ?, ?, ?)",
                (item.id, item.created_at, item.model_dump_json(by_alias=True), configuration.model_dump_json(by_alias=True)),
            )
            connection.commit()
        return item

    def list(self) -> list[Experiment]:
        with self._connect() as connection:
            rows = connection.execute("SELECT experiment_json FROM experiments ORDER BY created_at DESC").fetchall()
        return [Experiment.model_validate_json(row[0]) for row in rows]

    def get(self, experiment_id: str) -> Experiment | None:
        with self._connect() as connection:
            row = connection.execute("SELECT experiment_json FROM experiments WHERE id = ?", (experiment_id,)).fetchone()
        return Experiment.model_validate_json(row[0]) if row else None
