# FIX-P1-01 — summary

## Task

Fix T013 P1-01 only: `build_new_contracts` (`src/resumematrix/cli/__init__.py:489`)
silently no-op'd when an M01–M06 mutation referenced a target that does
not exist in the old contracts, returning contracts identical to the old
ones apart from the version stamp (downstream: COMPATIBLE).

## Fix

Fail-closed, same pattern as the T011 unknown-mutation-code handling:
each M01–M06 branch now validates its referenced target against the OLD
contracts and raises `ValueError` when it is missing. CTRL unchanged.

- M01: `old_node_id` must exist in the old graph.
- M02: `target_node` must exist in the old graph (`replacement_node`
  may legitimately be null).
- M03: `old_state_key` must be a property of the old state schema.
- M04: `field` must be a property of the old state schema.
- M05: `old_tool_name` must exist in the old tool contracts.
- M06: `target_tool` must exist, and a named `removed_parameter` /
  `renamed_parameter.old` must be a parameter of that tool
  (validated before any mutation of the matched tool).

## Regression tests

`tests/regression/test_unknown_constructs.py`, 9 new tests:

- `test_dangling_reference_raises` — parametrized, one dangling
  reference per code (M01–M06), each starting from that code's real
  frozen case (all CP-G01-P01) with exactly one reference dangled.
- `test_m01_coordinator_repro_now_raises` — the coordinator's exact
  repro (`CASE-CP-G01-P01-M01`, `old_node_id` -> `no.such.node`).
- `test_m06_dangling_parameter_raises` — parametrized over the two
  extra M06 surfaces (removed / renamed nonexistent parameter).

One pre-existing test was corrected as a consequence of the fix (see
`EVIDENCE/root-cause-note.md`): `test_unknown_mutation_code_raises`
reused the M01 change dict for all codes; under fail-closed that reuse
now correctly raises for M03/M04/M05/M06, so the "known codes still
build" loop now fetches each code's own real frozen case. Unknown-code
assertions untouched.

## Acceptance (all run by me, real commands + exit codes in TEST_LOGS/)

Base HEAD at commit time: `c3626a6` (FIX-P1-03 handoff; the parallel
session committed while this fix was in flight — see note below).

| Check | Command | Result |
|---|---|---|
| Coordinator repro | `.venv/bin/python /tmp/fixp101/repro.py` | `ValueError: M01: old_node_id 'no.such.node' not found in graph 'G01-linear'` (before fix: no error, silent no-op) |
| New regression tests | `.venv/bin/python -m pytest tests/regression/test_unknown_constructs.py -q` | 20 passed (11 pre-existing + 9 new), exit 0 |
| Full suite | `.venv/bin/python -m pytest -q` | **367 passed** (358 baseline + 9 new), exit 0 |
| S0 gate | `.venv/bin/python -m resumematrix.cli verify-s0` | PASS: 168/168 labels; 48/48 incompatible; silent loss 0; wrong node 0; false block 0/72; 100 runs identical, exit 0 |
| Release gate | `.venv/bin/python -m resumematrix.cli verify-release` | PASS (pytest, verify-s0, ui-tests, ui-build, hash-check all PASS), exit 0 |
| Canonical hashes | (hash-check in verify-release) | compatibility `8ea8ccea…a2d75`, oracle `e53dfb7f…170c4`, witnesses `37243bcd…3fc91` — unchanged from frozen S0 |

## Note on the parallel session

While this fix was being verified, the parallel FIX-P1-03 session
committed `bb2069d` + `c3626a6` into the same repo (its conftest-import
isolation + handoff). Its uncommitted import refactors were briefly
present in the shared tree during my first full run, so I re-ran the
full acceptance on the new HEAD (`c3626a6` + this fix): same results
(367 passed, verify-s0 PASS, verify-release PASS). I also re-verified
in a pristine worktree at `0572002` + this fix only: pytest 367 passed,
verify-s0 PASS, hash-check PASS (its verify-release UI steps fail only
because the fresh worktree has no installed `node_modules` — see
`KNOWN_LIMITATIONS.md`). This commit contains ONLY the FIX-P1-01 files
listed in CHANGED_FILES.txt; no P1-03 / other-session files.

## Changed files

- `src/resumematrix/cli/__init__.py` (+60 lines, guards only)
- `tests/regression/test_unknown_constructs.py` (+85/−2 lines)
- `evidence/handoffs/FIX-P1-01/` (this handoff package)

NOT changed (per task constraints): `contracts/`, `fixtures/`,
`oracle/`, `tests/regression/conftest.py`, `tests/security/conftest.py`,
any other P1/P2 item.
