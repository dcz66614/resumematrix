"""P019 T004 -- Restricted Graph / Checkpoint resume engine.

Reusable production engine for resumematrix/v1. It resumes a synthetic
checkpoint under a NEW graph / state schema / tool contract and returns
a deterministic, replayable trace.

Design rules (frozen contracts, see ``contracts/GRAPH_CONTRACT.md``):

* **No arbitrary code.** The engine only interprets the frozen
  restricted DSL: six node kinds, explicit ``next`` / ``branches``
  edges, declared state reads/writes, and Mock Tool calls. It never
  uses ``eval`` / ``exec`` / ``__import__`` / dynamic attribute access
  on input data. Any node carrying a code-like field (``code``,
  ``expression``, ``script``, ``eval``, ``function``, ``command``,
  ...) or any field outside the frozen node field set is rejected
  before execution with status ``unverifiable``.
* **No node may explicitly return ``UNVERIFIABLE``.** ``UNVERIFIABLE``
  is a trace-level, fail-closed outcome the *engine* reports when a
  required contract is missing or an unsupported construct is met
  (``COMPATIBILITY_ENUMS.json``: ``default_for_unknown``). A node
  itself has no outcome channel for it: a node declaring
  ``returns`` / ``outcome`` / ``result`` equal to ``"UNVERIFIABLE"``
  (or any such field at all) is rejected as unverifiable. Nodes can
  only do what the DSL allows; the engine decides the trace status.
* **Fail-closed.** Protected-state loss, type violations, unresolvable
  tool identity, invalid pending/recorded tool calls and missing
  resume nodes *block* the resume with a checkable reason and the
  earliest fork point, instead of guessing a continuation.
* **Deterministic.** No wall-clock time, no randomness, no machine
  paths, no UUIDs. The same inputs always produce the same trace
  bytes; see :func:`canonical_trace_bytes`.
* **Mock tools only.** Tool calls are served from the frozen Tool
  Contract ``mock_result`` payload. Every call is recorded in
  ``trace["mock_tool_calls"]`` (sequence, node, operation_id,
  parameters, mock status/payload, writes) so a trace is auditable
  without re-running anything.
* **Independent of the Oracle.** This package never imports
  ``oracle/`` or ``src/resume_engine_s0/``. It is a separate
  implementation of the same frozen semantics; ``tests/engine/``
  cross-checks it against both on all 168 S0 cases.

Trace shape (superset of the S0 minimal engine trace, so T005 can
consume it directly)::

    checkpoint_id, version, status, events, node_path, terminal_state,
    blocked_reason, first_fork, state_loss_paths, type_violations,
    tool_name_mismatches,
    paused_node_id, pause_position, resume_start_node,
    protected_state_keys, whitelist, mock_tool_calls, step_count

``status`` is one of ``ok`` / ``blocked`` / ``unverifiable``.
"""

from __future__ import annotations

from .engine import ResumeEngine, canonical_trace_bytes, resume_new
from .mock_tools import MockToolCall, MockToolRegistry
from .validation import (
    ALLOWED_NODE_KINDS,
    ALLOWED_PAUSE_POSITIONS,
    ALLOWED_STATE_TYPES,
    MAX_STEPS,
    RESUME_HARD_PROBLEM_CODES,
    ValidationProblem,
    ValidationReport,
    build_whitelist,
    resume_hard_problems,
    validate_checkpoint,
    validate_graph,
    validate_state_schema,
    validate_tool_contracts,
)

__all__ = [
    "ALLOWED_NODE_KINDS",
    "ALLOWED_PAUSE_POSITIONS",
    "ALLOWED_STATE_TYPES",
    "MAX_STEPS",
    "MockToolCall",
    "MockToolRegistry",
    "RESUME_HARD_PROBLEM_CODES",
    "ResumeEngine",
    "ValidationProblem",
    "ValidationReport",
    "build_whitelist",
    "canonical_trace_bytes",
    "resume_hard_problems",
    "resume_new",
    "validate_checkpoint",
    "validate_graph",
    "validate_state_schema",
    "validate_tool_contracts",
]
