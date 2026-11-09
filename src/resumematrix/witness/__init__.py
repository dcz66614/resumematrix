"""P019 T006 -- Minimal migration witness generator.

Generates the smallest (single-operation) migration witness for a
case whose raw new-engine resume does not reproduce the Oracle
old-version expected path, and verifies it on temporary synthetic
copies by re-running the engine. See ``witness.py``.
"""

from __future__ import annotations

from .witness import (
    OPERATIONS,
    apply_witness,
    build_minimal_witness,
    build_minimal_witness_detailed,
    check_minimal,
    verify_witness,
    witness_for_case,
)

__all__ = [
    "OPERATIONS",
    "apply_witness",
    "build_minimal_witness",
    "build_minimal_witness_detailed",
    "check_minimal",
    "verify_witness",
    "witness_for_case",
]
