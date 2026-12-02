# Backend

The FastAPI backend is the shared integration layer for the React dashboard and all three solver paths.

## Run locally

From the repository root:

```powershell
python -m pip install -e .\backend
uvicorn backend.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the generated API documentation.

## Current contract

- `GET /api/configuration` and `POST /api/configuration` manage the active benchmark configuration.
- `POST /api/scheduling/validate` is the single source of truth for hard-constraint checking.
- `POST /api/scheduling/brute-force` and `/backtracking` return `{ result, timetables }`.
- `POST /api/scheduling/grover` enumerates and validates the small search space through the shared engine to prepare a truth-table phase oracle, then runs the Grover circuit on Qiskit Aer and returns measured, decoded schedules. The legacy `simulator: "ideal"` request value is accepted and still runs the Aer circuit.
- `POST /api/scheduling/compare` stores an in-memory experiment record; `GET /api/experiments` returns those records for the current process.

The active configuration is the seed-42 benchmark in `app/database/data/timetable_seed.json` (4 courses, 4 slots), loaded by `seed_loader.py` and served in the same camel-case JSON schema as the frontend. The repository boundaries in `app/services/` are intentionally small so an upcoming PostgreSQL implementation can replace the in-memory stores without changing routes or solvers.

The quantum encoding uses `max(1, ceil(log2(number of time slots)))` qubits per course, with courses in configuration order and each slot represented by its index in `timeSlots`. Encodings beyond the available slot indexes are treated as unmarked states. This truth-table oracle is intended for small simulations and does not provide a scalable quantum speedup.

## Real data: UniTime (Purdue, Fall 2007)

`app/database/data/unitime_seed.json` is a real 8-class, 4-slot subproblem (16 qubits) cut from the UniTime course timetabling benchmark. It is loaded by `unitime_loader.py` and is separate from the seed above; the API does not serve it by default.

```powershell
python -m backend.app.database.data.try_unitime
```

runs brute force, backtracking and Grover on it and compares the result with where Purdue really placed the classes.

To regenerate the JSON, download `pu-fal07-cs.xml` and its committed solution `pu-fal07-cs-cs.xml` from https://www.unitime.org/uct_datasets.php (they are not stored in this repository), then:

```powershell
python -m backend.app.database.data.import_unitime pu-fal07-cs.xml --solution pu-fal07-cs-cs.xml --classes 8 --slots 4
```

Grover accepts at most 16 qubits (classes x ceil(log2(slots))); the importer warns when the output is larger.

## Test

```powershell
python -m pytest backend\tests -q
```
