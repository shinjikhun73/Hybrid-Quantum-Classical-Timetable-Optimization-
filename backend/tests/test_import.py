def test_import():
    from backend.app.main import app

    assert app.title == "Hybrid Quantum-Classical Timetable API"
