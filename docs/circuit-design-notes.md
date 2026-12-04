# Circuit design notes: why the Grover circuit looks the way it does

> **Note (3 December 2026):** the real dataset was rebuilt as the most connected 8 classes (4 valid timetables instead of 288; see [unitime-data-report.md](unitime-data-report.md)). The Grover numbers below describe the earlier 288-solution dataset (phase 1 history). Current results: [comparison_unitime.md](results/comparison_unitime.md), [gas_unitime.md](results/gas_unitime.md), [noise_study_gas.md](results/noise_study_gas.md).

Branch: `existing-data` · Written: 2 December 2026
Related: [project-qa-guide.md](project-qa-guide.md) §B4 (circuit figures and sizes) · [presentation-notes.md](presentation-notes.md)

This note explains which circuit the project actually runs, whether the report figures show it faithfully, and why each design choice was made instead of the alternatives.

## 1. The circuit at a glance

```
|0>^n ──H^n──┬─[ Oracle ]──[ Diffuser ]─┬── measure all n qubits ── decode ── validate classically
             └──────── repeat k times ──┘
```

| Part | Code | What it does |
|---|---|---|
| Superposition | `quantum/grover.py` | H on every qubit, so all 2ⁿ timetables are equally likely |
| Oracle | `quantum/oracle.py` | Flips the sign of every valid timetable |
| Diffuser | `quantum/circuit.py` | Reflects every amplitude about the average, which makes the flipped ones grow |
| Iterations | `algorithms/grover.py` | k = round(π/(4θ) − ½) with sin θ = √(M/N) |
| Measurement and check | `algorithms/grover.py` | Every measured bitstring is decoded into a timetable and validated again |

| Dataset | Qubits n | Valid timetables M | Iterations k | CX gates after compiling |
|---|---:|---:|---:|---:|
| Seed (explanation) | 8 | 24 | 2 | 8,500 |
| Real UniTime data (main) | 16 | 288 | 11 | 2,676,718 |

## 2. Are the figures true to the project?

**Yes.** The figures are drawn by `backend/experiments/draw_circuits.py`. It calls the same functions the solver uses (`create_phase_oracle`, `create_diffusion_operator`) with the same valid timetables the solver marks.

**Proof:**
- The test `test_report_figure_circuit_is_the_circuit_the_solver_runs` (`backend/tests/test_quantum.py`) checks that the figure's circuit and the solver's circuit are the **same unitary matrix**.
- We ran the same check on the full 8-qubit seed circuit, and it passed.
- We checked that the oracle's matrix has a −1 on exactly the 24 valid timetables and +1 everywhere else.

The figures simplify only for readability. Nothing is left out:

| Figure | What is simplified | Why it is still faithful |
|---|---|---|
| [grover_seed_8q.png](figures/grover_seed_8q.png) | Oracle and diffuser are drawn as labelled boxes; the solver inlines their gates | Proven to be the identical unitary (test above) |
| [grover_unitime_16q_one_iteration.png](figures/grover_unitime_16q_one_iteration.png) | Shows 1 of the 11 iterations | All 11 iterations are identical |
| [oracle_one_state_8q.png](figures/oracle_one_state_8q.png) | Shows the block for 1 of the 24 valid timetables | The real oracle is 24 such blocks in a row; see the next figure |
| [oracle_full_seed_8q.png](figures/oracle_full_seed_8q.png) | Nothing | The complete 8-qubit oracle, all 24 blocks |
| [diffuser_8q.png](figures/diffuser_8q.png) | Nothing | The exact diffuser |

**What cannot be drawn:** the circuit the simulator executes after compiling to CX and single-qubit gates. That is 8,500 CX gates for 8 qubits and 2.7 million for 16 qubits, so we report it as numbers instead (project-qa-guide §B4).

**The dashboard is different.** The "C · Circuit" card on the Quantum Solver page is a hand-drawn schematic of the structure, and the code says so. Use the figures above in the report, not a screenshot of that card.

## 3. Design decisions and the alternatives we rejected

