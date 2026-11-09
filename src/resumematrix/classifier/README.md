# P019 T005 — `src/resumematrix/classifier/`

Compatibility classification. Input: a `PathDiff` from
`resumematrix.compare`. Output: exactly one frozen class —
`COMPATIBLE`, `MIGRATION_REQUIRED`, `INCOMPATIBLE`, `UNVERIFIABLE`
(`contracts/COMPATIBILITY_ENUMS.json`).

## Entry points

```python
from resumematrix.classifier import classify_case, classify_traces

result = classify_case(diff, witness=case.get("migration_witness"),
                       witnessed_diff=witnessed_diff)
diff, result, witnessed_diff = classify_traces(
    reference, actual, protected_state_paths=[...],
    witness=case.get("migration_witness"),
    witnessed_trace=witnessed_trace_after_witness)
```

## Rules (in order, fail-closed)

1. Missing/malformed diff, `unverifiable` diff, or a reference
   trace that is not `ok` → **UNVERIFIABLE**.
2. Raw run **blocked**: no witness → **INCOMPATIBLE**; witness but
   no verified witnessed diff → **UNVERIFIABLE** (an unverified
   migration claim is never trusted); witnessed run semantically
   equal with no protected loss / wrong node / routing errors →
   **MIGRATION_REQUIRED**; otherwise **INCOMPATIBLE**.
3. Raw run `ok` but silent protected-state loss, wrong recovery
   node, or tool routing error → **INCOMPATIBLE**.
4. Raw run `ok` and exactly equal → **COMPATIBLE** (even with a
   witness: the change does not touch the resume path).
5. Raw run `ok`, exact diffs but semantically equal: with a
   witness → **MIGRATION_REQUIRED**; without one, name-only
   differences whose identity is preserved (`semantic_key` /
   `operation_id`) → **COMPATIBLE**; otherwise **INCOMPATIBLE**.
6. Anything else → **INCOMPATIBLE**.

Unknown input is never classified COMPATIBLE.

## Aggregation

- `confusion_matrix(pairs)` — 4×4 matrix (rows expected, columns
  actual), match/mismatch, false-block count. Unknown labels count
  under `UNKNOWN`, never as compatible.
- `summarise_results(rows)` — per-case rows → label agreement,
  silent-state-loss cases, wrong-recovery-node cases (among
  non-blocked classifications, S0 definition), tool mis-routing
  cases, false blocks, confusion matrix.

## Independence

Depends only on `resumematrix.compare` (same T005 package).
Never imports `oracle/`, the production engine, the S0 engine or
the CLI. Witness *application* and re-running belong to T006; T005
only compares the witnessed trace it is given.
