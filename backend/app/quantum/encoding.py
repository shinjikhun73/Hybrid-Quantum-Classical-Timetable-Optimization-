from __future__ import annotations

from collections.abc import Sequence


def encode_schedule(schedule: Sequence[int], bits_per_slot: int = 2) -> str:
    """Encode slot indexes using a fixed-width, course-order bitstring."""
    if bits_per_slot < 1:
        raise ValueError("bits_per_slot must be at least 1")
    limit = 1 << bits_per_slot
    if any(not isinstance(slot, int) or slot < 0 or slot >= limit for slot in schedule):
        raise ValueError(f"Every slot index must be between 0 and {limit - 1}")
    return "".join(format(slot, f"0{bits_per_slot}b") for slot in schedule)


def decode_schedule(binary: str, bits_per_slot: int = 2) -> list[int]:
    """Decode a course-order bitstring into slot indexes."""
    if bits_per_slot < 1:
        raise ValueError("bits_per_slot must be at least 1")
    if len(binary) % bits_per_slot != 0 or set(binary) - {"0", "1"}:
        raise ValueError("Binary input must contain whole, fixed-width binary slot indexes")
    return [
        int(binary[index:index + bits_per_slot], 2)
        for index in range(0, len(binary), bits_per_slot)
    ]


def encode_to_integer(schedule: Sequence[int], bits_per_slot: int = 2) -> int:
    """Convert the encoded schedule to its computational-basis integer."""
    binary = encode_schedule(schedule, bits_per_slot)
    return int(binary, 2) if binary else 0


def decode_from_integer(state: int, num_courses: int, bits_per_slot: int = 2) -> list[int]:
    """Decode a computational-basis integer into slot indexes."""
    if num_courses < 1:
        raise ValueError("num_courses must be at least 1")
    if bits_per_slot < 1:
        raise ValueError("bits_per_slot must be at least 1")
    if state < 0 or state >= 1 << (num_courses * bits_per_slot):
        raise ValueError("state does not fit the requested schedule encoding")
    binary = format(state, f"0{num_courses * bits_per_slot}b")
    return decode_schedule(binary, bits_per_slot)
