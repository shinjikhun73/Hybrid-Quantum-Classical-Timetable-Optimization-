"""Run the whole UniTime data pipeline, step by step.

    python -m backend.app.database.pipeline                 # 8 classes x 4 slots (16 qubits)
    python -m backend.app.database.pipeline --classes 6     # smaller problem
    python -m backend.app.database.pipeline --no-download   # fail instead of downloading missing raw files

Steps and where their output goes (under backend/app/database/data/unitime/):
  1 acquire    raw/                    original zips, checksum-verified
  2 extract    interim/01_extracted/   XML flattened to CSV tables, unchanged
  3 clean      interim/02_cleaned/     CSV tables after cleaning rules C1-C11
  4 transform  (in memory)             real subproblem in the project schema
  5 validate   (in memory)             checks V1-V6, stops on failure
  6 export     processed/unitime_seed.json and reports/pipeline_report.md
"""
from __future__ import annotations

import argparse

from backend.app.database.pipeline import (
    step1_acquire, step2_extract, step3_clean, step4_transform, step5_validate, step6_export,
)
from backend.app.database.pipeline.common import StepLog
from backend.app.database.pipeline.config import REPORT_FILE, PipelineParams


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--classes", type=int, default=PipelineParams.n_classes)
    parser.add_argument("--slots", type=int, default=PipelineParams.n_slots)
    parser.add_argument("--no-download", action="store_true")
    args = parser.parse_args()
    params = PipelineParams(n_classes=args.classes, n_slots=args.slots)

    logs: list[StepLog] = []

    def step(title: str) -> StepLog:
        print(f"\n== {title}")
        logs.append(StepLog(title))
        return logs[-1]

    step1_acquire.run(step("Step 1 - Acquire raw data"), download=not args.no_download)
    extracted = step2_extract.run(step("Step 2 - Extract XML to tables"))
    cleaned = step3_clean.run(step("Step 3 - Clean"), extracted)
    data = step4_transform.run(step("Step 4 - Transform to a solvable subproblem"), cleaned, params)
    checks = step5_validate.run(step("Step 5 - Validate"), data)
    step6_export.run(step("Step 6 - Export"), data)
    step6_export.write_report(logs, {"courses": len(data["courses"]), "slots": len(data["time_slots"]), **checks})
    print(f"\nReport: {REPORT_FILE}")


if __name__ == "__main__":
    main()
