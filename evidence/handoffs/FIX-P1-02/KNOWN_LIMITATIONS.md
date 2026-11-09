# FIX-P1-02 — known limitations

- The fix raises `ValueError` from `build_recorded_calls`. Any future
  caller that feeds it a checkpoint whose completed tool call is
  legitimately underivable (there is no such caller today — all 168
  frozen cases pass, and the full suite is green) would need to handle
  the exception instead of receiving an empty recorded-calls list.
  Callers in `run_matrix_data` and the verify commands use only
  frozen cases, so a raise there means corrupt input, which is the
  intended fail-closed behaviour.
- The guard is `None`-based, matching the existing derivation rule:
  a `lookup_key` present but empty-string, or a `lookup_result.item`
  present but empty-string, still derives (it is not `None`). No
  frozen case has an empty value; empty-string handling is out of
  scope for P1-02.
- The `pending_action` path in `build_recorded_calls` is untouched:
  pending calls carry their own explicit parameters and were not part
  of P1-02. A pending call with missing/empty parameters is a
  separate surface (already blocked downstream by the engine's
  pending-parameter validation, per T013 probe P-G).
- Regression tests cover the lookup double-missing repro, both
  single-missing cases, `lookup_result` without `item`, the enrich
  double-missing case, and loud failure of `run_matrix_data`. They do
  not cover a checkpoint whose `completed_path` lists a tool node
  twice (deduplicated by `seen` before derivation) — that path is
  unchanged by this fix.
- P1-01 and P1-03 are NOT touched here; P2 items are NOT fixed here.
  This session touched only P1-02 (plus its regression tests and this
  handoff package).
