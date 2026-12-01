# Quantum Timetable Optimization

A Hybrid Quantum-Classical University Timetable Optimization project using **Grover's Algorithm**, **Brute Force Search**, and **Backtracking Search** to find valid university course schedules.

## 1. Project Overview

This project explores how quantum computing can be applied to university timetable scheduling.

The system uses:

- **Quantum Algorithm:** Grover's Algorithm using Qiskit and Qiskit Aer.
- **Classical Algorithms:** Brute Force Search and Backtracking Search.
- **Backend:** Python and FastAPI.
- **Frontend:** React.
- **Dataset:** Generated synthetic university timetable data stored in JSON.

The initial prototype uses:

- 4 courses
- 4 lecturers
- 2 classrooms
- 4 time slots

Each course is assigned a fixed lecturer and classroom. The optimization algorithms search for suitable time slots.

## 2. Project Structure

```text
quantum-timetable/
│
├── .venv/                       # Python virtual environment
│
├── data/
│   ├── __init__.py
│   ├── generate_seed.py          # Generate synthetic seed data
│   ├── seed_loader.py            # Load seed data from JSON
│   └── timetable_seed.json       # Generated timetable dataset
│
├── quantum/
│   ├── __init__.py
│   ├── constraints.py            # Schedule validation rules
│   ├── oracle.py                 # Grover oracle
│   └── grover.py                 # Grover algorithm implementation
│
├── classical/
│   ├── __init__.py
│   ├── brute_force.py            # Brute Force Search
│   └── backtracking.py           # Backtracking Search
│
├── backend/
│   ├── __init__.py
│   └── main.py                   # FastAPI application
│
├── frontend/                     # React frontend
│
├── main.py                       # Main Python entry point
├── requirements.txt              # Python dependencies
├── .gitignore
└── README.md
```

## 3. Requirements

Before setting up the project, install:

- Python 3.10 or newer
- Node.js and npm (for the React frontend)
- Git
- Visual Studio Code (recommended)

Check your installed versions:

```bash
python --version
node --version
npm --version
git --version
```

## 4. Clone the Repository

Clone the project repository:

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
```

Navigate into the project folder:

```bash
cd quantum-timetable
```

> Replace `<YOUR_GITHUB_REPOSITORY_URL>` with the actual GitHub repository URL.

## 5. Set Up Python Environment

We use one Python virtual environment for the entire Python project.

### Windows

Create the virtual environment:

```bash
python -m venv .venv
```

Activate it using PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Or using Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

### macOS / Linux

Create the virtual environment:

```bash
python3 -m venv .venv
```

Activate it:

```bash
source .venv/bin/activate
```

When activated, your terminal should display:

```text
(.venv)
```

## 6. Install Dependencies

Make sure your virtual environment is activated.

Install all Python dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The `requirements.txt` file should contain:

```text
qiskit
qiskit-aer
numpy
matplotlib
fastapi
uvicorn
```

## 7. Generate Seed Data

The project uses synthetic seed data for algorithm testing and application development.

Generate the initial dataset:

```bash
python -m data.generate_seed
```

The generated dataset will be saved automatically to:

```text
data/timetable_seed.json
```

The generator uses a fixed random seed (`42`) by default, so teammates can generate the same initial dataset.

To load the generated dataset in Python:

```python
from data.seed_loader import load_seed_data

data = load_seed_data()

print(data["courses"])
print(data["lecturers"])
print(data["classrooms"])
print(data["time_slots"])
```

**Important:** Generate the seed data before running the algorithms or backend for the first time.

## 8. Run the Project

### Run the Main Python Program

From the project root directory:

```bash
python main.py
```

The main program loads the dataset and runs the classical Brute Force algorithm.

It displays:

- Total possible schedules
- Number of valid schedules
- Example valid schedules

For the initial configuration of 4 courses and 4 time slots, the search space contains:

```text
4^4 = 256 possible schedules
```

The number of valid schedules depends on the generated dataset and its constraints.

### Run the FastAPI Backend

Start the backend from the project root:

```bash
uvicorn backend.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

FastAPI interactive documentation:

```text
http://127.0.0.1:8000/docs
```

> The backend must have its FastAPI application and API routes implemented before this command can work.

The backend foundation is now available. Its route contract, run instructions, and test command are documented in [`backend/README.md`](backend/README.md).

## 9. Frontend Setup

The frontend uses React and Node.js.

After the React application has been initialized inside the `frontend/` directory, open a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

The frontend development server will display its local URL in the terminal.

> Frontend commands depend on the React project's `package.json` and configured scripts.

## 10. Scheduling Constraints

The project considers the following constraints:

| Constraint | Description |
|---|---|
| Lecturer Conflict | A lecturer cannot teach two courses at the same time. |
| Classroom Conflict | A classroom cannot be used by two courses at the same time. |
| Lecturer Availability | A course must be scheduled during its lecturer's available time slots. |
| One Slot Per Course | Each course must receive exactly one time slot. |

The same constraint rules should be used when evaluating the quantum and classical algorithms.

## 11. Git Workflow

Before starting development, make sure you are on the correct branch.

Check your current branch:

```bash
git branch
```

Create a new feature branch:

```bash
git checkout -b feature/your-feature-name
```

After making changes:

```bash
git add .
git commit -m "Describe your changes"
git push -u origin feature/your-feature-name
```

Create a Pull Request on GitHub when your changes are ready to be reviewed.

## 12. Important Notes for Team Members

1. Do not commit the `.venv/` directory.
2. Do not commit unnecessary Python cache files.
3. Always activate the virtual environment before running Python commands.
4. Install dependencies using `pip install -r requirements.txt`.
5. Generate seed data before running the algorithms if `timetable_seed.json` does not exist.
6. Use the shared JSON dataset instead of creating separate hardcoded datasets for each algorithm.
7. Keep the constraint validation logic consistent across all algorithms.
8. Communicate before changing the dataset structure because other modules depend on it.

## 13. Troubleshooting

### Python cannot find a module

Make sure the virtual environment is activated and dependencies are installed:

```bash
pip install -r requirements.txt
```

Run Python modules from the project root directory.

### Seed data file not found

Generate the dataset:

```bash
python -m data.generate_seed
```

### PowerShell does not allow environment activation

If PowerShell blocks activation, use Command Prompt instead:

```cmd
.venv\Scripts\activate.bat
```

### Port 8000 is already in use

Run the backend on another port:

```bash
uvicorn backend.main:app --reload --port 8001
```

---

## 14. Development Status

This project is under active development.

Features are being implemented progressively:

- [x] Initial project structure
- [x] Synthetic seed data generation
- [x] JSON seed data loading
- [x] Initial constraint validation
- [x] Brute Force Search
- [ ] Backtracking Search
- [ ] Grover's Algorithm implementation
- [ ] Quantum and classical performance comparison
- [ ] FastAPI integration
- [ ] React frontend integration

**Project:** Hybrid Quantum-Classical University Timetable Optimization  
**Purpose:** University Software Engineering Project
