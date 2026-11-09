"""P019 T005 -- Compatibility classification.

Classifies one compared case into exactly one frozen class:
``COMPATIBLE`` / ``MIGRATION_REQUIRED`` / ``INCOMPATIBLE`` /
``UNVERIFIABLE``. Fail-closed: unknown input is never compatible.
See ``classifier.py``.
"""

from __future__ import annotations

from .classifier import (
    CLASSIFICATIONS,
    classify_case,
    classify_traces,
    confusion_matrix,
    summarise_results,
)

__all__ = [
    "CLASSIFICATIONS",
    "classify_case",
    "classify_traces",
    "confusion_matrix",
    "summarise_results",
]
