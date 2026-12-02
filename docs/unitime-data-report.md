# Real timetable data: cleaning and preparation report

Branch: `existing-data` · Written: 2 December 2026

This note records how the project moved from synthetic seed data to real university timetable data, what was wrong with that data, how it was cleaned, and what the solvers produce on it. The per-rule row counts are regenerated on every run in [`pipeline_report.md`](../backend/app/database/data/unitime/reports/pipeline_report.md). This file explains the decisions behind them.

## 1. Summary

- The API now serves **real course timetabling data from Purdue University** (Computer Science department, Fall 2007), taken from the public UniTime benchmark.
- The raw data goes through a **six-step pipeline**: acquire, extract, clean, transform, validate, export. Each step saves its output so it can be inspected.
- The result is an **8-class, 4-slot problem (16 qubits)** that every solver can run.

| Solver | Valid timetables found | Effort | Time |
|---|---:|---|---:|
| Brute force | 288 | 65,536 candidate evaluations | ~870 ms |
| Backtracking | 288 | 953 search nodes | ~85 ms |
| Grover (Qiskit Aer, 16 qubits) | 288 marked states | 11 iterations, measured success 0.999 | ~2.3 s |

- **Ground truth:** Purdue's real timetable placed 7 of the 8 classes inside our time window. That placement satisfies every constraint we derived, and exactly one of the 288 valid timetables matches it.

## 2. Source data

| | |
|---|---|
| Benchmark | UniTime course timetabling data sets, <https://www.unitime.org/uct_datasets.php> |
| Format | UniTime XML v2.4, <https://www.unitime.org/uct_dataformat_v24.php> |
| Input problem | `pu-fal07-cs.zip`, 630 classes, 72 rooms, 136 group constraints, 2,003 students |
| Committed solution | `pu-fal07-cs-cs.zip`, where Purdue actually placed every class |

The site offers two different files called `pu-fal07-cs.zip`. The one under `data/josh/` has 984 classes and does not match the committed solution. The pipeline uses `data/pu-fal07-cs.zip` (630 classes), whose class and room IDs line up with the solution file. Both files are pinned by SHA-256 in [`config.py`](../backend/app/database/pipeline/config.py).

The data is anonymised. Classes, rooms and instructors are numeric IDs only, with no course names.

## 3. Pipeline

Run it from the repository root:

```powershell
python -m backend.app.database.pipeline                     # default: 8 classes x 4 slots
python -m backend.app.database.pipeline --classes 6 --slots 4
```

All data lives under `backend/app/database/data/unitime/`.

| Step | Module | Output | Purpose |
|---|---|---|---|
| 1 Acquire | `step1_acquire.py` | `raw/` | Download if missing, then verify checksums. Raw files are never edited. |
| 2 Extract | `step2_extract.py` | `interim/01_extracted/` | Flatten the XML into 10 CSV tables. Nothing is changed or dropped. |
| 3 Clean | `step3_clean.py` | `interim/02_cleaned/` | Apply rules C1–C11 and count what each one changes. |
| 4 Transform | `step4_transform.py` | in memory | Pick a real subproblem that fits the qubit limit and map it to the project schema. |
| 5 Validate | `step5_validate.py` | in memory | Run checks V1–V6. Any failure stops the pipeline. |
| 6 Export | `step6_export.py` | `processed/unitime_seed.json`, `reports/pipeline_report.md` | Publish the dataset the API reads. |

Keeping extract separate from clean means each cleaning decision can be audited by comparing the CSV files before and after.

## 4. Cleaning rules (step 3)

| Rule | What it does | Rows affected |
|---|---|---:|
| C1 Types and formats | Drops rows with malformed numbers, day masks (7 bits), week masks, or times outside the 288-slot day | 0 |
| C2 Duplicates | Drops exact duplicate rows. Also detects source IDs that are reused (see §5.1). | 0 duplicates, 88 reused-ID rows |
| C3 Referential integrity | Drops rows that point to a room, class or offering that doesn't exist | 0 |
| C4 Missing values | Fills in UniTime defaults: `roomToLimitRatio=1.0` (628 classes), `nrRooms=1` (625). Flags missing instructors instead of inventing them (143 classes to schedule). | see left |
| C5 Prohibited options | Drops time or room options whose preference means prohibited | 0 |
| C6 Room capacity | Drops room options smaller than classLimit × roomToLimitRatio | 0 |
| C7 Room sharing | Converts each room's sharing pattern into blocked periods for the CS department | 2 blocks |
| C8 Committed classes | Turns already-fixed classes into room bookings (476) and instructor bookings (2), and removes them from the option tables | 455 classes |
| C9 Unschedulable classes | Drops free classes left with no time option or no room option | 0 |
| C10 Constraints | Keeps required (hard) group constraints and drops soft preferences | 18 soft, 1 too small |
| C11 Reference solution | Keeps Purdue's real placement only where it matches a cleaned option | 0 |

