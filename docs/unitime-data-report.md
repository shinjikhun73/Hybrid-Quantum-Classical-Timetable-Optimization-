# Real timetable data: cleaning and preparation report

Branch: `existing-data` · Written: 2 December 2026 · Updated: 3 December 2026 (most connected selection, two instances, preferences)

This note records how the project moved from synthetic seed data to real university timetable data, what was wrong with that data, how it was cleaned, and what the solvers produce on it. The per-rule row counts are regenerated on every run in [`pipeline_report_8x4.md`](../backend/app/database/data/unitime/reports/pipeline_report_8x4.md) and [`pipeline_report_4x4.md`](../backend/app/database/data/unitime/reports/pipeline_report_4x4.md). This file explains the decisions behind them.

## 1. Summary

- The API now serves **real course timetabling data from Purdue University** (Computer Science department, Fall 2007), taken from the public UniTime benchmark.
- The raw data goes through a **six-step pipeline**: acquire, extract, clean, transform, validate, export. Each step saves its output so it can be inspected.
- The pipeline publishes two real instances, both chosen as the **most connected** classes (shared real instructors, SAME_STUDENTS links, shared rooms):
  - **main:** 8 classes × 4 slots = **16 qubits**, 4 valid timetables out of 65,536
  - **small:** 4 classes × 4 slots = **8 qubits**, 36 valid out of 256 (for oracle proofs)
  - **loose:** 4 classes × 4 slots = **8 qubits**, 54 valid out of 256, only for the noise experiments. Selected the same way, but the selection prefers the fewest links and the most valid timetables once every constraint binds, so Grover already helps after one iteration.
- 4 of the 5 hard constraints really bind on both instances. **Room availability cannot bind on this real data** (see §10).
- Real time preferences (per slot) and room preferences are kept for the soft cost.

| Solver (main instance) | Valid timetables found | Effort | Time |
|---|---:|---|---:|
| Brute force | 4 | 65,536 candidate evaluations | ~0.9 s |
| Backtracking | 4 | 76 search nodes | ~8 ms |

