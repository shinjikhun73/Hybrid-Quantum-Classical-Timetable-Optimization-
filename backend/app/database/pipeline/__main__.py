"""Run the whole UniTime data pipeline, step by step.

    python -m backend.app.database.pipeline                 # both published instances: 8x4 (16 qubits) and 4x4 (8 qubits)
    python -m backend.app.database.pipeline --classes 6     # one custom instance (6 classes x 4 slots)
    python -m backend.app.database.pipeline --no-download   # fail instead of downloading missing raw files

Steps and where their output goes (under backend/app/database/data/unitime/):
  1 acquire    raw/                    original zips, checksum-verified
  2 extract    interim/01_extracted/   XML flattened to CSV tables, unchanged
  3 clean      interim/02_cleaned/     CSV tables after cleaning rules C1-C11
  4 transform  (in memory)             most connected real subproblem in the project schema
  5 validate   (in memory)             checks V1-V6 (stops on failure) and V7 constraint binding
  6 export     processed/unitime_<classes>x<slots>.json and reports/pipeline_report_<classes>x<slots>.md
"""
from __future__ import annotations

import argparse

from backend.app.database.pipeline import (
    step1_acquire, step2_extract, step3_clean, step4_transform, step5_validate, step6_export,
)
from backend.app.database.pipeline.common import StepLog
from backend.app.database.pipeline.config import INSTANCES, PipelineParams


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--classes", type=int, help="build one custom instance with this many classes")
    parser.add_argument("--slots", type=int, default=4)
    parser.add_argument("--no-download", action="store_true")
    args = parser.parse_args()
    instances = [PipelineParams(args.classes, args.slots)] if args.classes else list(INSTANCES)

    shared: list[StepLog] = []

    def step(logs: list[StepLog], title: str) -> StepLog:
        print(f"\n== {title}")
        logs.append(StepLog(title))
        return logs[-1]

    step1_acquire.run(step(shared, "Step 1 - Acquire raw data"), download=not args.no_download)
    extracted = step2_extract.run(step(shared, "Step 2 - Extract XML to tables"))
    cleaned = step3_clean.run(step(shared, "Step 3 - Clean"), extracted)
    for params in instances:
        print(f"\n######## instance {params.name}")
        logs = list(shared)
        data = step4_transform.run(step(logs, "Step 4 - Transform to a solvable subproblem"), cleaned, params)
        checks = step5_validate.run(step(logs, "Step 5 - Validate"), data)
        step6_export.run(step(logs, "Step 6 - Export"), data, params)
        step6_export.write_report(logs, {"courses": len(data["courses"]), "slots": len(data["time_slots"]), **checks},
                                  params)
        print(f"\nReport: {params.report_file}")


if __name__ == "__main__":
    main()
