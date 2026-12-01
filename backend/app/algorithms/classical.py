"""Compatibility shim: existing imports from classical.py keep working.

The implementations now live in brute_force.py and backtracking.py.
"""
from backend.app.algorithms.backtracking import backtracking
from backend.app.algorithms.bruteforce import brute_force, marked_states
from backend.app.engine.allocate import allocate_rooms, is_valid_bitstring

__all__ = ["backtracking", "brute_force", "marked_states", "is_valid_bitstring", "allocate_rooms"]