# P019 T004 — Restricted Graph / Checkpoint Resume Engine

> Contract: `resumematrix/v1` 1.0.0 · Status: T004 implementation
> (S1 core engine; not a final-review verdict)

## What this is

`src/resumematrix/engine/` is the reusable production resume engine
that replaces the S0 minimal engine (`src/resume_engine_s0/`, kept
untouched for the S0 regression). It resumes one synthetic checkpoint
under a NEW graph / state schema / tool contract and returns a
deterministic, replayable trace.

## Modules

| Module | Responsibility |
|---|---|
| `engine.py` | `ResumeEngine` + drop-in `resume_new(checkpoint, graph, state_schema, tool_contracts, node_tool_ops, recorded_calls=None)`; resume-start rule, protected-state check, recorded-call re-validation, graph walk, terminal state |
| `validation.py` | Frozen-whitelist validation: 6 node kinds, 6 pause positions, 7 state types, bounds (64 nodes / 128 edges / 32 reads-writes), `build_whitelist()` |
| `values.py` | Deterministic frozen-subset schema checking for state values and tool parameters |
| `mock_tools.py` | `MockToolRegistry`: tools served only from the frozen `mock_result`, keyed by stable `operation_id`; every call recorded (`seq`, node, tool name, operation_id, parameters, mock status/payload, writes) |

## Rules the engine enforces

- **No arbitrary code.** Only the frozen restricted DSL is interpreted.
  Any node carrying a code-like field (`code`, `expression`, `script`,
  `eval`, `function`, …) or any field outside the frozen node field
  set is rejected before execution → trace status `unverifiable`.
- **No node may explicitly return `UNVERIFIABLE`.** `UNVERIFIABLE` is
  a trace-level, fail-closed verdict the *engine* reports when a
  required contract is missing or an unsupported construct is met.
  A node declaring `returns` / `outcome` / `result` (above all with
  value `"UNVERIFIABLE"`) is rejected as `unverifiable`; the node
  never gets to "return" anything.
- **Fail-closed.** Protected-state loss, type violations, unresolvable
  tool identity, invalid pending/recorded tool calls and missing
  resume nodes *block* with a reason + `first_fork`; nothing is guessed.
- **Deterministic.** No time, randomness, UUIDs or machine paths.
  `canonical_trace_bytes(trace)` / `canonical_trace_sha256(trace)`
  give the replay hash (100 identical runs asserted in tests).
- **Mock tools only.** Tool identity is `operation_id`; a renamed tool
  is recorded in `tool_name_mismatches`, never blocked for the name
  alone and never matched by string similarity.

## Trace fields (superset of the S0 trace)

S0 fields (`checkpoint_id`, `version`, `status`, `events`, `node_path`,
`terminal_state`, `blocked_reason`, `first_fork`, `state_loss_paths`,
`type_violations`, `tool_name_mismatches`) plus T004 fields:
`paused_node_id`, `pause_position`, `resume_start_node`,
`protected_state_keys`, `whitelist`, `mock_tool_calls`, `step_count`.

Event order per node: `node_enter` → `state_read` → `tool_intent`
(tool nodes only, before the tool's `state_write`) → `state_write` →
`terminal`. This is the causal order the Oracle and the S0 engine use
(S0 report, honest note 3: `tool_intent` precedes the tool's
`state_write`, which *is* the mock result).

## S0 equivalence

`tests/engine/test_engine.py::test_all_168_cases_match_s0_engine`
runs the new engine and the S0 minimal engine on all 168 S0 cases
(144 mutations + 24 controls) with identical inputs and asserts
equality on every S0 trace field. The new engine is a separate
implementation (it never imports `oracle/` or `resume_engine_s0/`);
equivalence is a tested property, not shared code.

## Known limits (see also `evidence/handoffs/T004/KNOWN_LIMITATIONS.md`)

- G02's `false` branch has no golden checkpoint (S0 honest note 1);
  it is covered only by a synthetic `approved=False` test here.
- The engine does not classify cases (T005) and does not build
  migration witnesses (T006); a blocked trace is not a classification.
- `mock_result.status == "error"` is recorded in the call log but the
  payload is still written, matching S0 behaviour; error-status
  semantics are not yet modelled.
- Validation of `reads`/`writes` membership in the state schema is
  deliberately left to the walk (→ `blocked`), not a hard
  `unverifiable`, so M02/M03 mutation graphs keep their S0 status.
  Likewise, graph-shape notes (start count, entry node, edges) are
  reported by `validate_graph()` but are not resume-hard: M02
  deleting an already-completed `start` node leaves zero starts and
  S0 still resumes it; only the codes in
  `RESUME_HARD_PROBLEM_CODES` make a resume `unverifiable`.
- Windows not tested; Python 3.12.3 / pytest 9.2.0 on the cloud VM only.
