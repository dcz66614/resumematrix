# FIX-P1-02 — evidence note

## Defect (T013 P1-02, coordinator-reproduced)

`src/resumematrix/cli/__init__.py:429` `_tool_params_for` derives a
completed tool call's single parameter from `state["lookup_key"]`,
falling back to `state["lookup_result"].item`. When BOTH are missing
it returns `{"key": None}` (lookup) / `{"item": None}` (enrich), and
`build_recorded_calls` (`:461`) hit this branch:

```python
if params is None or params.get("key") is None and params.get("item") is None:
    continue
```

— silently dropping the completed call and returning `[]`.

Coordinator repro (before fix, exit 0, no error; log
`TEST_LOGS/repro-before-fix.log`, run against a pristine worktree at
`b56d37d`):

```
baseline recorded: [{'node_id': 'tool.lookup', ... 'parameters': {'key': 'synthetic-item-03'}}]
double-missing recorded: []
RESULT: silent []
run_matrix_data on double-missing: completed silently
```

Impact: M05/M06 re-verification of that history call is skipped
wholesale; the run proceeds as if there had been no completed call.
Frozen 168 cases are unaffected (`lookup_key` is always present).

## Fix (Scheme A — fail-closed ValueError)

The `continue` becomes a `raise ValueError` naming the completed
node and the checkpoint id (see SUMMARY.md for the choice of Scheme A
over Scheme B). After fix (log `TEST_LOGS/repro-after-fix.log`):

```
RESULT: ValueError raised: build_recorded_calls: cannot derive parameters
for completed 'tool.lookup' in checkpoint 'CP-G01-P03': both
state['lookup_key'] and state['lookup_result'].item are missing
run_matrix_data on double-missing: ValueError: (same)
```

Single-missing inputs are unchanged: deleting only `lookup_key` or
only `lookup_result` still records the call with
`{'key': 'synthetic-item-03'}` (both before and after the fix).

## Scope check

- `grep build_recorded_calls` callers: `run_matrix_data`,
  `tests/s0`, `tests/engine`, `tests/compare`, `tests/classifier`,
  `tests/witness`, `tests/regression`, `tests/security` conftests —
  all feed it frozen or synthetic checkpoints with a derivable basis;
  full suite 374 passed confirms none of them relied on the silent
  drop.
- `_tool_params_for` is only called from `build_recorded_calls`;
  no other caller is affected.
- The `pending_action` path in `build_recorded_calls` is untouched:
  it carries its own explicit parameters and is not part of P1-02.
