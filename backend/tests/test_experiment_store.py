from fastapi.testclient import TestClient

from backend.app.algorithms.classical import backtracking, brute_force
from backend.app.main import create_app
from backend.app.services.configuration import default_configuration
from backend.app.services.experiments import ExperimentStore


def _results():
    configuration = default_configuration()
    return configuration, [brute_force(configuration)[0], backtracking(configuration)[0]]


def test_store_saves_and_reads_back_an_experiment(isolated_experiment_db):
    store = ExperimentStore(isolated_experiment_db)
    configuration, results = _results()

    created = store.create(configuration, results)

    assert store.get(created.id) == created
    assert store.list() == [created]
    assert store.get("missing-id") is None


def test_experiments_survive_a_new_store_on_the_same_file(isolated_experiment_db):
    configuration, results = _results()
    first = ExperimentStore(isolated_experiment_db).create(configuration, results)
    second = ExperimentStore(isolated_experiment_db).create(configuration, results)

    reopened = ExperimentStore(isolated_experiment_db)

    assert [item.id for item in reopened.list()] == [second.id, first.id]  # newest first


def test_store_keeps_a_configuration_snapshot(isolated_experiment_db):
    import sqlite3
    from contextlib import closing

    configuration, results = _results()
    created = ExperimentStore(isolated_experiment_db).create(configuration, results)

    with closing(sqlite3.connect(isolated_experiment_db)) as connection:
        (snapshot,) = connection.execute("SELECT configuration_json FROM experiments WHERE id = ?", (created.id,)).fetchone()

    assert type(configuration).model_validate_json(snapshot) == configuration


def test_compare_result_is_still_listed_after_an_app_restart():
    client = TestClient(create_app())
    configuration = client.get("/api/configuration").json()
    compared = client.post("/api/scheduling/compare", json={"configuration": configuration, "shots": 256, "simulator": "ideal"}).json()

    restarted = TestClient(create_app())  # same EXPERIMENTS_DB_PATH, fresh process state

    assert restarted.get("/api/experiments").json() == [compared]
    assert restarted.get(f"/api/experiments/{compared['id']}").json() == compared
    assert restarted.get("/api/experiments/missing-id").status_code == 404