- **Ground truth:** Purdue's real timetable placed 2 of the 8 main classes (3 of the 4 small ones) inside the chosen slots, and that placement breaks none of our constraints (check V5).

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
python -m backend.app.database.pipeline                     # both instances: 8x4 (16 qubits) and 4x4 (8 qubits)
python -m backend.app.database.pipeline --classes 6 --slots 4   # one custom instance
```

All data lives under `backend/app/database/data/unitime/`.

| Step | Module | Output | Purpose |
|---|---|---|---|
| 1 Acquire | `step1_acquire.py` | `raw/` | Download if missing, then verify checksums. Raw files are never edited. |
| 2 Extract | `step2_extract.py` | `interim/01_extracted/` | Flatten the XML into 10 CSV tables. Nothing is changed or dropped. |
| 3 Clean | `step3_clean.py` | `interim/02_cleaned/` | Apply rules C1–C11 and count what each one changes. |
| 4 Transform | `step4_transform.py` | in memory | Pick the most connected real subproblem that fits the qubit limit and map it to the project schema. |
| 5 Validate | `step5_validate.py` | in memory | Run checks V1–V6 (any failure stops the pipeline) and report V7, which constraints bind. |
| 6 Export | `step6_export.py` | `processed/unitime_8x4.json`, `processed/unitime_4x4.json`, `reports/pipeline_report_<size>.md` | Publish the datasets the API reads. |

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

The full problem has 175 classes with up to 45 time options each, far beyond a 16-qubit simulation. The goal of the cut is that **as many of the 5 hard constraints as possible really bind**, using only real links:

1. **Eligible classes (T1).** Every class still to schedule. A class's room is fixed to the room Purdue really used, because the quantum data register holds only the time slot (2 qubits per course). 108 classes had several allowed rooms; they are now in scope with their real room. Classes with an inexpressible hard link (e.g. SAME_TIME) to a committed class stay out.
2. **Slots (T2).** A slot is **one time point on one weekday** (e.g. "Fri 08:30"). A class can use slot k with its own real meeting pattern that covers that point (e.g. Mon+Wed+Fri 08:30–09:30, or Fri 08:30–09:30). This matters because the only two instructors with two classes to schedule teach them in different patterns (Mon+Wed+Fri vs Friday only), and an older model that needed one shared pattern per slot could never make the lecturer rule bind. The model stays exact:
   - two meetings that cover the same day and time point overlap, so **the same slot is a real clash**;
   - linked classes whose meetings would overlap across two different slots are never selected together, so **different slots are never a hidden clash** (a test checks both directions for every linked pair).
3. **Selection (T3).** Classes are linked by a shared real instructor (weight 9, the rarest link), shared students (SAME_STUDENTS / DIFF_TIME, weight 3) and a shared room (weight 1). Windows of 4 time points on Monday–Friday (07:30–17:00, every 30 minutes) are scored by these links. On the best 60 windows a greedy step grows the selection from the most connected classes and from every class with a lecturer link. It prefers classes that make a new constraint bind on its own, keeps at least one valid timetable, and requires every slot to be usable by some selected class. The selections are ranked by the number of binding constraints, then the weighted links, then how many classes Purdue placed inside the window.
4. **Availability (T4).**
   - A course's allowed slots are those where it has a meeting, minus slots that clash with a committed class sharing its students.
   - A room or lecturer is unavailable in a slot when a committed booking clashes with every selected class that could use it there. If only some of them clash, the clash is recorded on those courses only, so nothing is blocked that isn't real.
5. **Encoding (T5).** Slots are numbered 0–3. Courses become `C1..`, rooms `R<id>`, lecturers `I<id>` or `NA<classId>`. Each course also carries its real meeting per slot, its UniTime time preference per slot (`time_prefs`) and its room preference (`room_pref`). Source IDs are kept for tracing.

### How each kind of UniTime constraint is handled

| UniTime constraint | Meaning | Handling |
|---|---|---|
| SAME_STUDENTS, DIFF_TIME | Must not overlap | Against a committed class: the clashing slots are removed. Between two selected classes: exported as `studentGroups` and enforced by the new `student_conflict` rule. |
| SPREAD (26) | Spread a course's sections across the week | UniTime scores this as a penalty even when it is marked required, so it is an optimisation goal, not a feasibility rule. Not modelled. |
| SAME_TIME and other types | Not expressible in our model | The linked classes are never selected together. |
| Soft group preferences (18) | Preferences between classes | Dropped in C10. The per-class time and room preferences are a different thing: they are kept as the soft cost. |

## 7. Validation (step 5)

| Check | Result |
|---|---|
| V1 Schema | Loads into the API's `ProblemConfiguration` model |
| V2 References | Every lecturer, room and slot ID exists |
| V3 Availability | Every course has a slot where it, its lecturer and its room are all free |
| V4 Qubit budget | 16 qubits (main) / 8 qubits (small), limit 16 |
| V5 Ground truth | Purdue's real placement of the classes it put inside the window breaks none of our constraints |
| V6 Feasibility | Backtracking finds 4 valid timetables out of 65,536 (main), 36 out of 256 (small) |
| V7 Binding | Each constraint is switched off on its own and the valid timetables are counted again (table below) |

| Constraint | Main: restrictions | Main: valid without it | Small: restrictions | Small: valid without it | Binds? |
|---|---:|---:|---:|---:|---|
| Lecturer conflict | 3 pairs | 8 | 1 pair | 54 | yes |
| Room conflict | 8 pairs | 160 | 1 pair | 48 | yes |
| Student-group conflict | 4 pairs | 10 | 1 pair | 54 | yes |
| Lecturer/course availability | 11 blocked (course, slot) | 864 | 3 | 108 | yes |
| Room availability | 0 | 4 | 0 | 36 | **no** |

V5 is the key check. If cleaning or transformation produces a rule that reality breaks, the pipeline fails instead of publishing a wrong dataset. That is how the problem in §5.1 was found.

## 8. Final datasets

Main instance, `backend/app/database/data/unitime/processed/unitime_8x4.json`. Slots: Fri 07:30, Fri 08:30, Fri 11:30, Fri 16:30.

| Course | Purdue class | Lecturer | Room | Allowed slots | Time preference per slot | Purdue's real slot |
|---|---|---|---|---|---|---|
| C1 | 940 (22 seats) | none listed | R70 | 0, 1, 2, 3 | 0, 0, 0, 0 | 0 |
| C2 | 1037 (36 seats) | I461 | R70 | 1, 2, 3 | –, 4, 4, 1 | outside window |
| C3 | 1038 (18 seats) | none listed | R65 | 2, 3 | –, –, 0, 0 | outside window |
| C4 | 1039 (18 seats) | none listed | R65 | 2, 3 | –, –, 0, 0 | outside window |
| C5 | 1052 (20 seats) | I461 | R74 | 1, 2, 3 | –, 4, 4, 1 | outside window |
| C6 | 1053 (20 seats) | I461 | R74 | 2, 3 | –, –, 16, 16 | outside window |
| C7 | 1055 (36 seats) | I469 | R70 | 1, 2, 3 | –, 0, 0, 0 | outside window |
| C8 | 1056 (36 seats) | I470 | R70 | 1, 2 | –, -1, 1, – | 1 |

Student groups: {C7, C8}, {C2, C3}, {C2, C4}, {C5, C6}. Instructor 461 teaches C2, C5 and C6. UniTime preferences: negative = preferred, positive = discouraged.

Small instance, `processed/unitime_4x4.json`: classes 940, 1037, 1038, 1053. Slots: Fri 07:30, 09:30, 11:30, 14:30. Instructor 461 teaches 1037 and 1053, and 1037 and 1038 share students.

Loose instance, `processed/unitime_4x4-loose.json`: classes 940, 948, 1037, 1053, same slots. Lecturer, room, student and availability constraints all bind, and 54 of the 256 timetables are valid.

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
| Tests | `test_pipeline.py`: cleaning rules, reproducibility of both instances, real ids only, exactness of the slot model, the binding report. `test_api.py` covers all datasets. |
| Removed | `import_unitime.py` and the old `data/unitime_seed.json`, both replaced by the pipeline |

## 10. Limitations and next steps

- **Room availability cannot bind on this real data.** The CS rooms (64–78) have no committed bookings, and the two room-sharing blocks (room 76 on Monday, room 67 on Wednesday evening) never clash with a remaining class option. The rule is implemented and tested, but this data never triggers it.
- **Room preference is a constant per class.** Each class keeps the room Purdue used, so its room preference is the same in every timetable. It is kept in the data and the cost but cannot change which timetable is best. Time preferences do vary by slot.
- **Only 3 to 5 of the classes have a real instructor.** Most CS lab sections have none in the source (143 of 175). They get a placeholder lecturer each, which adds no false clashes.
- **Slot model.** A slot is one time point, and a class can only use slots that one of its real meetings covers. Purdue placed only some of the selected classes inside the chosen window (2 of 8, and 3 of 4).
- **SPREAD is not modelled**: it balances sections over the week and is an optimisation goal in UniTime.
- **The 16-qubit ceiling** limits the main problem to 8 courses × 4 slots.

## 11. Reproducing

```powershell
pip install -r requirements.txt
python -m backend.app.database.pipeline          # rebuild both instances and their reports
python -m pytest backend/tests -q                # all backend tests
python -m backend.app.database.data.try_unitime  # all solvers vs. Purdue's real timetable
uvicorn backend.main:app --reload                # API serves the UniTime data
```

In the dashboard, press **Reload from backend** on the Configuration page so the browser replaces any seed data it has saved.
