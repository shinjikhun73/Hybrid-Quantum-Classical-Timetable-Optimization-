"""Size limits for the solvers, checked before any work starts (the API turns them into HTTP 422)."""
from __future__ import annotations

from backend.app.schemas.scheduling import ProblemConfiguration

CLASSICAL_LIMIT = 1 << 20  # 1,048,576 timetables


class SearchSpaceTooLarge(ValueError):
    """The problem is too large for the exhaustive classical solvers."""


def scientific(value: int) -> str:
    """1_099_511_627_776 -> '1.1e12' (short, like the message in CLAUDE.md)."""
    exponent = len(str(value)) - 1
    mantissa = value / 10 ** exponent
    if round(mantissa, 1) >= 10:  # e.g. 9.97e5 rounds to 10.0
        mantissa, exponent = mantissa / 10, exponent + 1
    return f"{mantissa:.1f}e{exponent}"


def check_classical_search_space(configuration: ProblemConfiguration) -> int:
    """Return slots^courses, or raise SearchSpaceTooLarge above 2^20."""
    courses, slots = len(configuration.courses), len(configuration.time_slots)
    space = slots ** courses
    if space > CLASSICAL_LIMIT:
        raise SearchSpaceTooLarge(
            f"Search space {slots}^{courses} = {scientific(space)} exceeds the classical limit 2^20 "
            f"({CLASSICAL_LIMIT:,}). Reduce courses or slots.")
    return space
