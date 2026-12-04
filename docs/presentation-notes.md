# Presentation notes: what to tell the lecturer

> **Note (3 December 2026):** the real dataset was rebuilt as the most connected 8 classes (4 valid timetables instead of 288; see [unitime-data-report.md](unitime-data-report.md)). The Grover numbers below describe the earlier 288-solution dataset (phase 1 history). Current results: [comparison_unitime.md](results/comparison_unitime.md), [gas_unitime.md](results/gas_unitime.md), [noise_study_gas.md](results/noise_study_gas.md).

Branch: `existing-data` · Written: 2 December 2026
Companion to [unitime-data-report.md](unitime-data-report.md), which has the full data-cleaning details.

## 1. Decision: we present 16 qubits

The main demo uses the **real Purdue timetable data at 16 qubits** (8 classes × 4 time slots). The 8-qubit synthetic seed (4 × 4) is kept only for explaining how the circuit works.

| | 8 qubits (seed) | 16 qubits (real data) |
|---|---:|---:|
| Possible timetables (N) | 256 | 65,536 |
| Valid timetables (M) | 24 | 288 |
| Grover iterations | 2 | 11 |
| Theoretical success probability | 0.9998 | 0.998 |
| Measured success (1,024 shots) | 0.999 | 0.999 |
| Brute force evaluations | 256 | 65,536 |
| Backtracking search nodes | fewer than 256 | 953 |
| Grover simulation time | ~0.1 s | ~2 s |

**Why 16 qubits:**
- On the Qiskit Aer simulator, 16 qubits is ordinary (65,536 amplitudes), not hard. It runs in about 2 seconds.
- The speedup is visible: brute force checks 65,536 timetables, Grover needs 11 oracle iterations (close to the theoretical √(N/M)).
- The problem has real structure: two rooms, and classes that are not allowed in some slots. At 8 qubits on real data, the answer is just every ordering of 4 classes in one room.
- 16 is the backend's limit (`MAX_STATES = 65,536`), so it is the largest problem the project supports.

To switch datasets: `TIMETABLE_DATASET=seed` for the explanation part, `unitime` (the default) for the results.

## 2. Key messages (say these early)

1. **The data is real.** It is Purdue University's Computer Science timetable, Fall 2007, from the public UniTime benchmark. Every class, room, meeting time and capacity is real. We cleaned it with a documented six-step pipeline: acquire, extract, clean, transform, validate, export.
2. **We checked our data against reality.** Purdue's actual timetable placed 7 of our 8 classes in our time window, and it satisfies every constraint we derived. If our cleaning had produced a rule that reality breaks, the pipeline would have refused to publish the data.
3. **The cleaning found a real defect in the source data.** 80 different constraints share the same id (`89`). Grouping them by id merged them into one fake 121-class constraint, which made Purdue's own timetable look broken. Our ground-truth check caught it.
4. **All three solvers agree.** Brute force, backtracking and Grover each find exactly 288 valid timetables, and all three check timetables with the same validator.
5. **We are clear about the limits.** Grover is shown as a demonstration of query complexity on a simulator. It is not a claim of real quantum advantage (see §3).

## 3. Expected questions and our answers

**"Is this a real quantum speedup?"**
No, and we don't claim one. Our oracle is a truth-table oracle. To know which states to mark, the backend first checks all 65,536 timetables classically, then builds a phase flip for each valid one (288 multi-controlled Z gates per iteration). What we demonstrate is the number of **oracle queries**: 11 for Grover against 65,536 classical evaluations, which matches the theoretical O(√(N/M)). A real advantage would need an oracle built from the constraints themselves, as a reversible circuit, without listing the answers.

**"Why only 16 qubits? Real timetables are much bigger."**
Simulating n qubits needs 2ⁿ amplitudes. Our backend caps at 2¹⁶ to keep runs to a few seconds. Purdue's full CS problem in this dataset has 630 classes (175 still to schedule), far beyond any simulator or current hardware. So we take a **real slice** of it, and the pipeline documents exactly how that slice is chosen.

**"Would this run on real quantum hardware?"**
Not reliably. 11 iterations of a 288-term oracle on 16 qubits is far too deep for today's noisy devices. That is why we use the Aer simulator, and it is the standard choice for algorithm studies like ours.

**"How many qubits per course, and why?"**
ceil(log₂(number of slots)) per course. With 4 slots that is 2 qubits per course, so 8 courses use 16 qubits. Each course's 2 bits encode its slot index.

**"How do you know the oracle marks the right states?"**
The oracle is built from the same validator that brute force and backtracking use. All three give the same count (288), and every Grover measurement is decoded and validated again. The test suite checks this.

**"Why didn't you schedule all 175 classes?"**
Three reasons:
- The qubit limit (above).
- Our model gives each course one fixed room, so 108 classes that can use several rooms are out of scope.
- Constraints the model cannot express (for example SAME_TIME) rule out selecting some pairs together.

These are documented as limitations and next steps.

**"Some lecturers are named NA948 and so on. Is that fake data?"**
No. 143 of the 175 real classes (82%) have no instructor listed in Purdue's data. That is a missing value. We gave each class its own placeholder instead of one shared "Unknown" lecturer, because a shared one would invent clashes that don't exist. We flag these classes; we don't invent names.

**"What are the constraints?"**
Five:
- lecturer conflict
- classroom conflict
- one slot per course
- availability (course, lecturer and room)
- student conflict: classes that share students cannot share a slot. We added this rule for the real data.

Purdue's SPREAD constraints are balancing goals, not feasibility rules, so we do not model them.

**"Why is Grover slower in seconds than backtracking?"**
Simulating a quantum computer on a classical computer costs time that grows exponentially with the number of qubits. The fair comparison is the effort column (queries, evaluations, nodes), not wall-clock time.

**"Why Friday 09:30–17:30?"**
The pipeline picks the four non-overlapping two-hour slots where Purdue really placed the most eligible classes. That gives us real competition for rooms and a real timetable to compare against.

## 4. Demo checklist

- [ ] Backend: `uvicorn backend.main:app --reload` (UniTime is the default dataset)
- [ ] Frontend running at http://localhost:8443. If `pnpm` fails, run `node node_modules/vite/bin/vite.js`.
- [ ] In the app: **Configuration → Reload from backend** (clears any old seed data saved in the browser)
- [ ] Check the Quantum Solver circuit view is readable at 16 qubits, and decide in advance what to show
- [ ] Run all three algorithms once before presenting (expect 288 / 288 / 288)
- [ ] Have `docs/unitime-data-report.md` and `backend/app/database/data/unitime/reports/pipeline_report_8x4.md` open as backup
- [ ] Optional: `python -m backend.app.database.data.try_unitime` prints the comparison with Purdue's real timetable in one command

## 5. Suggested running order (about 10 minutes)

1. Problem: university timetabling, and why it is hard (search space = slots^courses).
2. Encoding and circuit, shown on the 8-qubit seed: 2 qubits per course, the oracle, the diffuser, 2 iterations.
3. Real data: the Purdue source, the six-step pipeline, and the duplicated-id finding.
4. Results at 16 qubits: the comparison table, Grover's measurement histogram, the match with Purdue's real timetable.
5. Limits and next steps: the truth-table oracle, multi-room classes, objective-based (soft) constraints.
