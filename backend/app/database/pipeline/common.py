"""Helpers shared by the pipeline steps: CSV tables, the step log and meeting-time maths."""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from backend.app.database.pipeline.config import DAY_NAMES, MINUTES_PER_SLOT

Row = dict[str, str]
Tables = dict[str, list[Row]]


# ---------------------------------------------------------------- CSV tables

def write_tables(tables: Tables, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        columns = list(rows[0]) if rows else []
        with open(folder / f"{name}.csv", "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def read_tables(folder: Path) -> Tables:
    if not folder.exists():
        raise FileNotFoundError(f"{folder} does not exist; run the earlier pipeline steps first.")
    tables: Tables = {}
    for path in sorted(folder.glob("*.csv")):
        with open(path, newline="", encoding="utf-8") as handle:
            tables[path.stem] = list(csv.DictReader(handle))
    return tables


# ---------------------------------------------------------------- step log (feeds the report)

@dataclass
class StepLog:
    title: str
    lines: list[str] = field(default_factory=list)
    rules: list[tuple[str, str, int]] = field(default_factory=list)  # (rule, table, rows affected)
    warnings: list[str] = field(default_factory=list)
    tables: list[tuple[str, list[str], list[list]]] = field(default_factory=list)  # (title, header, rows)

    def note(self, text: str) -> None:
        self.lines.append(text)
        print(f"  {text}")

    def rule(self, rule: str, table: str, affected: int) -> None:
        self.rules.append((rule, table, affected))
        print(f"  [{affected:>5}] {table}: {rule}")

    def table(self, title: str, header: list[str], rows: list[list]) -> None:
        self.tables.append((title, header, rows))
        print(f"  {title}")
        for row in rows:
            print("    " + " | ".join(str(cell) for cell in row))

    def warn(self, text: str) -> None:
        self.warnings.append(text)
        print(f"  WARNING: {text}")


# ---------------------------------------------------------------- meeting times

@dataclass(frozen=True, order=True)
class Meeting:
    """One UniTime time option: weekdays (7-bit mask), start slot, length in 5-minute slots, weeks (date bitmask)."""
    days: str
    start: int
    length: int
    dates: str = ""

    @property
    def end(self) -> int:
        return self.start + self.length

    def overlaps(self, other: "Meeting") -> bool:
        """Same rule as the UniTime solver: a shared weekday, a shared week and intersecting slots."""
        same_day = any(a == b == "1" for a, b in zip(self.days, other.days))
        same_week = not self.dates or not other.dates or any(a == b == "1" for a, b in zip(self.dates, other.dates))
        return same_day and same_week and self.start < other.end and other.start < self.end

    def pattern(self) -> tuple[str, int, int]:
        """The weekly pattern without the weeks, used to match time options to timetable slots."""
        return (self.days, self.start, self.length)


def hhmm(slot: int) -> str:
    minutes = slot * MINUTES_PER_SLOT
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def day_names(days: str, short: bool = False) -> str:
    names = [name[:3] if short else name for name, bit in zip(DAY_NAMES, days) if bit == "1"]
    return "+".join(names)
