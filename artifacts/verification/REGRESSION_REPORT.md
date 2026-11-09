# P019 ResumeMatrix — Regression Report (T011)

Date: 2026-11-08 (UTC). Run from the repository root unless noted.
Seed: `P019-RESUMEMATRIX-S0-2026-01` · Contract: `resumematrix/v1`.
`USER_VALUE_NOT_MEASURED` — this report is a technical regression
verdict only, not product acceptance and not a user-value claim.

## Verdict: PASS

All S0 gates still hold in the integrated S1–S3 build, all 168
golden cases still match, unknown constructs fail closed, and the
full test suites pass.

## 1. Full regression matrix (168 cases)

Command: `.venv/bin/python -m resumematrix.cli verify-s0`
(exit 0; also re-run inside `verify-release` and by
`tests/regression/test_regression_matrix.py`).

| Gate | Result | Required | Pass |
|---|---|---|---|---|
| Label agreement with frozen goldens | 168/168 (mismatch 0) | 168/168 | PASS |
| Known-incompatible detection | 48/48 | 100% (48/48) | PASS |
| Silent state loss | 0 (of 168) | 0 | PASS |
| Wrong recovery node | 0 (of 168) | 0 | PASS |
| False block (expected COMPATIBLE) | 0/72 (0.00%) | ≤5% (≤3 of 72) | PASS |
| Migration witnesses validated | 48/48 | 48 | PASS |
| 100-run repeat hash | 100 runs, identical=True | identical SHA-256 | PASS |

Classification counts: COMPATIBLE 72, MIGRATION_REQUIRED 48,
INCOMPATIBLE 48, UNVERIFIABLE 0. Confusion matrix is diagonal
(72 / 48 / 48 on the diagonal, 0 off-diagonal, 0 unknown labels).

Per mutation class (frozen 8/8/8 each): M01_NODE_RENAME,
M02_NODE_DELETE, M03_STATE_KEY_RENAME, M04_FIELD_TYPE_NARROWING,
M05_TOOL_NAME_CHANGE, M06_PENDING_TOOL_PARAM_CHANGE — all 8
COMPATIBLE / 8 MIGRATION_REQUIRED / 8 INCOMPATIBLE. All 24 control
cases COMPATIBLE.

## 2. Canonical hashes (unchanged from S0)

- `compatibility_matrix_sha256`:
  `8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75`
- `oracle_comparison_sha256`:
  `e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4`
- `migration_witnesses_sha256`:
  `37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91`

## 3. New regression suite: `tests/regression/` (41 tests)

| File | Tests | What it covers |
|---|---|---|
| `test_regression_matrix.py` | 6 | Full 168 matrix, S0 gates, diagonal confusion matrix, frozen hashes, per-class 8/8/8, G02 false-branch Oracle/engine agreement (synthetic) |
| `test_unknown_constructs.py` | 11 | Unknown node kind, unknown graph, unknown mutation code, unknown witness op, unknown pause/contract/pending values, malformed traces, unknown recorded tool call, protected-key schema removal |
| `test_boundaries.py` | 8 | Node count 64/65, state keys 128/129, completed_path 64/65, tool parameters 64/65, all six pause positions, empty completed_path, empty state, first/last-node pauses |
| `test_state_protection.py` | 4 | Tampered protected value, dropped protected key, witness preserves protected value, witness does not mutate originals |
| `test_regression_determinism.py` | 5 | 100-run repeat, two-run byte identity, report render determinism, canonical-hash rejection of timestamps/UUIDs/paths/non-finite floats |
| `test_offline.py` | 3 | Offline scan finds nothing, Vite binds loopback, UI fetches relative only |
| `test_verify_release.py` | 4 | Gate step success/failure/missing binary, hash check pass/fail, summary rendering, subcommand registration |

Run: `.venv/bin/python -m pytest -q tests/regression/` → **41 passed**.

## 4. Unknown constructs: fail-closed (all verified by test)

- Unknown node kind (`quantum`) → graph validation hard problem
  `unsupported_node_kind`; resume status `unverifiable`.