After cleaning there are 630 classes: 175 to schedule and 455 committed.

Most format rules affected 0 rows, which means this benchmark is well formed. The rules still run every time, so a different UniTime file (another department or term) gets the same checks.

## 5. Data problems found

### 5.1 Reused constraint IDs (the most important finding)

In the source file, **80 different SAME_STUDENTS constraints all use `id="89"`**, and 8 SAME_ROOM constraints all use `id="243"`. Only 50 of the 136 constraints have a unique ID.

The first version of the pipeline grouped constraints by ID, which merged the 80 constraints into one fake group of 121 classes. That had two effects:

- Almost every class was linked to every other, so only 2 of the requested 8 classes could be selected.
- Purdue's own timetable appeared to break the constraint 339 times.

Check V5 (ground truth) caught this: Purdue placed a class in a slot that our derived rules had forbidden. Constraints are now keyed by their position in the file (`group_key`), and the original ID is kept for tracing. After the fix, every student constraint is fully respected by Purdue's timetable.

**Lesson:** never assume a source ID is unique. Check it.

### 5.2 Missing instructors

143 of the 175 classes to schedule (82%) have no instructor in the data. Mostly these are lab sections. Two ways to handle the missing value:

- **One shared "Unknown" lecturer.** Rejected: it would forbid any two of these classes from sharing a slot, which is a clash that doesn't exist.
- **A placeholder lecturer per class** (`NA<classId>`). Chosen: this adds no false constraints. The class is marked `has_instructor=false` instead of being given an invented name.

### 5.3 Committed classes

455 classes (72%) were already fixed by Purdue before this department was solved. They aren't decisions for our solvers, but they do occupy rooms and instructors, so they become bookings. Free classes can't use a booked room or a busy instructor at those times.

### 5.4 Room sharing

Seven rooms have a weekly sharing pattern. Two produce real blocks for the CS department:

- Room 67: Wednesday 18:30–21:30 belongs to department 78.
- Room 76: not available Monday 07:30–18:30.

### 5.5 Week patterns

Classes carry a `dates` bitmask for the days of the term they meet (13 distinct patterns). Two meetings only overlap if they share a weekday, a time and a week. Ignoring the weeks would report clashes between classes that run in different halves of the term.

## 6. Building the solvable problem (step 4)

The full problem has 175 classes with up to 45 time options each, far beyond a 16-qubit Grover simulation. The subproblem is chosen as follows:

1. **Eligible classes (T1).** A class is eligible if it has exactly one allowed room, which fits the project's "fixed room" model. 108 classes that can use several rooms are out of scope, leaving 67.
2. **Time window (T2).** Four non-overlapping two-hour meeting times on one day, chosen where Purdue's real timetable placed the most eligible classes. The result: Friday 09:30, 11:30, 13:30 and 15:30.
3. **Class selection (T3).** Busiest rooms first. A class is never selected if it is tied to an already selected class by a constraint the solvers cannot express. A student group never gets more members than there are slots.
4. **Availability (T4).**
   - A course's allowed slots are its real time options, minus slots that clash with a fixed class sharing its students.
   - A room is unavailable when it is booked by a committed class or blocked by room sharing.
   - A lecturer is unavailable when the instructor is teaching a committed class.
5. **Encoding (T5).** Slots are numbered 0–3. Courses become `C1..C8`, rooms `R<id>`, lecturers `I<id>` or `NA<classId>`. The source IDs are kept in the output for tracing.

### How each kind of UniTime constraint is handled

| UniTime constraint | Meaning | Handling |
|---|---|---|
| SAME_STUDENTS, DIFF_TIME | Must not overlap | Against a committed class: the clashing slots are removed. Between two selected classes: exported as `studentGroups` and enforced by the new `student_conflict` rule. |
| SPREAD (26) | Spread a course's sections across the week | UniTime scores this as a penalty even when it is marked required, so it is an optimisation goal, not a feasibility rule. Not modelled. |
| SAME_TIME and other types | Not expressible in our model | The linked classes are never selected together. |
| Soft preferences (18) | Preferences only | Dropped in C10, because our solvers find feasible timetables and don't optimise a score. |