### D1. Algorithm: Grover's search

| Option | Why not chosen / why chosen |
|---|---|
| **Grover's search (chosen)** | Our problem is a *feasibility* search: find a timetable that breaks no rule. Grover is designed for exactly this. Its success probability has an exact formula, sin²((2k+1)θ), that we can check against measurements, and its quadratic speedup is proven. |
| QAOA | Built for *optimisation* (minimising a cost). It needs a cost function and a classical loop that tunes parameters, and it gives no guaranteed success probability. Better suited to soft constraints, which we don't model. |
| Quantum annealing (D-Wave) | Needs the problem rewritten as a QUBO and access to annealing hardware. It is a different computing model from the gate-based circuits in this course. |
| VQE | Finds ground-state energies (chemistry). It is not a natural fit for constraint satisfaction. |

### D2. Encoding: 2 qubits per course (binary slot index)

| Option | Qubits for 8 courses × 4 slots | Notes |
|---|---:|---|
| **Binary (chosen)**: each course stores its slot number in ⌈log₂ 4⌉ = 2 qubits | **16** | Every bitstring is a complete timetable with exactly one slot per course, so "one slot per course" holds automatically |
| One-hot: one qubit per (course, slot) pair | 32 | 2³² states, most of them meaningless (a course in 0 or 3 slots). Needs extra constraints, and is far beyond any simulator |
| Unary/other encodings | 24–32 | Same problem: more qubits than our 16-qubit limit |

Binary encoding is the smallest possible. Its only drawback appears when the slot count isn't a power of 2: some bit patterns then mean "no slot", and we simply leave those unmarked. With 4 slots there are none.

### D3. Oracle: a truth-table phase oracle

This is the most important decision, and the one the lecturer is most likely to ask about.

| Option | How it works | Why not chosen / why chosen |
|---|---|---|
| **Truth-table phase oracle (chosen)** | The backend runs the shared validator on every bitstring, then adds one "flip the sign of exactly this state" block per valid timetable | **Correct by construction**: it reuses the same validator as the classical solvers, so all three algorithms solve the identical problem (all find 288). It needs **no helper qubits**, so it fits the 16-qubit limit. Easy to explain and to draw. |
| Constraint-based reversible oracle | Build quantum logic that *checks the rules on the qubits* (for example "C1 and C2 not in the same slot") using helper (ancilla) qubits | This is what a real quantum advantage needs, because it never lists the answers. For our real problem a straightforward version needs 12 same-room checks + 2 slot-restriction checks + 1 output = **15 extra qubits, 31 in total**. Simulating 31 qubits needs a 32 GB state vector, far beyond our setup. It is also much harder to verify. |
| Qiskit `PhaseOracle` from a Boolean formula | Write the rules as a logical expression and let Qiskit compile it | Possible in Qiskit 2.6, but the formula for 8 courses is large, and the compiled circuit is a black box that is hard to explain. It also gives no guarantee of matching our Python validator. |
| A diagonal matrix (`Diagonal` gate) | Put the ±1 values straight onto a matrix | The same truth table in a less transparent form. Qiskit synthesises it into a similarly large circuit. |

**What this means:** building our oracle requires checking all 65,536 timetables classically first. So the project shows **amplitude amplification and query complexity** (11 oracle calls against ~228 random guesses on average). It does **not** show a real-world speedup. We say this openly in the report.

### D4. Phase flip instead of a bit-flip oracle with an extra qubit

The textbook oracle often flips an extra "answer" qubit prepared in |−⟩, and the sign comes back by phase kickback. Our oracle flips the sign directly. The two are mathematically equivalent, but ours **saves one qubit** (which matters at our 16-qubit limit) and is simpler to draw.

### D5. Multi-controlled Z built as H – multi-controlled X – H

Each oracle block flips the sign of one state like this:
1. X gates turn that state's 0-bits into 1s.
2. A Z controlled by all the other qubits flips the sign of |11…1⟩.
3. The X gates are undone.

