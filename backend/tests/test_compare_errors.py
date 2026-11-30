from time import perf_counter

from fastapi.testclient import TestClient

from backend.app.main import create_app


def _oversized(configuration: dict) -> dict:
    """9 courses x 4 slots = 262,144 states, above the Grover simulator's 65,536 limit."""
    lecturer = configuration["lecturers"][0]["id"]
    courses = [{"id": f"X{i}", "name": f"Course {i}", "lecturerId": lecturer} for i in range(9)]
    return {**configuration, "courses": courses}


def test_compare_rejects_an_oversized_problem_with_422_quickly():
    client = TestClient(create_app())
    configuration = _oversized(client.get("/api/configuration").json())

    started = perf_counter()
    response = client.post("/api/scheduling/compare", json={"configuration": configuration})
    elapsed = perf_counter() - started

    assert response.status_code == 422
    assert "65,536" in response.json()["detail"]
    assert elapsed < 1.0  # fails before the classical solvers search 262,144 candidates
    assert client.get("/api/experiments").json() == []  # nothing is saved


def test_compare_rejects_zero_shots_with_422():
    client = TestClient(create_app())
    configuration = client.get("/api/configuration").json()

    response = client.post("/api/scheduling/compare", json={"configuration": configuration, "shots": 0})

    assert response.status_code == 422
    assert client.get("/api/experiments").json() == []


def test_compare_keeps_result_order():
    client = TestClient(create_app())
    configuration = client.get("/api/configuration").json()

    response = client.post("/api/scheduling/compare", json={"configuration": configuration, "shots": 128})

    assert response.status_code == 200
    assert [item["algorithm"] for item in response.json()["results"]] == ["brute-force", "backtracking", "grover"]
