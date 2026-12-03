# Project guide: gaps and answers to the report topics

> **Note (3 December 2026):** the real dataset was rebuilt as the most connected 8 classes (4 valid timetables instead of 288; see [unitime-data-report.md](unitime-data-report.md)). The Grover numbers below describe the earlier 288-solution dataset (phase 1 history). Current results: [comparison_unitime.md](results/comparison_unitime.md), [gas_unitime.md](results/gas_unitime.md), [noise_study_gas.md](results/noise_study_gas.md).

Branch: `existing-data` · Written: 2 December 2026
Related: [unitime-data-report.md](unitime-data-report.md) (data cleaning) · [presentation-notes.md](presentation-notes.md) (talking points)

This guide has two parts:

- **Part A** lists what the project is still missing.
- **Part B** answers each topic the report must cover: Grover introduction, methodology, tech stack, circuit, probability definitions, baseline, classical, quantum, results, comparison, noise and mitigation, and noise score.

Every number here was measured on this code base. The noise tables come from an offline experiment (`backend/experiments/noise_study.py`). Since A1 was fixed, the app's noisy simulator produces the same kind of scores for any run with 10 qubits or fewer.

---

## Part A: what is still missing

| # | Gap | Why it matters | Suggested fix | Priority |
|---|---|---|---|---|
| A1 | ~~No noise anywhere in the app.~~ **Fixed:** the new `aer_noisy` simulator (Quantum Solver page) runs an exact density-matrix simulation with CX, single-qubit and readout noise, applies readout mitigation, and reports the noise scores from B12. The ideal options are now labelled "ideal". It is limited to 10 qubits, so use the seed dataset. | — | — | Done |
| A2 | **No real circuit in the app or the report.** The dashboard's `CircuitDiagram.tsx` is a hand-drawn schematic ("not an exported Qiskit circuit"), and `circuitText` is one sentence. | The circuit is required in the report. | **Done for the report:** Qiskit-rendered figures are in `docs/figures/` (see B4). Optional: add depth and CX count to the API result. | High |
| A3 | ~~No resource count.~~ **Fixed:** every Grover result now includes `cxCount` (exact) and `circuitDepth` (within about 2%), shown as "Compiled circuit" in the results. | — | — | Done |
| A4 | ~~The root README is out of date.~~ **Fixed:** rewritten for the real structure, the data pipeline, the noisy simulator and troubleshooting. | — | — | Done |
| A5 | ~~Random-guess baseline not shown.~~ **Fixed:** results show "Random-guess baseline" (M/N) next to the theoretical success. | — | — | Done |
| A6 | ~~Results come from single runs.~~ **Fixed:** `python -m backend.experiments.repeated_runs` runs everything 10 times and writes mean ± standard deviation to [results/repeated_runs.md](results/repeated_runs.md) (see B9). | — | — | Done |
| A7 | **The comparison mixes different units and tasks.** Brute force and backtracking find *all* valid timetables, while Grover samples *one*. Grover's wall-clock time also includes building the oracle by checking every state. | Easy to misread as "Grover is slower" or "Grover is 6,000× faster". | Use the "find one valid timetable" comparison in B10. | Medium |
| A8 | **Experiment history isn't saved** server-side: it lives only in memory and in the browser's localStorage. `backend/.data/experiments.sqlite3` is empty and unused. | History is lost when the server restarts. | Fine for a demo. Mention it as a limitation. | Low |
| A9 | ~~Leftover files.~~ **Fixed:** removed the empty `quantum/_init_.py`, `quantum/constrains.py` and `backend/.data/experiments.sqlite3`. (`pyproject.toml`'s unused package filter is harmless and was left as is.) | — | — | Done |
| A10 | **Environment:** the system Python has no project packages, and `pnpm` is broken (corepack missing). | Teammates may struggle to run the project. | Create `.venv` + `pip install -r requirements.txt`. For pnpm, `corepack enable` or `npm i -g pnpm`. | Low |
| A11 | **Nothing on `existing-data` is committed yet** (pipeline, docs, figures, experiments). | Work can be lost and teammates can't see it. | Commit and push when the team has reviewed it. | High |

---

## Part B: answers to the report topics

### B1. Introduction to Grover's algorithm

Grover's algorithm (Lov Grover, 1996) searches an **unstructured** space of N items for one that satisfies a condition.

- A classical search needs about N/M checks on average, where M is the number of solutions.
- Grover needs about **(π/4)·√(N/M)** queries to an *oracle*. That is a **quadratic speedup**.

It works by **amplitude amplification**:

1. **Superposition.** Hadamard gates put n qubits into an equal superposition of all N = 2ⁿ bitstrings. Each has amplitude 1/√N.
2. **Oracle.** It flips the sign (phase) of every "good" bitstring: |x⟩ → −|x⟩. Nothing visible changes yet, because a sign isn't a probability.
3. **Diffuser.** It reflects all amplitudes about their average. Good states, which now sit below the average, end up far above it.
4. **Repeat** steps 2–3 about (π/4)√(N/M) times, then **measure**. A good bitstring comes out with high probability.

Geometrically, each iteration rotates the state by 2θ toward the good states, where sin θ = √(M/N). Too many iterations rotate past the target and success drops again, so the iteration count matters.

**In this project:** a bitstring encodes a complete timetable, and "good" means it passes every scheduling constraint.

### B2. Methodology

1. **Problem formulation.** Assign each course one time slot so that all hard constraints hold:
   - lecturer conflict
   - classroom conflict
   - one slot per course
   - availability of the course, the lecturer and the room
   - student conflict

   The search space is N = (slots)^(courses).
2. **Data.** Real Purdue University data from the UniTime benchmark, cleaned by a six-step pipeline (acquire, extract, clean, transform, validate, export). Details are in [unitime-data-report.md](unitime-data-report.md). The synthetic 4 × 4 seed is kept for explanation.
3. **Encoding.** Each course gets ⌈log₂(slots)⌉ = 2 qubits holding its slot index (00 = slot 0 … 11 = slot 3), in course order. 8 courses × 2 = **16 qubits**, N = 65,536.
4. **One validator.** A single function (`backend/app/engine/validator.py`) decides whether a timetable is valid. Brute force, backtracking and the Grover oracle all use it, so all three solve exactly the same problem.
5. **Classical baselines.** Brute force (enumerate everything) and backtracking (depth-first search with pruning).
6. **Quantum solver.** Grover's search in Qiskit, run on the Qiskit Aer statevector simulator with 1,024 shots and the optimal iteration count.
7. **Verification.** Every measured bitstring is decoded and validated classically again. The three solvers must report the same number of valid timetables, and the dataset is checked against Purdue's real timetable.
8. **Evaluation.** Valid-timetable count, effort (evaluations, nodes or oracle queries), success probability (theoretical and measured), wall-clock time, and an offline noise study.

### B3. Tech stack

| Layer | Technology |
|---|---|
| Quantum | Qiskit 2.6, Qiskit Aer 0.18 (statevector simulator) |
| Backend | Python 3.10+, FastAPI 0.165, Pydantic 2, Uvicorn |
| Data pipeline | Python standard library only (`xml.etree`, `csv`, `zipfile`, `hashlib`) |
| Frontend | React 19, TypeScript 5.7, Vite 8, Tailwind CSS 4, Zustand (state), TanStack Query (API calls), Recharts (charts), React Router 7 |
| Testing | pytest (backend test suite), TypeScript type-checking |
| Data | UniTime XML v2.4 (Purdue, Fall 2007) → cleaned JSON |

Architecture: the React dashboard calls the FastAPI REST API, which runs the solvers. The configuration is edited in the browser and sent with every solver request.

### B4. Circuit (required in the report)

**Full Grover circuit, 8-qubit seed dataset** (24 valid timetables, 2 iterations):

![Grover circuit, 8 qubits](figures/grover_seed_8q.png)

**One iteration of the 16-qubit real-data circuit** (288 valid timetables; the real run repeats the Oracle + Diffuser block 11 times):

![Grover circuit, 16 qubits](figures/grover_unitime_16q_one_iteration.png)

**Inside the oracle.** For each valid timetable, X gates turn its 0-bits into 1s, then a multi-controlled Z flips the phase of that exact state, then the X gates are undone. This example marks |01001011⟩, which is C1 → slot 1, C2 → slot 0, C3 → slot 2, C4 → slot 3. (Qiskit displays q7 on the left, so C1 is on q7–q6.) The H–X–H on q7 turns a multi-controlled X into a multi-controlled Z.

![Oracle for one marked state](figures/oracle_one_state_8q.png)

**Complete oracle** for the seed dataset, all 24 blocks (one per valid timetable). This is the truth-table structure:

![Complete oracle](figures/oracle_full_seed_8q.png)

**Diffuser** (reflection about the average): H, X, multi-controlled Z, X, H on every qubit.

![Diffuser](figures/diffuser_8q.png)

**Circuit size after compiling to hardware-style gates** (CX + single-qubit rotations, all-to-all connectivity; measured with `backend/experiments/circuit_stats.py`):

| Circuit | Multi-controlled gates | Depth | CX gates | Total gates |
|---|---:|---:|---:|---:|
| 8 qubits, 1 iteration | 25 | 4,128 | 4,250 | 10,374 |
| 8 qubits, 2 iterations | 50 | 8,250 | 8,500 | 20,716 |
| 16 qubits, 1 iteration | 289 | 112,424 | 243,338 | 535,896 |
| 16 qubits, 11 iterations | 3,179 | 1,236,614 | 2,676,718 | 5,894,226 |

The oracle is a **truth table**: one multi-controlled Z per valid timetable (24 or 288) per iteration. That is why it is so large. See B8 for what this means.

To regenerate the figures: `python -m backend.experiments.draw_circuits`. A test proves the figures show the same unitary the solver runs. Why the circuit is built this way, and which alternatives we rejected, is explained in [circuit-design-notes.md](circuit-design-notes.md).

### B5. Probability definitions

| Quantity | Definition | Where it appears |
|---|---|---|
| Measurement probability | P(x) = \|αₓ\|², the squared amplitude of bitstring x | Basis of everything below |
| Random-guess (baseline) probability | M/N, the chance that a uniformly random bitstring is valid. This is also the success probability before any Grover iteration. | B6 |
| Rotation angle | θ = arcsin(√(M/N)) | — |
| Theoretical success after k iterations | P_success(k) = sin²((2k + 1)·θ) | "Theoretical success" in the UI, `successProbability` in the API |
| Optimal iterations | k* = round(π/(4θ) − ½) | Chosen automatically when iterations are left empty |
| Measured success rate | (shots that gave a valid timetable) / (total shots) | `measuredSuccessRate` |
| Empirical probability of one bitstring | count / shots | Probability view of the histogram |
| Shot (sampling) uncertainty | standard error = √(p(1 − p)/shots). At p = 0.999 and 1,024 shots this is about ±0.1%. | Use for error bars |

Worked example for the 16-qubit data:
- M/N = 288/65,536 = 0.44%
- θ = 0.0663 rad
- k* = 11
- P_success(11) = sin²(23θ) = **0.998**
- Measured: **0.999** (1,023 of 1,024 shots valid)

### B6. Baseline

There are three baselines, each answering a different question:

| Baseline | 8-qubit seed | 16-qubit real data | Question it answers |
|---|---:|---:|---|
| **Random guessing**: probability that one random timetable is valid, M/N | 9.4% | 0.44% | Does the quantum circuit do better than chance? |
| Expected random guesses to find one valid timetable, N/M | 10.7 | 227.6 | Classical cost of finding one solution with no structure |
| **Brute force**: check all N | 256 | 65,536 | Cost of finding *all* solutions with no cleverness |

Random guessing is the key baseline for the quantum side. Without noise, Grover raises the 0.44% chance to 99.8%. With heavy noise it falls back to the baseline (B11).

### B7. Classical

- **Brute force** (`algorithms/bruteforce.py`) enumerates all (slots)^(courses) assignments and validates each. It is guaranteed complete and counts every valid timetable, but takes exponential time.
- **Backtracking** (`algorithms/backtracking.py`) assigns courses one at a time and checks the partial timetable after each step. It abandons a branch as soon as a constraint breaks, so it skips most of the search space and is still complete.

| | Seed (4 courses) | Real data (8 courses) |
|---|---:|---:|
| Brute force: evaluations | 256 | 65,536 |
| Brute force: first valid at evaluation | 76 | 6,940 |
| Backtracking: search nodes | 53 | 953 |
| Backtracking: first valid at node | 5 | 9 |
| Valid timetables (both) | 24 | 288 |

### B8. Quantum

- Grover's search (`algorithms/grover.py`, `quantum/oracle.py`, `quantum/circuit.py`) uses n = 2 × courses qubits.
- The phase oracle marks every valid encoding, and unused encodings stay unmarked.
- The optimal iteration count is used by default, with 1,024 shots on the Qiskit Aer statevector simulator.
- Every valid measured bitstring is decoded and re-validated before it is returned.

**An important honesty point: how the oracle is built.** To know which states to mark, the backend first runs the classical validator on all N bitstrings, then builds one phase flip per valid state (a truth-table oracle). Because of this:

- The 11 iterations count **oracle queries**, which is the cost measure of Grover's theory. Building the oracle already took a full classical enumeration.
- This is a correct **demonstration of amplitude amplification and query complexity**. It is **not** a demonstration of quantum advantage.
- A real advantage needs an oracle compiled from the constraints themselves, as a reversible circuit that checks conflicts on the qubits without listing the answers. That is the main piece of future work.

### B9. Results

Ideal simulator, 1,024 shots, single run:

| Metric | 8-qubit seed | 16-qubit real data |
|---|---:|---:|
| Search space N | 256 | 65,536 |
| Valid timetables M (all three solvers agree) | 24 | 288 |
| Grover iterations (optimal) | 2 | 11 |
| Theoretical success | 0.9998 | 0.998 |
| Measured success | 0.999 | 0.999 |
| Brute force time | ~4 ms | ~940 ms |
| Backtracking time | ~3 ms | ~69 ms |
| Grover simulation time (includes building the oracle) | ~106 ms | ~1,920 ms |
| Matches Purdue's real timetable | — | 1 of the 288 valid timetables matches Purdue's placement of 7/8 classes |

Times are from single runs on one laptop. **For the report, use the repeated-run table** in [results/repeated_runs.md](results/repeated_runs.md): 10 runs each, mean ± standard deviation. For example, on the real data Grover's measured success is 99.85 ± 0.11%, while brute force takes 1,388 ± 203 ms, backtracking 129 ± 49 ms and Grover 2,776 ± 310 ms. Counts, effort and success rates are stable. **Wall-clock times are not:** three batches on the same laptop gave brute-force means from 863 to 1,388 ms (power mode and background activity), so quote times as relative (backtracking ≈ 10× faster than brute force, Grover's simulation slowest), not as absolute values.

