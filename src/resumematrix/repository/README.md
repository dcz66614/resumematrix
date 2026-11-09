# P019 T009 — SQLite persistence and workspace lifecycle

Local SQLite only. One database file holds workspaces, frozen
contract versions, synthetic fixtures, analysis runs (matrix cells +
validated witnesses) and an export index.

## Layout

| Path | What it is |
|---|---|
| `migrations/001_initial.sql` | The only schema migration (v1). Versioned, hash-recorded, applied once, in its own transaction. |
| `src/resumematrix/repository/repository.py` | `Repository` — workspaces, fixtures, runs, witnesses, export index, cascade delete, synthetic-only guard. |
| `src/resumematrix/repository/migrations.py` | `apply_migrations` — ordered, idempotent, tamper-evident migration runner. |
| `tests/repository/` | Migration, workspace, fixture, run, cascade and export tests (all against temp files). |

## Rules

- **Local SQLite only.** No server, no network. The caller chooses
  the database path; nothing here invents one.
- **Delete leaves nothing behind.** Every child table has
  `ON DELETE CASCADE` and every connection runs
  `PRAGMA foreign_keys = ON`. `delete_workspace` removes the
  workspace row and all its contract versions, fixtures, runs,
  matrix cells, witnesses and export rows in one transaction, and
  returns the per-table counts removed.
- **No real sessions.** `assert_synthetic` rejects any payload with
  real-session markers (`user_id`, `email`, `api_key`, tokens,
  passwords, …), a contract version other than `resumematrix/v1`,
  or a checkpoint/case id outside the frozen synthetic patterns.
  Only the frozen synthetic fixtures are stored.
- **Deterministic.** No timestamps, UUIDs or machine paths are
  stored. Payloads are canonical JSON (`sort_keys`, compact
  separators) with a SHA-256; re-reading a fixture or witness
  re-verifies its payload hash.
- **Frozen data is read, never rewritten.** The repository never
  imports `oracle/`, the S0 engine, engine/compare/classifier/
  witness, and never touches `contracts/` or `fixtures/s0/`.
  Callers pass plain dicts (e.g. `run_matrix_data` outputs).
- **Runs are stored atomically and only when consistent.**
  `store_matrix_run` inserts the run row, all matrix cells and all
  witnesses in one transaction; it recomputes the matrix hash
  itself, checks counts vs. cells, and refuses unvalidated
  witnesses or unknown classifications — a failure stores nothing.

## Use

```python
from resumematrix.repository import Repository, seed_workspace_from_fixtures

with Repository("resumematrix.sqlite3") as repo:
    repo.create_workspace("ws-s0", "S0 frozen workspace")
    seed_workspace_from_fixtures(repo, "ws-s0", "fixtures/s0")
    # matrix, comparison, witnesses = run_matrix_data(...)  # caller-side
    repo.store_matrix_run("ws-s0", "run-001", run_kind="s0-matrix",
                          seed="P019-RESUMEMATRIX-S0-2026-01",
                          matrix=matrix, oracle_sha256=...,
                          witnesses_sha256=..., witnesses=witnesses)
    repo.record_export("ws-s0", "exp-001", export_kind="matrix",
                       format="json", filename="matrix.json",
                       data=export_bytes, run_id="run-001")
    print(repo.counts("ws-s0"))
    repo.delete_workspace("ws-s0")  # cascade: nothing remains
```

Deleting the database file itself (`delete_database_file`) removes
the file plus `-wal` / `-shm` / `-journal` sidecars.
