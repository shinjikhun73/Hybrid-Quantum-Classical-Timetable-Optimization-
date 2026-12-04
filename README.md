# Hybrid Quantum-Classical University Timetable Optimization

This project finds valid university timetables in two ways and compares them:
- **Grover's algorithm** (Qiskit), run on an ideal simulator and on a noisy one
- **brute force** and **backtracking** search

It runs on **real course timetabling data from Purdue University** (UniTime benchmark, Computer Science, Fall 2007). A documented data pipeline cleans that data.

| | |
|---|---|
| Main problem | 8 most connected real classes × 4 time slots = **16 qubits**, 65,536 possible timetables, 4 valid |
| Small problems | 4 real classes × 4 slots = 8 qubits: `unitime-small`, 36 valid (oracle proofs); `unitime-loose`, 54 valid (noise experiments) |
| Explanation problem | Synthetic seed, 4 courses × 4 slots = 8 qubits |
| Solvers | Brute force (exact minimum), branch-and-bound, backtracking, Grover. All use one shared cost function and validator. |
| Simulators | Qiskit Aer ideal (statevector) and noisy (density matrix: depolarizing + readout noise, up to 10 qubits) |
| Interface | React dashboard + FastAPI backend |

Further reading:
- [docs/project-qa-guide.md](docs/project-qa-guide.md): methodology, circuits, probabilities, results, comparison, noise
- [docs/unitime-data-report.md](docs/unitime-data-report.md): how the real data was cleaned
- [docs/presentation-notes.md](docs/presentation-notes.md): talking points and expected questions
- [docs/circuit-design-notes.md](docs/circuit-design-notes.md): why the circuit is built this way, and the alternatives we rejected
- [backend/README.md](backend/README.md): API routes and backend details

## 1. Project structure

```text
.
├── backend/
│   ├── app/
│   │   ├── algorithms/        # bruteforce.py, backtracking.py, grover.py (runs the simulations)
│   │   ├── quantum/           # oracle, diffuser, circuit builder, noise model, circuit-size estimate
│   │   ├── engine/            # encoder (bitstring <-> timetable), room allocation, the shared validator
│   │   ├── database/
│   │   │   ├── data/          # seed dataset + loaders; unitime/ holds raw, interim, processed data
│   │   │   └── pipeline/      # 6-step UniTime data pipeline (acquire -> export)
│   │   ├── schemas/           # Pydantic models = API contract
│   │   ├── services/          # dataset selection, in-memory configuration and experiment stores
│   │   ├── api/routes.py      # REST endpoints
│   │   └── main.py            # FastAPI app
│   ├── experiments/           # offline studies: circuit size, circuit figures, noise study
│   └── tests/                 # pytest suite
├── frontend/                  # React + Vite dashboard
├── docs/                      # reports, presentation notes, circuit figures
└── requirements.txt
```

## 2. Requirements

- Python 3.10 or newer
- Node.js (for the frontend)
- Git

## 3. Set up

From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The virtual environment does not have to sit in the repository. If it lives elsewhere (for example one folder up, `..\.venv`), skip activation and call its Python directly from the repository root, e.g. `..\.venv\Scripts\python.exe -m pytest backend/tests -q`.

Frontend:

```powershell
cd frontend
pnpm install                         # or: npm install
```

## 4. Run

**Backend** (from the repository root):

```powershell
uvicorn backend.main:app --reload
```

- API: http://127.0.0.1:8000, interactive docs at http://127.0.0.1:8000/docs
- The real UniTime dataset is served by default. Set `TIMETABLE_DATASET=seed` to start with the synthetic benchmark instead.

**Frontend** (second terminal):

```powershell
cd frontend
pnpm dev                             # or: npm run dev
```

Open http://localhost:8443.

**In the dashboard:**
- **Configuration → Load dataset** switches between the real data (16 qubits), the small real data (8 qubits) and the seed (8 qubits).
- **Configuration → Upload CSV** loads your own dataset for testing. One row per course; several slots or groups are separated by `;`, and an empty `slots` cell means any slot. Courses that share a student group cannot share a slot:
  ```csv
  course,lecturer,room,slots,student_groups
  CS180,Dr. A,LWSN 1142,Mon 08:30;Mon 10:30,Group 1
  CS182,Dr. A,LWSN 1106,Mon 10:30;Tue 09:00,Group 1
  ```
  Uploaded data has no soft preferences, and the solvers' size limits still apply (for example, at most 16 qubits for the quantum solvers).
- **Quantum Solver → Simulator → noisy** runs Grover with gate and readout noise and shows a noise score. The noisy simulator needs 10 qubits or fewer, so use the seed dataset.

## 5. The real data

The dataset is built by a pipeline with one module per step:

```powershell
python -m backend.app.database.pipeline     # acquire, extract, clean, transform, validate, export
```

- Raw files are checksum-verified.
- Every cleaning rule reports how many rows it changed, and a table shows which of the 5 constraints bind (`backend/app/database/data/unitime/reports/pipeline_report_8x4.md`, `..._4x4.md`).
- The result is checked against Purdue's real timetable before it is published.

The full story is in [docs/unitime-data-report.md](docs/unitime-data-report.md).

## 6. Scheduling constraints

| Constraint | Rule |
|---|---|
| Lecturer conflict | A lecturer cannot teach two courses in the same slot. |
| Classroom conflict | A room cannot host two courses in the same slot, or a slot in which it is already booked. |
| One slot per course | Every course gets exactly one slot. |
| Availability | A course only runs in slots allowed for the course, its lecturer and its room. |
| Student conflict | Courses that share students cannot share a slot. |

