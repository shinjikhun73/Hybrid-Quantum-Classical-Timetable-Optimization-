from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Callable
from uuid import uuid4

from pydantic import BaseModel

from backend.app.schemas.scheduling import Job


class JobAlreadyRunning(Exception):
    """Raised when a heavy simulation is requested while another one is still queued or running."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStore:
    """In-memory store for long quantum simulations (GAS, QAOA) that run in a background thread.

    The server has one small CPU, so only one heavy job may run at a time. The request that starts a
    job returns at once, and the client polls the job until it is done; this keeps /api/health and the
    other routes answering while the simulation runs.
    """

    def __init__(self) -> None:
        self._items: dict[str, Job] = {}
        self._lock = threading.Lock()

    def start(self, algorithm: str, work: Callable[[], BaseModel]) -> Job:
        """Register a job and run `work` in a background thread. Raises JobAlreadyRunning if one is busy."""
        with self._lock:
            if any(job.status in ("queued", "running") for job in self._items.values()):
                raise JobAlreadyRunning("A quantum simulation is already running, try again when it finishes.")
            job = Job(id=str(uuid4()), algorithm=algorithm, status="queued", createdAt=_now())
            self._items[job.id] = job
        thread = threading.Thread(target=self._run, args=(job.id, work), daemon=True)
        thread.start()
        return job

    def _run(self, job_id: str, work: Callable[[], BaseModel]) -> None:
        """Run one job and store its result, or its error message if it fails."""
        self._update(job_id, status="running")
        try:
            result = work().model_dump(mode="json", by_alias=True)
        except Exception as error:  # report every failure to the client instead of losing it in the thread
            message = str(error) or error.__class__.__name__
            self._update(job_id, status="failed", error=message, finished_at=_now())
            return
        self._update(job_id, status="done", result=result, finished_at=_now())

    def _update(self, job_id: str, **changes: object) -> None:
        with self._lock:
            self._items[job_id] = self._items[job_id].model_copy(update=changes)

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._items.get(job_id)