## 7. Validation (step 5)

| Check | Result |
|---|---|
| V1 Schema | Loads into the API's `ProblemConfiguration` model |
| V2 References | Every lecturer, room and slot ID exists |
| V3 Availability | Every course has a slot where it, its lecturer and its room are all free |
| V4 Qubit budget | 16 qubits (limit 16) |
| V5 Ground truth | Purdue's real placement of 7/8 classes breaks none of our constraints |
| V6 Feasibility | Backtracking finds 288 valid timetables out of 65,536 |

V5 is the key check. If cleaning or transformation produces a rule that reality breaks, the pipeline fails instead of publishing a wrong dataset. That is how the problem in §5.1 was found.

## 8. Final dataset

File: `backend/app/database/data/unitime/processed/unitime_seed.json`

| Course | Purdue class | Room | Allowed slots | Purdue's real slot |
|---|---|---|---|---|
| C1 | 948 (22 seats) | R71 | 0, 1, 2, 3 | 3 |
| C2 | 967 (22 seats) | R71 | 0, 1, 2, 3 | 0 |
| C3 | 970 (22 seats) | R71 | 0, 1, 2, 3 | 1 |
| C4 | 972 (22 seats) | R71 | 0, 1, 2, 3 | 2 |
| C5 | 1032 (18 seats) | R72 | 0, 1, 2, 3 | 3 |
| C6 | 1033 (21 seats) | R72 | 1, 2, 3 | 1 |
| C7 | 1035 (20 seats) | R72 | 1, 2, 3 | 2 |
| C8 | 1031 (18 seats) | R72 | 0, 1, 2, 3 | outside window |

Rooms: R71 (24 seats) and R72 (25 seats), both free in all four slots. Constraints enabled: lecturer conflict, classroom conflict, one slot per course, lecturer availability, student conflict.

The conflicts in this problem come from two places: each room must hold four classes in four slots, and C6 and C7 can't use slot 0. That leaves 4! × 12 = 288 valid timetables.

## 9. Code changes

| Area | Change |
|---|---|
| `backend/app/database/pipeline/` | New: the six-step pipeline |
| `backend/app/database/data/unitime/` | New: raw, interim, processed and reports folders |
| `schemas/scheduling.py` | New `student_conflict` constraint and `studentGroups` field |
| `engine/validator.py` | Enforces `student_conflict`. Brute force, backtracking and the Grover oracle all use this validator, so the rule applies to every solver. |
| `services/configuration.py`, `main.py` | `TIMETABLE_DATASET` = `unitime` (default) or `seed` |
| `data/unitime_loader.py` | Reads the processed file and loads student groups |
| Frontend `types`, `lib/scheduling.ts`, `configurationStore.ts` | Mirror the new constraint. Deleting a course also removes it from student groups. |
| Tests | `test_pipeline.py` (11 tests, including a full reproducibility check). `test_api.py` now covers both datasets. 36/36 pass. |
| Removed | `import_unitime.py` and the old `data/unitime_seed.json`, both replaced by the pipeline |

## 10. Limitations and next steps

- **No real lecturer clashes in this cut.** All 8 selected classes lack an instructor. Choosing classes with real instructors, where they exist, would exercise the lecturer rules.
- **No student groups in this cut.** None of the 8 classes share students, so `student_conflict` is implemented and tested but inactive here. Other `--classes`/`--slots` choices may activate it.
- **Multi-room classes are excluded** (108 classes). Supporting a list of allowed rooms per course would let far more of the real problem in.
- **Decision (2 December 2026): the project keeps 16 qubits** (8 classes × 4 slots) as the main configuration. The reasons and the points to raise with the lecturer are in [presentation-notes.md](presentation-notes.md).
- **The 16-qubit ceiling** limits the problem to about 8 courses × 4 slots, or 5 × 8. Larger real instances can still be solved classically for comparison.
- **SPREAD and soft preferences are ignored.** Adding an objective, such as a penalty score, would let the project compare timetable quality as well as feasibility.

## 11. Reproducing

```powershell
pip install -r requirements.txt
python -m backend.app.database.pipeline          # rebuild the data and the report
python -m pytest backend/tests                   # 36 tests
python -m backend.app.database.data.try_unitime  # all solvers vs. Purdue's real timetable
uvicorn backend.main:app --reload                # API serves the UniTime data
```

In the dashboard, press **Reload from backend** on the Configuration page so the browser replaces any seed data it has saved.