All solvers use the same validator (`backend/app/engine/validator.py`) and the same cost function (`backend/app/engine/cost.py`). The cost function writes every hard rule as cost terms with penalty P and adds the real UniTime time preferences as small soft weights. P is larger than all soft weights together, so a timetable is valid exactly when its cost is below P (the tests check this on every timetable).

The classical endpoints refuse problems with more than 2^20 timetables (HTTP 422).

## 7. Test and reproduce

```powershell
python -m pytest backend/tests -q                            # backend tests
python -m backend.app.database.data.try_unitime              # all solvers vs Purdue's real timetable
python -m backend.experiments.circuit_stats seed unitime     # compiled circuit size
python -m backend.experiments.oracle_resources               # truth-table vs rule-based oracle size
python -m backend.experiments.gas_runs unitime-small --seeds 5  # Grover Adaptive Search, one progress line per round (main instance: 12-72 min per seed)
python -m backend.experiments.draw_circuits                  # circuit figures in docs/figures
python -m backend.experiments.repeated_runs                  # 10 runs each, mean ± std -> docs/results (~2 minutes)
python -m backend.experiments.noise_study                    # noise study of plain Grover (~25 minutes)
python -m backend.experiments.qaoa_runs unitime-small unitime  # QAOA p = 1..3 (~3 minutes)
python -m backend.experiments.compare_all unitime            # 4-solver comparison table -> docs/results/comparison_unitime.md
python -m backend.experiments.noise_study_gas --quick        # GAS noise study + ZNE, tiny run (~2 minutes)
python -m backend.experiments.noise_study_gas --shots 1000   # full GAS noise study (about 4 hours)
```

## 8. Git workflow

```bash
git checkout -b feature/your-feature-name
git add .
git commit -m "Describe your changes"
git push -u origin feature/your-feature-name
```

Open a pull request on GitHub when the change is ready for review.

## 9. Notes for team members

1. Don't commit `.venv/` or cache files (`.gitignore` covers them).
2. Run Python commands from the repository root (imports start with `backend.`).
3. Keep constraint logic in `engine/validator.py` only, so every solver stays consistent.
4. Don't edit `backend/app/database/data/unitime/processed/` by hand. Change the pipeline and re-run it.
5. Tell the team before changing the dataset structure or the API schema, because the frontend depends on both.

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| `No module named 'backend'` or `'pydantic'` | Activate `.venv`, run `pip install -r requirements.txt`, and run from the repository root. |
| PowerShell blocks `.venv` activation | Use Command Prompt: `.venv\Scripts\activate.bat` |
| `pnpm` fails with "Cannot find module ... corepack" | Run `corepack enable` or `npm i -g pnpm`, or start Vite directly: `node node_modules/vite/bin/vite.js` |
| Backend doesn't reload after edits (OneDrive folders) | Set `WATCHFILES_FORCE_POLLING=true` before `uvicorn ... --reload`. |
| Port 8000 already in use | `uvicorn backend.main:app --reload --port 8001`, and set `VITE_API_BASE_URL` in `frontend/.env` |
| The dashboard still shows old data | Configuration → Load dataset, or Reload from backend. |
| The noisy simulator is blocked | It supports at most 10 qubits; load the seed dataset. |

## 11. Status

- [x] Synthetic seed dataset
- [x] Real UniTime dataset with a cleaning and validation pipeline
- [x] Shared constraint validator (5 constraints)
- [x] Brute force and backtracking search
- [x] Grover's algorithm on Qiskit Aer (ideal)
- [x] Noisy simulation with readout mitigation and noise scores
- [x] QAOA (p = 1..3, COBYLA) on the same cost function (`backend/app/algorithms/qaoa.py`)
- [x] Noise-aware cap on Grover iterations and zero-noise extrapolation (`backend/app/quantum/mitigation.py`)
- [x] FastAPI backend and React dashboard
- [x] Classical vs quantum comparison: brute force, branch-and-bound, GAS and QAOA on one cost function (`docs/results/comparison_*.md`)
- [x] Grover Adaptive Search (BBHT random k, threshold updates, no M needed; `backend/app/algorithms/gas.py`)
- [x] Constraint-based (non-truth-table) oracle with a cost register (`backend/app/quantum/cost_oracle.py`), proven equal to the classical cost on every timetable; resources in `docs/results/oracle_resources.md`
- [x] Courses with several allowed rooms (fixed to the room Purdue used)
- [ ] Persistent experiment storage (database)

### Results at a glance

Main instance: 8 real classes x 4 slots, 16 qubits, 65,536 timetables, 4 valid, optimum cost 3
([comparison_unitime.md](docs/results/comparison_unitime.md)). Quantum results are from the Qiskit Aer simulator.

| Method | Optimum reached | Effort |
|---|---|---|
| Brute force | yes (exact) | 65,536 cost evaluations |
| Branch-and-bound | yes (proven) | 345 search nodes |
| GAS, rule-based oracle (24 qubits) | 3 of 3 runs | 91.7 oracle calls (mean) |
| QAOA, p = 3 (16 qubits) | 3 of 5 runs | 60.8 circuit runs x 512 shots |

Noise, 8-qubit instance ([noise_study_gas.md](docs/results/noise_study_gas.md)): at a CX error of 1e-4 one
Grover iteration keeps about half its gain (0.52 vs 0.98 ideal; ZNE 0.58 to 0.75). At 1e-3 the GAS circuit is at
random-guess level (0.20 vs 0.21) and mitigation cannot recover it, while QAOA keeps 0.43 of 0.48 and readout
mitigation + ZNE bring it back to 0.48 ([comparison_unitime-loose.md](docs/results/comparison_unitime-loose.md)).

**Project:** Hybrid Quantum-Classical University Timetable Optimization
**Purpose:** University Software Engineering Project
