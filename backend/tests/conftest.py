import os
import tempfile
from pathlib import Path

import pytest

# `backend.app.main` builds an app at import time, before any fixture runs.
# Point it at a throwaway file so the test run never creates or touches the dev database.
os.environ["EXPERIMENTS_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="timetable-tests-")) / "import.sqlite3")


@pytest.fixture(autouse=True)
def isolated_experiment_db(tmp_path, monkeypatch):
    """Every test writes experiments to its own temporary SQLite file, never the dev database."""
    path = tmp_path / "experiments.sqlite3"
    monkeypatch.setenv("EXPERIMENTS_DB_PATH", str(path))
    return path
