# Security — P019 ResumeMatrix

> T012 compliance document. Status: S4 review; not a final-review PASS.
> Tests: `tests/security/` (33 tests, all passing at T012) plus the
> pre-existing `tests/regression/test_offline.py` and
> `tests/regression/test_boundaries.py` / `test_unknown_constructs.py`
> suites they build on.

## 1. Threat model (what is actually in scope)

ResumeMatrix is a **local, offline, single-operator** tool. There
is no multi-user service, no network API, no authentication, and no
remote attacker surface. The realistic threats are:

1. A **malicious or malformed input file** (graph / checkpoint /
   state schema / tool contract JSON) that tries to smuggle
   executable code, force a wrong resume, or crash the run.
2. A **path / filename injection** through data-derived names that
   writes outside the intended output directory.
3. **Oversized or deeply nested input** that exhausts memory or the
   call stack.
4. **Real session data** accidentally fed into the store.
5. A **local server accidentally exposed** beyond loopback.

Everything below is verified by a test in `tests/security/` unless
marked NOT_TESTED.

## 2. No arbitrary code execution

- The Graph DSL is a frozen whitelist: exactly six node kinds
  (`start`, `task`, `conditional`, `approval`, `tool`, `terminal`),
  seven node fields, no code channel. Any code-like field
  (`code`, `expression`, `expr`, `script`, `eval`, `exec`,
  `function`, `callback`, `handler`, `command`, `shell`, `source`,
  `lambda`, `python`, `javascript`, `js`) is a hard validation
  problem (`node_code_field`); an explicit outcome field
  (`returns`, `return`, `outcome`, `result`) and a literal
  `UNVERIFIABLE` node value are likewise rejected.
- A graph carrying such a field resumes as **`unverifiable`** with
  **zero events and zero mock tool calls** — verified end-to-end
  for all 11 code-like fields in
  `test_code_like_node_field_is_unverifiable_not_executed`.
- The codebase contains **no `eval(`, no `exec(`, no dynamic
  import** in `src/` or `oracle/` (test
  `test_no_network_or_exec_primitives_in_product_code`). The single
  `subprocess` use is `verify-release`, which runs the repository's
  own gate commands as a fixed argv list — never operator input.
- Mock tools return only frozen `mock_result` payloads from the
  tool contract; tool identity is `operation_id`, and a renamed
  tool is recorded as a mismatch, never silently accepted.

## 3. Fail-closed classification

Unknown input is never classified as compatible:

- Unknown node kind, unknown mutation code (`M99` raises
  `ValueError` — T011 fix, re-confirmed by the coordinator's
  probe), unknown witness operation, unknown pending kind, and
  unknown recorded tool call all fail closed (`UNVERIFIABLE` or a
  raised error / blocked resume). Covered by
  `tests/regression/test_unknown_constructs.py` (T011).
- The classifier only ever emits `COMPATIBLE`,
  `MIGRATION_REQUIRED`, `INCOMPATIBLE`, `UNVERIFIABLE`.

## 4. Input size and depth limits (frozen bounds, enforced)

| Bound | Value | Enforced by |
|---|---|---|
| Nodes per graph | ≤ 64 (`MAX_NODES`) | `validate_graph` → `too_many_nodes` |
| Edges per graph | ≤ 128 (`MAX_EDGES`) | `validate_graph` → `too_many_edges` |
| Reads/writes per node | ≤ 32 | `validate_graph` |
| State keys | ≤ 128 (`MAX_STATE_KEYS`) | `validate_checkpoint` / `validate_state_schema` |
| Tool parameters | ≤ 64 (`MAX_TOOL_PARAMETERS`) | `validate_tool_contracts` |
| Resume steps | ≤ 64 (`MAX_STEPS`) | engine walk |
| Completed path | ≤ 64 entries | `validate_checkpoint` |
| Stored payload | ≤ 1,000,000 canonical bytes (`MAX_PAYLOAD_BYTES`) | `assert_synthetic` |

Tests: `test_graph_node_count_limit_enforced`,
`test_state_key_count_limit_enforced`,
`test_repository_rejects_oversized_payload`, plus
`tests/regression/test_boundaries.py` (T011).

### 4.1 Known gap — no explicit nesting-depth cap

`validate_state_schema` and `value_problems` recurse over nested
objects with **no `MAX_DEPTH`**. Measured at T012 (Python
recursion limit 1000):

- Depth 100 and 500 validate cleanly; depth 900 validates.
- Depth ~1500 raises **`RecursionError`** instead of returning a
  clean validation problem.

