-- P019 T009 migration 001: initial SQLite schema (resumematrix/v1).
--
-- Local SQLite only. No wall-clock timestamps are stored anywhere:
-- every stored row is a pure function of its inputs, so two runs over
-- the same frozen fixtures produce byte-identical payload hashes.
-- All child tables reference workspaces / runs with ON DELETE CASCADE,
-- so deleting a workspace leaves no related row behind (proved by
-- tests/repository/test_cascade.py).
--
-- Applied by resumematrix.repository.migrations.apply_migrations;
-- the file's SHA-256 is recorded in schema_migrations so a tampered
-- migration can never be silently re-applied.

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    sha256 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workspaces (
    workspace_id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    contract_version TEXT NOT NULL,
    source TEXT NOT NULL,
    CHECK (length(workspace_id) BETWEEN 1 AND 128),
    CHECK (length(name) BETWEEN 1 AND 256),
    CHECK (contract_version = 'resumematrix/v1')
);

CREATE TABLE IF NOT EXISTS contract_versions (
    workspace_id TEXT NOT NULL REFERENCES workspaces (workspace_id) ON DELETE CASCADE,
    contract_version TEXT NOT NULL,
    graph_version TEXT NOT NULL,
    state_schema_version TEXT NOT NULL,
    versions_json TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    PRIMARY KEY (workspace_id, contract_version)
);

CREATE TABLE IF NOT EXISTS fixtures (
    workspace_id TEXT NOT NULL REFERENCES workspaces (workspace_id) ON DELETE CASCADE,
    fixture_kind TEXT NOT NULL CHECK (fixture_kind IN ('checkpoint', 'mutation_case', 'control_case')),
    fixture_id TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    PRIMARY KEY (workspace_id, fixture_kind, fixture_id)
);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces (workspace_id) ON DELETE CASCADE,
    run_kind TEXT NOT NULL,
    seed TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PASS', 'FAIL', 'RUNNING')),
    counts_json TEXT NOT NULL,
    matrix_sha256 TEXT NOT NULL,
    oracle_sha256 TEXT NOT NULL,
    witnesses_sha256 TEXT NOT NULL,
    CHECK (length(run_id) BETWEEN 1 AND 128)
);

CREATE TABLE IF NOT EXISTS matrix_cells (
    run_id TEXT NOT NULL REFERENCES runs (run_id) ON DELETE CASCADE,
    case_id TEXT NOT NULL,
    checkpoint_id TEXT NOT NULL,
    mutation_class TEXT NOT NULL,
    expected_class TEXT NOT NULL CHECK (expected_class IN ('COMPATIBLE', 'MIGRATION_REQUIRED', 'INCOMPATIBLE', 'UNVERIFIABLE')),
    actual_class TEXT NOT NULL CHECK (actual_class IN ('COMPATIBLE', 'MIGRATION_REQUIRED', 'INCOMPATIBLE', 'UNVERIFIABLE')),
    is_match INTEGER NOT NULL CHECK (is_match IN (0, 1)),
    old_path_json TEXT NOT NULL,
    new_path_json TEXT NOT NULL,
    state_loss_json TEXT NOT NULL,
    wrong_node INTEGER NOT NULL CHECK (wrong_node IN (0, 1)),
    witness_id TEXT,
    blocking_reason TEXT,
    first_fork TEXT,
    PRIMARY KEY (run_id, case_id)
);

CREATE TABLE IF NOT EXISTS witnesses (
    run_id TEXT NOT NULL REFERENCES runs (run_id) ON DELETE CASCADE,
    witness_id TEXT NOT NULL,
    case_id TEXT NOT NULL,
    checkpoint_id TEXT NOT NULL,
    mutation_class TEXT NOT NULL,
    operation TEXT NOT NULL CHECK (operation IN ('map_node', 'map_state_key', 'cast_state_value', 'map_tool_name', 'map_tool_parameter')),
    from_path TEXT NOT NULL,
    to_path TEXT NOT NULL,
    precondition TEXT NOT NULL,
    expected_semantic_effect TEXT NOT NULL,
    validated INTEGER NOT NULL CHECK (validated IN (0, 1)),
    payload_json TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    PRIMARY KEY (run_id, witness_id)
);

CREATE TABLE IF NOT EXISTS exports (
    export_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces (workspace_id) ON DELETE CASCADE,
    run_id TEXT REFERENCES runs (run_id) ON DELETE CASCADE,
    export_kind TEXT NOT NULL,
    format TEXT NOT NULL CHECK (format IN ('json', 'md')),
    filename TEXT NOT NULL,
    bytes INTEGER NOT NULL CHECK (bytes >= 0),
    sha256 TEXT NOT NULL,
    CHECK (length(export_id) BETWEEN 1 AND 128)
);

CREATE INDEX IF NOT EXISTS idx_matrix_cells_run_class
    ON matrix_cells (run_id, mutation_class);
CREATE INDEX IF NOT EXISTS idx_witnesses_run_case
    ON witnesses (run_id, case_id);
CREATE INDEX IF NOT EXISTS idx_exports_workspace
    ON exports (workspace_id);
CREATE INDEX IF NOT EXISTS idx_fixtures_workspace_kind
    ON fixtures (workspace_id, fixture_kind);
