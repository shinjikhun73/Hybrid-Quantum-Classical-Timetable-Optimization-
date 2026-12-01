from __future__ import annotations

from math import ceil, log2
from typing import Sequence

from backend.app.schemas.scheduling import ProblemConfiguration

# Bitstring convention (share with the quantum oracle):
# A pair's value is the slot's INDEX in configuration.time_slots (not its id).
# "'00','10','01','11'" -> C1=slot 0, C2=slot 2, C3=slot 1, C4=slot 3.

def bits_per_course(num_slots: int) -> int:
    return max(1, ceil(log2(num_slots)))


def encode(configuration: ProblemConfiguration, slot_ids: Sequence[str]) -> str:
    # One slot id per course -> bitstring.
    width = bits_per_course(len(configuration.time_slots))
    index = {slot.id: i for i, slot in enumerate(configuration.time_slots)}
    return "".join(format(index[slot_id], f"0{width}b") for slot_id in slot_ids)


def decode(configuration: ProblemConfiguration, bitstring: str) -> list[str] | None:
    # Bitstring -> one slot id per course or None if past the last slot.
    
    width = bits_per_course(len(configuration.time_slots))
    expected = width * len(configuration.courses)
    if len(bitstring) != expected or set(bitstring) - {"0", "1"}:
        raise ValueError(f"Expected {expected} bits, got {bitstring!r}")
    slots = configuration.time_slots
    result: list[str] = []
    for i in range(len(configuration.courses)):
        value = int(bitstring[i * width:(i + 1) * width], 2)
        if value >= len(slots):
            return None
        result.append(slots[value].id)
    return result