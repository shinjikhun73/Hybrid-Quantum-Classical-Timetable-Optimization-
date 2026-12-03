"""Paths, sources and parameters shared by every pipeline step."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

DATA_ROOT = Path(__file__).resolve().parent.parent / "data" / "unitime"
RAW_DIR = DATA_ROOT / "raw"              # 1. downloaded files, never edited
EXTRACTED_DIR = DATA_ROOT / "interim" / "01_extracted"  # 2. XML flattened to tables, no changes
CLEANED_DIR = DATA_ROOT / "interim" / "02_cleaned"      # 3. tables after the cleaning rules
PROCESSED_DIR = DATA_ROOT / "processed"  # 4-6. the problem the solvers read
REPORTS_DIR = DATA_ROOT / "reports"


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    sha256: str
    member: str  # XML file inside the zip

    @property
    def path(self) -> Path:
        return RAW_DIR / Path(self.url).name


# UniTime benchmark data, Purdue University, Fall 2007, Computer Science department.
# https://www.unitime.org/uct_datasets.php  (XML format v2.4: https://www.unitime.org/uct_dataformat_v24.php)
INPUT = Source(
    name="input problem",
    url="https://www.unitime.org/data/pu-fal07-cs.zip",
    sha256="2b88de868e0c41dd69c896934027bdb29faf1f45924c2db03e48bf815e14b1fa",
    member="pu-fal07-cs.xml",
)
SOLUTION = Source(
    name="committed solution (where Purdue really placed every class)",
    url="https://www.unitime.org/data/pu-fal07-cs-cs.zip",
    sha256="2e5208dbc5944b11c91cbfa157859eafba2e6b2b3edcbf7b2697e503a50bcd02",
    member="pu-fal07-cs-cs.xml",
)
SOURCES = (INPUT, SOLUTION)

# UniTime time grid: 288 five-minute slots per day, 7 days per week.
MINUTES_PER_SLOT = 5
SLOTS_PER_DAY = 288
DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

# Must match MAX_STATES = 65_536 in backend/app/algorithms/grover.py (2**16).
MAX_GROVER_QUBITS = 16

# A UniTime preference this large (or "P") means "prohibited".
PROHIBITED_PREF = 100.0


@dataclass(frozen=True)
class PipelineParams:
    """Size of the subproblem cut out for the solvers (qubits = classes * ceil(log2(slots)))."""
    n_classes: int = 8
    n_slots: int = 4
    # "connected": the most connected classes (tight, many clashes).
    # "loose": linked classes that still let many timetables through (noise experiments).
    goal: str = "connected"

    @property
    def name(self) -> str:
        suffix = "" if self.goal == "connected" else f"-{self.goal}"
        return f"{self.n_classes}x{self.n_slots}{suffix}"

    @property
    def processed_file(self) -> Path:
        return PROCESSED_DIR / f"unitime_{self.name}.json"

    @property
    def report_file(self) -> Path:
        return REPORTS_DIR / f"pipeline_report_{self.name}.md"


# The published instances:
#  MAIN   the tight 16-qubit problem every solver is compared on
#  SMALL  the most connected 8-qubit problem (oracle correctness proofs)
#  LOOSE  an 8-qubit problem with many valid timetables, used only for the noise experiments
#         (Grover helps visibly after 1-2 iterations, so noise effects can be measured)
MAIN = PipelineParams(8, 4)
SMALL = PipelineParams(4, 4)
LOOSE = PipelineParams(4, 4, goal="loose")
INSTANCES = (MAIN, SMALL, LOOSE)
