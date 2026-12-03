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
    client = TestClient(create_app("seed"))
    configuration = client.get("/api/configuration").json()

    grover = client.post("/api/scheduling/grover", json={"configuration": configuration, "shots": 256, "simulator": "aer_simulator"})
    comparison = client.post("/api/scheduling/compare", json={"configuration": configuration, "shots": 256})

    assert grover.status_code == 200
    body = grover.json()
    assert body["result"]["algorithm"] == "grover"
    assert body["result"]["markedStates"] == 24 and body["result"]["iterations"] == 2
    assert body["result"]["measurements"]
    assert body["timetables"] and all(t["valid"] and t["count"] for t in body["timetables"])
    assert comparison.status_code == 200
    assert {item["algorithm"] for item in comparison.json()["results"]} == {"brute-force", "backtracking", "grover"}


def test_grover_accepts_dashboard_simulator_ids_and_rejects_bad_input():
    client = TestClient(create_app())
    configuration = client.get("/api/configuration").json()
    for simulator in ("aer_simulator", "aer_statevector"):
        response = client.post("/api/scheduling/grover", json={"configuration": configuration, "shots": 64, "simulator": simulator})
        assert response.status_code == 200, simulator
    bad = client.post("/api/scheduling/grover", json={"configuration": configuration, "shots": 0})
    assert bad.status_code == 422


def test_api_serves_seed_dataset_with_classical_metrics():
    client = TestClient(create_app("seed"))
    configuration = client.get("/api/configuration").json()
    assert [slot["id"] for slot in configuration["timeSlots"]] == ["0", "1", "2", "3"]
    assert all(course["availableSlots"] for course in configuration["courses"])

    brute = client.post("/api/scheduling/brute-force", json={"configuration": configuration}).json()
    back = client.post("/api/scheduling/backtracking", json={"configuration": configuration}).json()
    assert brute["result"]["validSchedules"] == back["result"]["validSchedules"] == 24
    assert brute["result"]["effort"] == 256
    assert back["result"]["effort"] < 256
    assert brute["result"]["firstValidEffort"] is not None
    assert all(len(t["bitstring"]) == 8 for t in brute["timetables"] + back["timetables"])


def test_api_serves_real_unitime_dataset_by_default():
    client = TestClient(create_app())
    listed = {d["id"]: d for d in client.get("/api/datasets").json()}
    assert listed["unitime"]["active"] and listed["unitime"]["qubits"] == 16 and listed["seed"]["qubits"] == 8
    assert listed["unitime-small"]["qubits"] == 8 and not listed["unitime-small"]["active"]
    assert listed["unitime-loose"]["qubits"] == 8 and not listed["unitime-loose"]["active"]
    small = client.get("/api/datasets/unitime-small").json()
    assert len(small["courses"]) == 4 and all(course["timePrefs"] for course in small["courses"])
    assert len(client.get("/api/datasets/seed").json()["courses"]) == 4
    assert client.get("/api/datasets/nope").status_code == 404
    configuration = client.get("/api/configuration").json()
    assert len(configuration["courses"]) == 8 and len(configuration["timeSlots"]) == 4
    assert all(course["classroomId"] for course in configuration["courses"])
    assert "studentGroups" in configuration
    assert {c["id"] for c in configuration["constraints"]} >= {"student_conflict", "classroom_conflict"}

    brute = client.post("/api/scheduling/brute-force", json={"configuration": configuration}).json()
    back = client.post("/api/scheduling/backtracking", json={"configuration": configuration}).json()
    grover = client.post("/api/scheduling/grover", json={"configuration": configuration, "shots": 256}).json()
    assert brute["result"]["validSchedules"] == back["result"]["validSchedules"] == grover["result"]["markedStates"] > 0
    assert grover["result"]["qubits"] == 16
