# P019 ResumeMatrix — Determinism Report (T011)

Date: 2026-11-08 (UTC). Seed: `P019-RESUMEMATRIX-S0-2026-01`.
Contract: `resumematrix/v1`.

## Verdict: PASS — deterministic

## 1. 100-run repeat (`repeat-s0`)

Command: `.venv/bin/python -m resumematrix.cli repeat-s0 --runs 100`
— exit 0, 15s.

```text
repeat-s0: 100 runs, all_identical=True, hashes={
  'compatibility_matrix_sha256': '8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75',
  'oracle_comparison_sha256': 'e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4',
  'migration_witnesses_sha256': '37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91'}
```

The same three hashes as the frozen S0 run. `verify-s0` (also
exit 0, 10s) re-confirmed the same 100-run identity, and the
regression test `test_repeat_100_runs_identical_hashes` re-ran 100
runs in-process with `distinct_hash_counts` all equal to 1.

## 2. Two-run byte identity

- Two consecutive in-process matrix runs produce identical
  canonical bytes for the matrix, the Oracle comparison and the
  witnesses (`test_two_matrix_runs_byte_identical`).
- `run-matrix` export determinism independently re-checked by T011
  (not only inherited from T010): same run-id exported twice to
  two directories, `diff -r` clean — byte-identical.

```text
run-matrix --run-id t011-determinism --out /tmp/t011/exp1  (exit 0)
run-matrix --run-id t011-determinism --out /tmp/t011/exp2  (exit 0)
diff -r /tmp/t011/exp1 /tmp/t011/exp2  → no differences
report-t011-determinism.json sha256 53e41f0abf3495ff574073729f0e2ef4fff7f6ec1d48485f7213f44aa3f3e800
report-t011-determinism.md   sha256 1e99ad8394770fc683ec9e24b40ac776cd5a3e56dd51e50768dbc82f7c540496
```

  Both runs also self-report `determinism 2 runs identical=True`.
- Report rendering is byte-identical on repeat
  (`render_json` / `render_markdown` on the same report dict,
  `test_report_rendering_is_deterministic`).

## 3. What keeps it deterministic

- Canonical hashing drops excluded metadata keys (`timestamp`,
  `hostname`, `pid`, `cwd`, …) and rejects UUIDs, absolute paths
  and non-finite floats with `ValueError` instead of hashing them
  (`test_canonical_hash_rejects_nondeterministic_inputs`).
- Re-running `verify-s0` rewrote `artifacts/s0/` with byte-identical
  content: `git status` shows no modification to `artifacts/s0/`
  after the T011 acceptance runs.

## 4. Offline scan (summary; full output: `OFFLINE_SCAN.md`)

Command: `.venv/bin/python tests/regression/offline_scan.py` — exit 0.

```text
PASS external-url
PASS key-value
PASS sk-key
PASS aws-key
PASS pem-key
PASS network-import
PASS absolute-fetch
PASS loopback-bind
PASS listen-all
offline-scan: PASS (0 finding(s) total)
```

No external URL is fetched, no real key material exists in the
tree, no outbound-call import exists in `src/` or `oracle/`, UI
fetches are relative (`/data/...`) only, and the Vite dev server
binds `127.0.0.1:5173`. Allow-listed identifiers (with reasons in
`OFFLINE_SCAN.md`): `resumematrix.local` `$id`s, the JSON Schema
dialect URI in `$schema` fields, and loopback Playwright URLs.

## 5. Performance summary (measured on this VM, not tuned)

| Operation | Time | How measured |
|---|---|---|
| One 168-case matrix run | 0.090–0.169s, mean 0.115s (5 runs) | in-process `run_matrix`, timed |
| 100-run repeat (in-process) | 21.08s total, 0.211s/run | `cli._repeat_hashes(..., 100)` |
| `verify-s0` (CLI, 100 runs) | 10s | wall clock, standalone run |
| `repeat-s0 --runs 100` (CLI) | 15s | wall clock, standalone run |
| Full pytest (325 tests) | 70.75s | wall clock |
| `verify-release` (all gates) | 119s | wall clock (pytest 78.9s, verify-s0 14.5s, ui-tests 14.9s, ui-build 10.2s) |
| UI vitest (`npm run test`) | 13.80s test duration, 15s wall | vitest output |
| UI build (`npm run build`) | 3.45s build, 12s wall | vite output |

No performance gate exists in the plan; nothing here exceeds any
stated limit. The 100-run repeat dominates the gate (~10–21s
depending on the path) and is fast enough to run on every release
check.

## 6. Environment

- Python 3.12.3 (`.venv/bin/python`), pytest 9.2.0.
- Node v24.22.1, npm (vitest 3.1.4, vite 6.3.5).
- Linux VM. Windows NOT_TESTED in this task.