### B10. Comparison (classical vs quantum)

Compare like with like. The fair task is **"find one valid timetable"**:

| Method | Cost to find one valid timetable (16-qubit data) | Scaling |
|---|---|---|
| Random guessing | ~228 guesses on average (N/M) | O(N/M) |
| Brute force, in order | 6,940 evaluations | O(N) worst case |
| Backtracking | 9 nodes | Depends on the structure; exponential worst case |
| **Grover** | **11 oracle queries** (99.8% success per run) | **O(√(N/M))** |

For **"find and count all valid timetables"**: brute force needs 65,536 evaluations and backtracking 953 nodes. Plain Grover doesn't count; that would need quantum counting, a different algorithm.

How to say it:
- Grover beats unstructured search by the expected quadratic factor (11 vs ~228 queries).
- Backtracking wins in practice on this problem, because timetabling has structure it can exploit (pruning) and Grover ignores structure.
- On wall-clock time the classical solvers win. Simulating 2ⁿ amplitudes on a laptop is expensive, and the truth-table oracle needs a full enumeration first. Wall-clock time is therefore not a measure of quantum speed.

### B11. Noise and mitigation

**Where noise comes from on real hardware:**
- gate errors, mostly two-qubit (CX)
- decoherence: qubits lose their state over time, so deep circuits suffer most
- readout (measurement) errors
- crosstalk

