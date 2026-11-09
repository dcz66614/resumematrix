"""P019 T005 -- Old/new resume-path comparison.

Compares an Oracle old-version expected trace with a new-engine
actual trace: pause/resume start, node routing, pending/dispatched
tools, protected state and terminal state. See ``compare.py``.
"""

from __future__ import annotations

from .compare import (
    PathDiff,
    compare_traces,
    event_signature,
    semantic_signature,
    values_equal,
    witness_key_map,
)

__all__ = [
    "PathDiff",
    "compare_traces",
    "event_signature",
    "semantic_signature",
    "values_equal",
    "witness_key_map",
]
