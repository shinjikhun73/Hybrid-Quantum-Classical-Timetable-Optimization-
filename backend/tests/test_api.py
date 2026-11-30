from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_configuration_and_classical_solvers_share_valid_schedule_count():
    client = TestClient(create_app())
    configuration = client.get("/api/configuration").json()

    brute_force = client.post("/api/scheduling/brute-force", json={"configuration": configuration})
    backtracking = client.post("/api/scheduling/backtracking", json={"configuration": configuration})

    assert brute_force.status_code == 200
    assert backtracking.status_code == 200
    assert brute_force.json()["result"]["validSchedules"] > 0
    assert brute_force.json()["result"]["validSchedules"] == backtracking.json()["result"]["validSchedules"]


def test_validator_reports_missing_course_assignments():
    client = TestClient(create_app())
    configuration = client.get("/api/configuration").json()
    response = client.post("/api/scheduling/validate", json={"configuration": configuration, "assignments": []})

    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert len(response.json()["conflicts"]) == len(configuration["courses"])


def test_grover_and_comparison_are_live_backend_routes():
    client = TestClient(create_app())
    configuration = client.get("/api/configuration").json()

    grover = client.post("/api/scheduling/grover", json={"configuration": configuration, "shots": 256, "simulator": "ideal"})
    comparison = client.post("/api/scheduling/compare", json={"configuration": configuration, "shots": 256, "simulator": "ideal"})

    assert grover.status_code == 200
    assert grover.json()["result"]["algorithm"] == "grover"
    assert grover.json()["result"]["measurements"]
    assert comparison.status_code == 200
    assert {item["algorithm"] for item in comparison.json()["results"]} == {"brute-force", "backtracking", "grover"}
