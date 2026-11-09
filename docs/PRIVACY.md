# Privacy — P019 ResumeMatrix

> T012 compliance document. Status: S4 review; not a final-review PASS.
> `USER_VALUE_NOT_MEASURED` — this document records technical
> privacy properties only; no real user value has been measured.

## 1. What this product is (and is not)

ResumeMatrix is a **local, offline compatibility laboratory**. It
compares synthetic old-version agent checkpoints against new-version
graphs and reports whether a checkpoint can resume. It is **not** a
product that touches real users, real sessions, or real agent
traffic.

## 2. Data the product handles

| Data | Origin | Stored where |
|---|---|---|
| 24 synthetic checkpoints (`CP-G01-P01` … `CP-G04-P06`) | Frozen fixtures in `fixtures/s0/CHECKPOINT_GOLDENS.json`, generated from seed `P019-RESUMEMATRIX-S0-2026-01` | Read-only fixtures; optionally copied into a local SQLite workspace by T009 |
| 144 mutation cases + 24 control cases | Frozen fixtures in `fixtures/s0/` | Same as above |
| Compatibility matrix, Oracle comparison, migration witnesses | Computed locally from the fixtures | Local SQLite (`runs`, `matrix_cells`, `witnesses`) and local JSON/Markdown exports |
| Export index | Filenames, formats, byte counts, SHA-256 | Local SQLite (`exports`) — **the index only, never the report bytes** |

## 3. What is never collected, stored, or sent

- **No real sessions, ever.** The repository refuses any payload
  carrying real-session markers — `user_id`, `user_email` / `email`,
  `session_token`, `api_key`, `access_token`, `refresh_token`,
  `password`, `private_key`, `authorization`, `phone`, `address` —
  at any depth, any non-`resumematrix/v1` contract version, or any
  checkpoint/case id outside the frozen synthetic patterns
  (`CP-G0[1-4]-P0[1-6]`, `CASE-CP-G0[1-4]-P0[1-6]-M0[1-6]`,
  `CTRL-CP-G0[1-4]-P0[1-6]`). Enforced by
  `resumematrix.repository.assert_synthetic` and covered by
  `tests/security/test_security.py::test_repository_rejects_non_synthetic_payloads`.
- **No personal data.** No names, emails, addresses, device ids, or
  account identifiers exist anywhere in the fixtures, code, or
  outputs. The only "identity" in the system is synthetic ids such
  as `CP-G01-P01`.
- **No telemetry.** There is no analytics, crash reporting, usage
  tracking, or any outbound call in the product. Verified by the
  offline scan (`tests/regression/offline_scan.py`, 0 findings;
  re-run for T012, see `evidence/handoffs/T012/EVIDENCE/offline-scan-t012.log`).
- **No timestamps, UUIDs, or machine paths in stored data.**
  Stored rows are a pure function of their inputs (T009), so a
  database contains no information about when, where, or by whom
  it was created.

## 4. Local-only boundary

- All computation is local. The Python code has no network client
  (no `socket` / `urllib` / `requests` / `httpx` imports in `src/`
  or `oracle/`).
- The only servers are the Vite dev server (`127.0.0.1:5173`) and
  the Vite preview server (loopback, e.g. `127.0.0.1:4173`), both
  loopback-only. Live verification for T012:
  `GET http://127.0.0.1:4173/ -> 200`, `ss -tln` shows only
  `127.0.0.1:4173`, and `GET http://<host-external-IP>:4173/ -> 000`
  (connection refused). See
  `evidence/handoffs/T012/EVIDENCE/loopback-verification.log` and
  `tests/security/test_security.py::test_vite_preview_binds_loopback_only_and_serves`.
- The UI fetches only same-origin relative `/data/*.json` files;
  there is no absolute-URL fetch anywhere in `ui/src`.

## 5. Deletion (cascade proof — reused from T009, not re-measured)

Deleting a workspace removes **all** related rows in one
transaction: `delete_workspace` returned
`{contract_versions: 1, fixtures: 192, runs: 1, matrix_cells: 168,
witnesses: 48, exports: 2, workspaces: 1}` and afterwards every
table held **0 rows**; `delete_database_file` also removes the
`-wal` / `-shm` / `-journal` sidecar files.
Source: `evidence/handoffs/T009/EVIDENCE/02-cascade-proof.txt`
(T009 handoff; T012 cites it, it does not re-fabricate it).
Covered by `tests/repository/test_cascade.py` (3 tests) and re-run
in the T012 full regression suite.

## 6. What the operator must still do

- Keep the SQLite database file (default location chosen by the
  operator via `--db`) on a machine they control; the product
  provides **no encryption at rest** — see `docs/SECURITY.md` §6.
- Never feed real session exports into the CLI or the repository:
  the synthetic guard rejects them, but it is a guard, not a
  sanitiser — rejected input is refused, not cleaned.
- Do not publish a database file: it contains no personal data,
  but it also contains no access control.

## 7. Unverified items (NOT_TESTED)

- **No third-party privacy audit** has been performed; this
  document is a first-party review of the code and fixtures.
- **No Windows run** of the privacy checks: all T012 verification
  ran on the Linux cloud VM (Python 3.12.3, Node v24.22.1).
  Windows behaviour of the same code paths is NOT_TESTED.