The app's ideal simulators include none of these. The `aer_noisy` simulator models gate and readout noise for up to 10 qubits. Our offline study (`backend/experiments/noise_study.py`) ran the 8-qubit seed circuit (8,500 CX gates for 2 iterations) through Aer with these noise models:
- depolarizing noise, with the CX error p and single-qubit error p/10
- symmetric readout error

4,000 shots per point; random baseline = 9.4%.

| Noise (CX error, readout error) | Success, k = 1 | Success, k = 2 | Readout-mitigated, k = 2 |
|---|---:|---:|---:|
| none (ideal) | 0.652 | 1.000 | — |
| 10⁻⁵, 0 | 0.626 | 0.930 | — |
| 10⁻⁴, 0 | 0.458 | 0.521 | — |
| 10⁻³, 0 | 0.106 | **0.094 (= random guessing)** | — |
| 0, 2% | 0.575 | 0.867 | **0.964** |
| 10⁻⁵, 2% | 0.555 | 0.808 | **0.908** |

**What this shows:**
1. Grover is **very sensitive to noise** because its circuits are deep. Today's devices have two-qubit error rates around 10⁻³. At that level even the 8-qubit circuit is **no better than random guessing**.
2. The 16-qubit circuit has 2.68 million CX gates. Even at 10⁻⁵ per gate, the chance of an error-free run is about e^(−26.8) ≈ 10⁻¹². It **cannot** run on current or near-term hardware, which is why the project uses an ideal simulator. Real devices would also need extra SWAP gates for limited qubit connectivity, which makes this worse.
3. **More iterations aren't always better under noise.** At a CX error of 10⁻³, one iteration (0.106) beats two (0.094), because each extra iteration adds more noise than amplification.