This **fails loud, never silently accepts** the input, and the
behaviour is pinned by
`test_extreme_nesting_fails_loud_not_silent` so it can only be
made cleaner, never silently accepted. But: callers that feed
untrusted nested JSON into validation must be prepared to catch
`RecursionError`, and the engine itself does not catch it, so an
extreme-depth input aborts the run instead of producing an
`UNVERIFIABLE` trace. Fixing it (add an explicit depth cap and
return a validation problem) is a backend change deliberately
**not** made in T012 — T012 may not modify backend logic — and is
left for T013 review / a T014 fix task. Also note: fixture JSON
files are loaded with `read_text` + `json.loads` with **no file-size
cap**; only payloads *stored* in SQLite are capped at 1 MB.
Fixtures are operator-supplied local files, so this is a local-DoS
consideration only, not a remote one.

## 5. Path safety

- The CLI is a local-operator tool: `--db`, `--out`, and
  `--fixtures` are intentionally operator-supplied paths.
- **Data-derived paths cannot escape.** Export filenames are built
  only from `report_filenames(run_id)`, and `run_id` must match
  `^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$` — no `/`, `\`, `..`, or
  spaces. Verified: `_check_run_id` rejects `../escape`,
  `..\escape`, `a/b`, `/abs`, `..`, empty, and `run id`
  (`test_run_id_rejects_path_characters`); filenames contain no
  separator and always start with `report-<run_id>.`
  (`test_export_filenames_never_contain_separators`).
- The repository seeds a workspace by reading exactly three fixed
  filenames (`CHECKPOINT_GOLDENS.json`,
  `MIGRATION_MUTATIONS.json`, `EXPECTED_LABELS.json`) from the
  operator-supplied fixtures directory; a directory missing them
  fails with `FileNotFoundError` instead of following any
  supplied name (`test_repository_seed_reads_only_fixed_fixture_filenames`).
- SQLite migration files are applied by fixed name order
  (`NNN_name.sql`) from the repository's own `migrations/`
  directory, and each applied migration's SHA-256 is recorded, so a
  tampered migration is refused on re-run (T009).

## 6. Local serving and network boundary

- Python: **no server at all**, no network imports.
- Vite dev server: `server: { host: '127.0.0.1', port: 5173 }`
  (`ui/vite.config.ts`).
- Vite preview server (used by Playwright): started with
  `--port 4173 --strictPort`; live-verified at T012 to bind
  `127.0.0.1:4173` only (`ss -tln`), answer `200` on loopback,
  and refuse connections on the host's external IP
  (`198.19.0.2:4173 -> 000`). See
  `evidence/handoffs/T012/EVIDENCE/loopback-verification.log`.
- UI fetches are relative `/data/*.json` only; no absolute-URL
  fetch in `ui/src`.
- Offline scan (`tests/regression/offline_scan.py`): **0 findings**
  at T012 — no external URL fetched, no key material, no outbound
  imports. Re-run log:
  `evidence/handoffs/T012/EVIDENCE/offline-scan-t012.log`.

## 7. Dependencies and vulnerability data

- `npm audit --omit=dev` **could not run**: the registry audit
  endpoint is blocked by the environment's proxy policy
  (`403 Forbidden - POST https://registry.npmjs.org/-/npm/v1/security/audits/quick - policy_denied`,
  exit code 1). No vulnerability result was fabricated; the full
  log is at `evidence/handoffs/T012/EVIDENCE/npm-audit-omit-dev.log`.
  Compensating check: every one of the 207 locked npm packages was
  verified against installed `package.json` metadata for a declared
  license (0 UNKNOWN) — see `docs/DEPENDENCIES.md` and
  `evidence/handoffs/T012/EVIDENCE/npm-licenses.md`. **Known
  vulnerabilities in those 207 packages are NOT_TESTED** until an
  audit can run on an unblocked network.
- Python runtime has **zero third-party dependencies** (stdlib
  only); the venv holds test/build tooling only (pytest, setuptools,
  packaging, pluggy, iniconfig, Pygments, pip).

## 8. What this product does NOT provide

- **No encryption at rest.** SQLite files and JSON/Markdown
  exports are plaintext on the operator's disk. Do not place them
  on shared storage.
- **No authentication or authorisation.** Anyone who can run the
  CLI or open the local Vite server can read the (synthetic) data.
  The loopback binding is the only access control, and it is
  adequate only because the data is synthetic.
- **No audit log** of who ran what; determinism (identical SHA-256
  over 100 runs) is the integrity mechanism, not access logging.
- **No Windows verification** of any security property in this
  document; all T012 checks ran on the Linux cloud VM.

## 9. Reporting a problem

This is a local research prototype with no deployment and no
security contact. If a defect is found during T013 independent
review, file it as a P0/P1/P2 finding in `review/` per the
implementation plan §4 T013; do not silently patch it.
