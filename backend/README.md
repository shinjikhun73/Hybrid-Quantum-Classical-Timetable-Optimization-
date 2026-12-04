# Backend

The FastAPI backend is the shared integration layer for the React dashboard and all three solver paths.

## Run locally

From the repository root. Imports start with `backend.`, so always run from there. `backend/pyproject.toml` only lists dependencies and installs no package.

```powershell
python -m pip install -r requirements.txt
uvicorn backend.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the generated API documentation.

## Current contract

- `GET /api/configuration` and `POST /api/configuration` manage the active benchmark configuration.
- `POST /api/scheduling/validate` is the single source of truth for hard-constraint checking.
- `POST /api/scheduling/brute-force`, `/backtracking` and `/branch-and-bound` (also under `/api/algorithms/`) return `{ result, timetables }`. Brute force and branch-and-bound also return the exact minimum cost (`bestCost`, `optimal`, `bestBitstring`, `penalty`) of the shared cost function in `app/engine/cost.py`.
- The classical endpoints and compare reject problems with more than 2^20 timetables with HTTP 422, e.g. `Search space 4^20 = 1.1e12 exceeds the classical limit 2^20 (1,048,576). Reduce courses or slots.`
- `POST /api/scheduling/grover` enumerates and validates the small search space through the shared engine to prepare a truth-table phase oracle, then runs the Grover circuit on Qiskit Aer and returns measured, decoded schedules. The legacy `simulator: "ideal"` request value is accepted and still runs the Aer circuit.
- `simulator: "aer_noisy"` on `POST /api/scheduling/grover` runs an exact density-matrix simulation with depolarizing gate noise (`cxError`, default 1e-3; single-qubit gates get a tenth) and readout noise (`readoutError`, default 0.01). The response adds `noise` (ideal, noisy and readout-mitigated success, advantage retention, Hellinger fidelity). It is limited to 10 qubits. Every Grover result also reports `randomGuessProbability`, `cxCount` and `circuitDepth`.
- `GET /api/datasets` lists the available datasets; `GET /api/datasets/{id}` returns one (`unitime`, `unitime-small`, `unitime-loose`, `seed`).
- `POST /api/scheduling/gas` (also `/api/algorithms/gas`) runs Grover Adaptive Search with the rule-based oracle on the ideal simulator: threshold y starts at P, k is drawn BBHT-style, every measured timetable is re-checked classically, and the run stops after `roundsWithoutImprovement` (default 6) rounds without improvement once a valid timetable is known. It returns the best cost, the total oracle calls (`effort`) and every round. Max 16 data qubits (422 above). The 16-qubit instance is a 24-qubit simulation and can take a long time.
- `POST /api/scheduling/qaoa` (also `/api/algorithms/qaoa`) runs QAOA with `layers` p = 1..3 on the same cost function: one multi-controlled phase gate per cost-term group (angle −γ·w/P) and an RX mixer, with angles chosen by COBYLA on the average sampled cost. Returns the best cost, average cost, valid-solution rate, angles and circuit runs (`effort`).
- `POST /api/scheduling/compare` stores an in-memory experiment record; `GET /api/experiments` returns those records for the current process.

The active configuration is the cleaned UniTime dataset described below (set `TIMETABLE_DATASET=seed` for the synthetic seed-42 benchmark in `app/database/data/timetable_seed.json`), served in the same camel-case JSON schema as the frontend. The repository boundaries in `app/services/` are intentionally small so an upcoming PostgreSQL implementation can replace the in-memory stores without changing routes or solvers.

The quantum encoding uses `max(1, ceil(log2(number of time slots)))` qubits per course, with courses in configuration order and each slot represented by its index in `timeSlots`. Encodings beyond the available slot indexes are treated as unmarked states. This truth-table oracle is intended for small simulations and does not provide a scalable quantum speedup.

## Data: real UniTime timetable (default)

The API serves real data from the UniTime course timetabling benchmark (Purdue University, Computer Science, Fall 2007, https://www.unitime.org/uct_datasets.php). Set `TIMETABLE_DATASET=seed` to serve the synthetic seed-42 benchmark instead.

The data is prepared by a step-by-step pipeline in `app/database/pipeline/`:

```powershell
python -m backend.app.database.pipeline            # 8x4 (16 qubits) and 4x4 (8 qubits)
python -m backend.app.database.pipeline --classes 6 --slots 4   # one custom instance
```

| Step | Module | Output (under `app/database/data/unitime/`) |
|---|---|---|
| 1 Acquire | `step1_acquire.py` | `raw/*.zip`, original downloads, SHA-256 verified, never edited |
| 2 Extract | `step2_extract.py` | `interim/01_extracted/*.csv`, XML flattened to tables, nothing changed |
| 3 Clean | `step3_clean.py` | `interim/02_cleaned/*.csv`, rules C1-C11: types, duplicates, broken references, missing values, prohibited options, room capacity, room sharing, committed classes as bookings, unschedulable classes, hard vs soft constraints, reference solution |
| 4 Transform | `step4_transform.py` | Most connected real subproblem (shared instructors, shared students, shared rooms) in the project schema, within the 16-qubit limit |
| 5 Validate | `step5_validate.py` | Checks V1-V6: schema, references, availability, qubit budget, Purdue's real placement passes our constraints, at least one valid timetable. V7 reports which of the 5 constraints bind |
| 6 Export | `step6_export.py` | `processed/unitime_8x4.json` and `unitime_4x4.json` (read by `unitime_loader.py`) and `reports/pipeline_report_<size>.md` |

`reports/pipeline_report_<size>.md` lists how many rows every rule changed and which constraints bind. Data issues found in the source:

- 80 different SAME_STUDENTS constraints reuse the id `89` (and 8 SAME_ROOM reuse `243`); constraints are keyed by their position in the file instead.
- 143 of 175 classes to schedule have no instructor. Each gets its own placeholder lecturer rather than one shared "unknown" lecturer, which would invent clashes.
- 455 classes are already committed (fixed). They become room and instructor bookings, so the free classes cannot take those rooms or times.

Courses that share students (UniTime SAME_STUDENTS / DIFF_TIME) are exported as `studentGroups` and enforced by the `student_conflict` constraint in every solver. SPREAD constraints are balancing goals, not feasibility rules, and are not modelled.

`python -m backend.app.database.data.try_unitime` runs brute force, backtracking and Grover on the dataset and compares the results with where Purdue really placed the classes.

## Test

```powershell
python -m pytest backend/tests -q
```
