import threading
import time

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.schemas.scheduling import Course, GasRunResponse
from backend.app.services.configuration import load_configuration
from backend.app.services.jobs import JobAlreadyRunning, JobStore


def wait_for_job(client: TestClient, job_id: str, timeout: float = 300) -> dict:
    """Poll a job like the frontend does, until it is done or failed."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = client.get(f"/api/jobs/{job_id}").json()
        if body["status"] in ("done", "failed"):
            return body
        time.sleep(0.2)
    raise AssertionError(f"job {job_id} did not finish in {timeout} s")


def test_gas_job_runs_in_background_and_returns_the_same_result_as_the_sync_route():
    client = TestClient(create_app())
    configuration = client.get("/api/datasets/unitime-small").json()
    started = client.post("/api/jobs/gas", json={"configuration": configuration, "seed": 2})
    assert started.status_code == 202
    job = wait_for_job(client, started.json()["jobId"])

    assert job["status"] == "done" and job["algorithm"] == "gas" and "error" not in job
    assert job["createdAt"] and job["finishedAt"]
    result = job["result"]["result"]
    assert result["algorithm"] == "gas" and result["bestCost"] == 4
    assert job["result"]["timetables"][0]["valid"]
    sync = client.post("/api/scheduling/gas", json={"configuration": configuration, "seed": 2}).json()
    assert sync["result"]["bestCost"] == result["bestCost"]


def test_qaoa_job_runs_in_background():
    client = TestClient(create_app())
    configuration = client.get("/api/datasets/unitime-small").json()
    started = client.post("/api/jobs/qaoa", json={"configuration": configuration, "layers": 1, "seed": 1})
    assert started.status_code == 202
    job = wait_for_job(client, started.json()["jobId"])
    assert job["status"] == "done" and job["result"]["result"]["algorithm"] == "qaoa"


def test_second_job_while_one_is_running_returns_409():
    client = TestClient(create_app())
    configuration = client.get("/api/datasets/unitime-small").json()
    first = client.post("/api/jobs/gas", json={"configuration": configuration, "seed": 2})
    second = client.post("/api/jobs/qaoa", json={"configuration": configuration})
    assert first.status_code == 202
    assert second.status_code == 409
    assert second.json()["detail"] == "A quantum simulation is already running, try again when it finishes."
    assert wait_for_job(client, first.json()["jobId"])["status"] == "done"
    # Once the first job has finished, a new one is accepted again.
    third = client.post("/api/jobs/qaoa", json={"configuration": configuration, "seed": 1})
    assert third.status_code == 202
    wait_for_job(client, third.json()["jobId"])


def test_job_that_raises_is_reported_as_failed_with_its_message():
    client = TestClient(create_app())
    configuration = load_configuration("seed")
    configuration.courses = [Course(**{**configuration.courses[n % 4].model_dump(), "id": f"X{n}"}) for n in range(9)]
    started = client.post("/api/jobs/gas", json={"configuration": configuration.model_dump(by_alias=True)})
    job = wait_for_job(client, started.json()["jobId"])
    assert job["status"] == "failed" and "18 data qubits" in job["error"] and "result" not in job


def test_unknown_job_is_404():
    client = TestClient(create_app())
    assert client.get("/api/jobs/no-such-job").status_code == 404


def test_job_store_allows_one_job_at_a_time():
    store = JobStore()
    release = threading.Event()

    def slow_work() -> GasRunResponse:
        release.wait(5)
        raise RuntimeError("stopped")

    job = store.start("gas", slow_work)
    with pytest.raises(JobAlreadyRunning):
        store.start("qaoa", slow_work)
    release.set()
    deadline = time.monotonic() + 5
    while store.get(job.id).status not in ("done", "failed") and time.monotonic() < deadline:
        time.sleep(0.01)
    assert store.get(job.id).status == "failed" and store.get(job.id).error == "stopped"
