# ResumeMatrix — P019

Cross-version agent checkpoint **resume-compatibility verification**,
as a local, offline laboratory.

> **Status: S4 (verification & compliance). S0 PASS only clears the
> technical feasibility gate; it is not a final-review PASS and this
> product is not ACCEPTED.** `USER_VALUE_NOT_MEASURED` — no real user
> value has been measured; all data is synthetic.

## What it does

Given 24 synthetic old-version checkpoints, each paused at a
different point, and six classes of version change (node rename,
node deletion, state-key rename, field-type narrowing, tool rename,
pending-tool parameter change), ResumeMatrix:

1. Computes the **old expected resume path** with an independent
   Python Reference Oracle (`oracle/` — never imports production code).
2. Computes the **actual new resume path** with the restricted
   resume engine (`src/resumematrix/engine/` — no arbitrary code,
   six node kinds only, mock tools only).
3. Classifies each of the 144 change cases (+ 24 unmodified
   controls) as `COMPATIBLE` / `MIGRATION_REQUIRED` /
   `INCOMPATIBLE` / `UNVERIFIABLE`, and emits a minimal, auditable
   migration witness for the migratable ones.
4. Proves determinism: 100 repeated runs produce identical SHA-256
   hashes.

S0 result: known-incompatible detection 48/48, silent state loss 0,
wrong resume node 0, false-block 0/72, 100/100 identical hashes.
Classification totals over 168 cases: COMPATIBLE 72,
MIGRATION_REQUIRED 48, INCOMPATIBLE 48, UNVERIFIABLE 0.

## Quick start (Linux; Windows commands differ — see §6)

Prerequisites: Python 3.12, Node.js (this VM: v24.22.1, npm 10.9.4;
the spec asked for Node 22 LTS — see `environment/ENVIRONMENT_BASELINE.md`
§3, recorded honestly, not silently "fixed").

```bash
# Python environment (venv already in the repo; recreate with python3 -m venv .venv if missing)
.venv/bin/python -m pytest -q            # full suite (358 tests incl. tests/security)
.venv/bin/python -m resumematrix.cli verify-s0
# verify-s0 must report: 168/168, 48/48, 0, 0, 0/72, 100 runs identical
.venv/bin/python -m resumematrix.cli verify-release

# Batch run + reports (JSON + Markdown, deterministic bytes)
.venv/bin/python -m resumematrix.cli run-matrix --run-id run-001 --out out/

# UI (loopback only)
cd ui && npm ci && npm run test && npm run build
npm run dev      # http://127.0.0.1:5173 (loopback only)
npm run preview  # serves the built dist on loopback only (e.g. 127.0.0.1:4173)
```

## Layout

| Path | Contents |
|---|---|
| `contracts/` | Frozen `resumematrix/v1` contracts (graph / state / tool / checkpoint) |
| `fixtures/s0/` | Frozen synthetic fixtures: 24 checkpoints, 144 mutation cases, 24 controls |
| `oracle/` | Independent Python Reference Oracle |
| `src/resumematrix/` | Engine, compare, classifier, witness, repository (SQLite), CLI, report |
| `src/resume_engine_s0/` | S0 minimal engine (kept for equivalence) |
| `ui/` | React + Vite UI: graph compare + 24×6 compatibility matrix |
| `migrations/` | SQLite schema migration (`001_initial.sql`) |
| `tests/` | contracts, fixtures, s0, engine, compare, classifier, witness, repository, cli, report, regression, security |
| `docs/` | `PRIVACY.md`, `SECURITY.md`, `DEPENDENCIES.md` (T012) |
| `evidence/handoffs/` | Per-task handoff packages (summary, logs, evidence, hashes) |
| `SBOM.json`, `THIRD_PARTY_NOTICES.md` | Dependency inventory (T012) |

## Privacy & security in one paragraph

Local-only and offline: no telemetry, no external API, no real
sessions (the repository refuses any payload carrying user ids,
emails, tokens, or other real-session markers), no network code in
Python, and the only servers bind loopback (`127.0.0.1`). Input is
validated against frozen bounds (≤64 nodes, ≤128 state keys,
≤1 MB stored payload); code-like fields in a graph make the resume
`UNVERIFIABLE` instead of executing anything. Known gaps are
documented honestly in `docs/SECURITY.md` §4.1 (no explicit
nesting-depth cap — extreme nesting raises `RecursionError` instead
of a clean validation error) and §7 (`npm audit` could not run —
registry audit endpoint blocked by proxy policy; no result was
fabricated).

## What this is NOT

- Not a general JSON Schema diff tool — the frozen stop condition
  applies: if it could not check pause position, resume routing,
  and pending tools, the standalone direction would stop.
- No real checkpoints are ever imported; no LLM, MCP server,
  account, or key is involved.
- No telemetry, no external API, no arbitrary code execution — by
  design and by test (`tests/security/`).

## Docs

- Full spec: `00_spec/` (project book + implementation plan) — see
  `~/workspace/P019_PROJECT_BOOK.md` / `P019_IMPLEMENTATION_PLAN.md`
  outside the repo.
- Privacy: `docs/PRIVACY.md` · Security: `docs/SECURITY.md` ·
  Dependencies & licenses: `docs/DEPENDENCIES.md` ·
  SBOM: `SBOM.json` · Notices: `THIRD_PARTY_NOTICES.md`
- Environment baseline: `environment/ENVIRONMENT_BASELINE.md`

## License

The project's own license is **not yet declared** (no `LICENSE`
file; see `docs/DEPENDENCIES.md` §5). Do not distribute the code
as if licensed until one is chosen at freeze time.