We build the controlled-Z from H, a multi-controlled X (`mcx`) and H on the last qubit. This is a standard identity, and `mcx` is Qiskit's best-optimised multi-controlled gate.

### D6. Dense marking shortcut

If more than half of all states were valid, the oracle flips the *invalid* ones instead and adds a global sign. That gives the same operation with fewer gates. It doesn't trigger for our datasets (24/256 and 288/65,536), but it keeps the code correct and efficient for other inputs.

### D7. Diffuser: the standard construction

H on all qubits, X on all, multi-controlled Z, X on all, H on all. This implements the "reflection about the average" (2|s⟩⟨s| − I, up to a global phase that cannot be measured). There is no reason to deviate from the textbook here.

### D8. Number of iterations: computed from the known M

| Option | Why not chosen / why chosen |
|---|---|
| **k = round(π/(4θ) − ½), using the known M (chosen)** | We know M exactly, because the oracle is built from the full truth table. This k maximises sin²((2k+1)θ): 2 iterations → 99.98% for the seed, 11 → 99.8% for the real data. |
| Unknown-M search (start small and increase k randomly) | Needed when M is unknown; adds runs and complexity we don't need |
| Quantum counting (estimate M with phase estimation) | A separate algorithm with many more qubits |
| Fixed-point amplitude amplification | Never overshoots, but uses deeper circuits |

The dashboard lets you override k, to show that **too many iterations rotate past the answer** and success drops again.

### D9. Classical re-check after measurement

Every measured bitstring is decoded into a timetable and validated again before it is shown. Checking one timetable is cheap, so this costs almost nothing. It also means **noise can never cause the app to show an invalid timetable**; noise only lowers how often a valid one is measured.

### D10. Simulators

| Option | Why not chosen / why chosen |
|---|---|
| **Aer statevector, ideal (chosen for main results)** | Exact. 16 qubits = 65,536 amplitudes, about 1 MB, a couple of seconds per run. Shows the algorithm without hardware effects. |
| **Aer density matrix + noise model (chosen for the noise study, ≤ 10 qubits)** | Exact noisy simulation in one pass: about 1.4 s for the 8-qubit circuit. Memory grows as 4ⁿ, so 16 qubits would need 64 GB. |
| Aer trajectory (Monte-Carlo) noise | Also works, but simulates noise shot by shot: about 130 s for 4,000 shots of the 8-qubit circuit in our study. Too slow for the dashboard. |
| An IBM "fake" backend (noise calibrated from a real device) | More realistic noise, but the circuit must be routed onto the device's limited connections, which adds many SWAP gates. The results depend on one device's calibration date, which makes them harder to explain. A single noise rate we control is clearer for a study. |
| Real IBM quantum hardware | Needs an account and queue time. With 8,500 CX gates at today's error rates (~10⁻³), the output would be indistinguishable from random guessing. Our noise study shows exactly this. |

**Why depolarizing noise:** it is the standard first model in research studies. One parameter (the CX error rate) controls it, and single-qubit gates get a tenth of that rate, which matches typical hardware ratios. We add readout error because that is the error that readout mitigation can actually undo.

### D11. Size: 8 courses × 4 slots = 16 qubits

16 qubits is the backend's limit (`MAX_STATES = 65,536`). It keeps ideal runs to about 2 seconds and is large enough to show the speedup clearly (11 vs ~228). Why we chose 16 over 8 is recorded in [presentation-notes.md](presentation-notes.md).

## 4. Summary for the report

- The circuit is the textbook Grover structure, with a truth-table phase oracle that reuses the project's single validator. This is **correct by construction** and fits in 16 qubits with no helper qubits.
- The figures are drawn from the solver's own functions, and a test proves they are the same unitary the solver runs.
- The price of the truth-table oracle is that it must enumerate everything first, so we present **query complexity, not speedup**. A constraint-based oracle would remove that cost but needs about 31 qubits for our real problem, which is beyond simulation. It remains future work.
- The noise study and the 2.7-million-CX size show why this kind of circuit is not ready for today's hardware. The project uses simulators for that reason.
