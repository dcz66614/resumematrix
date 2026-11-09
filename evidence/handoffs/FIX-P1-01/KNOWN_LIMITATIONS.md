# FIX-P1-01 — known limitations

- The new guards validate references against the OLD contracts only.
  They do not validate the NEW values (e.g. M01 `new_node_id`
  colliding with an existing node id, M03 `new_state_key` colliding
  with an existing key, M06 `added_parameter` colliding with an
  existing parameter). A collision would still be applied silently.
  None of the frozen cases collide; this is out of scope for P1-01.
- M02 validates only `target_node`. A `replacement_node` id that
  collides with an existing node id is not checked (same as above).
- The fix raises `ValueError` from `build_new_contracts`. Any future
  caller that feeds it a case whose references are legitimately
  absent (there is no such caller today — all 168 frozen cases pass)
  would need to handle the exception instead of receiving
  silently-unchanged contracts. Callers in `run_matrix_data` and the
  verify commands use only frozen cases.
- Regression tests cover one dangling reference per code (M01–M06)
  plus the two extra M06 parameter surfaces (removed / renamed).
  They do not cover dangling `None` references separately from
  nonexistent-string references; `None` falls through the same
  `not in` checks (verified by code inspection, not by a test).
- P1-02 and P1-03 are NOT fixed here; P2 items are NOT fixed here.
  This session touched only P1-01.
- Acceptance was re-run after the parallel FIX-P1-03 session
  committed (HEAD moved 0572002 -> c3626a6) so the final numbers in
  TEST_LOGS reflect this fix on top of the P1-03 fix. The pristine
  worktree logs (`*-pristine.log`, base 0572002 + this fix only)
  show the same Python results; its verify-release UI steps fail
  only because a fresh worktree has no installed `node_modules`
  (`vitest`/`tsc` not found, exit 127) — an environment artifact,
  not a code failure. The main-tree verify-release (with
  `node_modules` installed) passes all steps.
