# Backend

The FastAPI backend is the shared integration layer for the React dashboard and all three solver paths.

## Run locally

From the repository root:

```powershell
python -m pip install -e ".\backend[dev]"
uvicorn backend.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the generated API documentation.

## Current contract

- `GET /api/configuration` and `POST /api/configuration` manage the active benchmark configuration.
- `POST /api/scheduling/validate` is the single source of truth for hard-constraint checking.
- `POST /api/scheduling/brute-force` and `/backtracking` return `{ result, timetables }`.
- `POST /api/scheduling/grover` runs the ideal backend Grover simulator. It enumerates and validates marked schedules through the shared engine, then applies Grover's amplitude formula. A Qiskit Aer circuit can replace this implementation without changing the API contract.
- `POST /api/scheduling/compare` saves an experiment record to a local SQLite file (`backend/.data/experiments.sqlite3`, override with `EXPERIMENTS_DB_PATH`); `GET /api/experiments` returns saved records, newest first, and they survive a server restart.

The canonical four-course benchmark is defined in the backend and uses the same camel-case JSON schema as the frontend. An optional legacy `data/timetable_seed.json` is normalised when it is present. The repository boundaries in `app/services/` are intentionally small so an upcoming PostgreSQL implementation can replace the in-memory stores without changing routes or solvers.

## Test

```powershell
python -m pytest backend\tests -q
```