- Unknown graph shape (empty nodes) → `unverifiable`.
- Unknown mutation code (`M99`, `M07`, `""`, `m01`, `M01 `) →
  `ValueError` from `build_new_contracts`. **This was a real
  fail-open gap found by T011**: the builder previously fell
  through silently and only bumped the version stamp, so a mistyped
  code would have been scored COMPATIBLE. Fixed in
  `src/resumematrix/cli/__init__.py` (explicit `CTRL` branch +
  `else: raise ValueError`); known codes `CTRL, M01–M06` unaffected.
- Unknown witness operation (`teleport`) → error string
  `unknown witness operation ...`; caller objects untouched.
- Unknown `paused_at` / `contract_version` → checkpoint validation
  fails; unknown `paused_node_id` → resume `blocked`; unknown
  pending kind → `bad_pending_kind`, resume not `ok`.
- Empty / malformed comparison diff → `UNVERIFIABLE`; actual trace
  with unknown status (`bogus`) → `UNVERIFIABLE`.
- Unknown recorded tool call (bad `operation_id` or bad parameters)
  → resume `blocked` with the offending operation named.
- Protected state key removed from the new schema → resume
  `blocked`, `state_loss_paths == ["$.state.request_id"]`.

## 5. State protection

- Tampering a protected value (`request_id`) in an otherwise-ok
  trace classifies `INCOMPATIBLE` with a `SILENT protected-state
  loss` difference; dropping the key also never classifies
  `COMPATIBLE`.
- An M03 `map_state_key` witness carries the protected value to the
  new key unchanged; the witnessed resume stays `ok`.
- Applying a witness to copies leaves the original checkpoint /
  graph / schema / tools / recorded calls byte-identical.

## 6. Boundaries (verified both sides of each limit)

Limits from `resumematrix.engine.validation`: MAX_NODES 64,
MAX_STATE_KEYS 128, MAX_TOOL_PARAMETERS 64, completed_path ≤ 64.
At the limit the input is accepted; one over it is rejected
(`too_many_nodes`, `too_many_state_keys`, `bad_completed_path`,
`too_many_tool_parameters`; over-limit resume is blocked /
unverifiable, never `ok`). All six pause positions resume `ok`
under unchanged contracts; empty `completed_path` resumes from the
entry node to `terminal`; empty state is not resumable.

## 7. Full acceptance commands (all run by T011, exit codes real)

| Command | Result |
|---|---|
| `.venv/bin/python -m pytest -q` | 325 passed in 70.75s, exit 0 |
| `.venv/bin/python -m resumematrix.cli verify-release` | PASS, exit 0, 119s (pytest 78.9s, verify-s0 14.5s, ui-tests 14.9s, ui-build 10.2s, hash-check PASS) |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS 168/168, 48/48, 0, 0, 0/72, 100 identical, exit 0 |
| `.venv/bin/python -m resumematrix.cli repeat-s0 --runs 100` | 100 runs, all_identical=True, three hashes as §2, exit 0 |
| `npm run test` (cwd `ui/`) | 55 passed (55), exit 0 |
| `npm run build` (cwd `ui/`) | built in 3.45s, exit 0 |

`verify-release` is new in T011 (`src/resumematrix/cli/verify_release.py`):
pytest + verify-s0 (100-run) + UI tests/build + frozen-hash check,
exit 0 only if every step passes. Logs:
`evidence/handoffs/T011/TEST_LOGS/`.

## 8. Offline scan

Separate scan (command + full output in
`artifacts/verification/OFFLINE_SCAN.md`): 0 findings. No external
URL is fetched (only `$id` / `$schema` namespace identifiers and
loopback Playwright URLs, explicitly allow-listed with reasons), no
real key material, no outbound-call imports, Vite binds
`127.0.0.1:5173` only. The regression suite re-runs the same scan
as `tests/regression/test_offline.py`.

## 9. Known limitations (see also `KNOWN_LIMITATIONS.md` in the handoff)

- G02 false branch: still no golden checkpoint exercises it (S0
  note, unchanged). T011 covers it only with a synthetic
  Oracle/engine agreement test; it does NOT add a golden fixture
  or change any expected label (left for T013/T014 to decide).
- `USER_VALUE_NOT_MEASURED` is retained; no human validation exists.
- Windows is NOT_TESTED in this task (Linux VM only); Playwright
  e2e screenshots were not re-run in T011 (vitest only).
- Performance was measured, not tuned; see DETERMINISM_REPORT.md.
