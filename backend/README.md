# Backend

The FastAPI backend is the shared integration layer for the React dashboard, the classical solvers, and the future Qiskit Grover adapter.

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
- `POST /api/scheduling/grover` deliberately returns `501` until the Qiskit adapter is implemented. Its request and result shape are already reserved.
- `POST /api/scheduling/compare` stores an in-memory experiment record; `GET /api/experiments` returns those records for the current process.

The canonical four-course benchmark is defined in the backend and uses the same camel-case JSON schema as the frontend. An optional legacy `data/timetable_seed.json` is normalised when it is present. The repository boundaries in `app/services/` are intentionally small so an upcoming PostgreSQL implementation can replace the in-memory stores without changing routes or solvers.

## Test

```powershell
python -m pytest backend\tests -q
```
