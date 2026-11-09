# P019 T005 — `src/resumematrix/compare/`

Old/new resume-path comparison. Input: two trace dicts (Oracle
old-version expected trace, T004 new-engine actual trace). Output:
one JSON-serialisable `PathDiff` dict per case.

## Entry point

```python
from resumematrix.compare import compare_traces

diff = compare_traces(reference_oracle_trace, actual_engine_trace,
                      protected_state_paths=["$.state.request_id"],
                      witness=case.get("migration_witness"))
```

## What is compared (not a JSON Schema Diff)

- **Resume start / pause position** — first node entered on each
  side, by `semantic_key`; a different first semantic node is
  `wrong_recovery_node` and `first_fork` is the first diverging
  position.
- **Node routing** — full `node_path` (exact ids) and the per-node
  event sequence (exact and semantic).
- **Pending / dispatched tools** — every `tool_intent`'s
  `operation_id` and parameters, in order; `tool_routing_errors`
  counts operation-id mismatches and unmapped parameter changes.
  Tool *name* alone is never a difference (identity is
  `operation_id`).
- **Protected state** — caller-supplied `$.state.<key>` paths must
  survive into the actual terminal state with an equal value; a
  loss while the actual trace reports `ok` is `silent_state_loss`.
- **Terminal state** — full key set + value comparison.

## Identity / normalisation

- Node identity is `semantic_key`; tool identity is `operation_id`.
- A state/parameter key rename only counts as semantic when an
  explicit witness mapping (`map_state_key` /
  `map_tool_parameter`, new name in `to_path`, old name in
  `from_path`) maps it back. Unmapped renames are real differences.
- `values_equal` is strict: bools only equal bools, numbers compare
  numerically (`4 == 4.0`), dicts/lists recurse.

## Fail-closed

Malformed input, a non-`ok` reference trace, or an `unverifiable`
status on either side yields `unverifiable=True` and
`semantic_equal=False`. The classifier must never turn such a diff
into COMPATIBLE.

## Independence

Stdlib only. This package never imports `oracle/`, the production
engine, the S0 engine or the CLI.
