# `resumematrix.cli` — CLI entry point (T002/T003 + T010)

`python -m resumematrix.cli` is a **package** (since T010), not a
single module: the original T002/T003 code moved verbatim from
`cli.py` to `cli/__init__.py` so every public name
(`run_matrix_data`, `canonical_sha256`, `compute_metrics`, …) keeps
working for the tests that import it, and `cli/__main__.py` keeps
`python -m resumematrix.cli` working.

| File | Contents |
|---|---|
| `__init__.py` | S0 commands: `validate-fixtures`, `verify-s0`, `repeat-s0`, plus the shared S0 helpers (canonical hash, new-contract builder, witness application, matrix run, metrics). Untouched by T010 except the `main()` wiring that registers the batch subcommands. |
| `__main__.py` | `python -m resumematrix.cli` entry point; forwards to `main()`. |
| `batch.py` | T010 batch commands: `run-matrix`, `export-report`, `list-runs`, `init-workspace`. |

## T010 commands

```bash
# Full 168-case batch run, JSON + Markdown export (deterministic)
python -m resumematrix.cli run-matrix --out exports/ --run-id batch-001

# Same, but also store the run in a SQLite repository
python -m resumematrix.cli run-matrix --db data.sqlite3 \
    --workspace ws-1 --run-id batch-001 --out exports/ --create-workspace

# Re-export a stored run (byte-identical on re-export)
python -m resumematrix.cli export-report --db data.sqlite3 \
    --run-id batch-001 --out exports/

# List stored runs
python -m resumematrix.cli list-runs --db data.sqlite3 [--format json]

# Create + seed a workspace from the frozen fixtures
python -m resumematrix.cli init-workspace --db data.sqlite3 --workspace ws-1
```

Exit codes: 0 success (`run-matrix` additionally requires its four
batch gates PASS and the two matrix runs hash-identical); 1 any
failure (missing fixtures/database/workspace/run, duplicate run id,
gate FAIL); 2 argparse usage errors. No timestamps, UUIDs or
machine paths appear in any output, so the same input always
exports byte-identical files.