**Mitigation techniques:**

| Technique | What it does | Status |
|---|---|---|
| Classical post-selection | Every measured bitstring is re-validated classically, so noise can never return a wrong timetable; it only lowers the hit rate. Checking a timetable is cheap, so this costs almost nothing. | **Already in the project** |
| Readout error mitigation | Calibrate the measurement confusion matrix and invert it | **In the app** (noisy runs). Offline: 0.867 → 0.964 |
| Fewer iterations under noise | Choose k for the best *noisy* success, not the ideal | Demonstrated (10⁻³ case) |
| Smaller circuits | A constraint-based oracle instead of a truth table; heavier transpiler optimisation | Future work |
| Zero-noise extrapolation, dynamical decoupling, Pauli twirling | Standard error-mitigation methods for hardware runs | Not implemented |
| Quantum error correction | Logical qubits | Long-term; beyond the project |

### B12. Noise score

The app reports all three for every `aer_noisy` run (the "Noise score" panel on the Quantum Solver page). All three are computed from the shot counts:

| Score | Formula | Meaning |
|---|---|---|
| **Noisy success** | valid shots / total shots | Directly comparable to the ideal success |
| **Advantage retention** (recommended headline) | (P_noisy − M/N) / (P_ideal − M/N) | 1 = noise did nothing; 0 = no better than random guessing |
| **Hellinger fidelity** | (Σₓ √(pₓ · qₓ))² between the noisy (p) and ideal (q) output distributions | How much the whole histogram matches the ideal one, not only the valid share |

Values from the noise study (k = 2, ideal success 1.000, baseline 0.094):

| Noise | Noisy success | Advantage retention | Hellinger fidelity |
|---|---:|---:|---:|
| CX 10⁻⁵ | 0.930 | 0.92 | 0.93 |
| CX 10⁻⁴ | 0.521 | 0.47 | 0.52 |
| CX 10⁻³ | 0.094 | **0.00** | 0.09 |
| Readout 2% | 0.867 | 0.85 | 0.87 |
| Readout 2%, mitigated | 0.964 | 0.96 | — |

Advantage retention is the clearest single number for the report. It answers "how much of Grover's benefit survives this noise?", and at today's error rates the answer is none.

---

## Reproducing everything

```powershell
pip install -r requirements.txt pylatexenc
python -m backend.app.database.pipeline             # rebuild the real dataset
python -m pytest backend/tests -q                   # all backend tests
python -m backend.experiments.circuit_stats seed unitime   # B4 resource table (~1 min)
python -m backend.experiments.draw_circuits         # B4 figures
python -m backend.experiments.noise_study           # B11/B12 tables (~25 min)
```
