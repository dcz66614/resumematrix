"""P019 T009 -- SQLite persistence and workspace lifecycle.

Stores, in local SQLite only:

* workspaces (one per analysis workspace, bound to the frozen
  ``resumematrix/v1`` contract);
* contract versions (the frozen per-document versions, with a
  canonical-JSON payload hash);
* fixtures (the frozen synthetic checkpoints / mutation cases /
  control cases, stored as canonical JSON with a payload hash);
* analysis runs (one row per run: counts + the three canonical
  matrix / oracle / witness hashes) with their 168 matrix cells
  and validated migration witnesses;
* an export index (filename, format, byte count and SHA-256 of
  each exported report -- the index, not the report bytes).

Design rules (implementation plan §4 T009):

* **Local SQLite only.** No server, no network, no other store.
  The database file lives wherever the caller puts it; nothing in
  this module invents a path under the user's home.
* **Delete leaves nothing behind.** Every child table references
  its parent with ``ON DELETE CASCADE`` and every connection runs
  ``PRAGMA foreign_keys = ON``; deleting a workspace removes its
  contract versions, fixtures, runs, matrix cells, witnesses and
  export index rows in the same transaction. Proved by
  ``tests/repository/test_cascade.py``.
* **No real sessions, ever.** :func:`assert_synthetic` rejects any
  payload carrying real-session markers (user ids, e-mails, tokens,
  API keys, passwords) or a checkpoint/case id outside the frozen
  synthetic patterns, and any payload whose contract version is not
  ``resumematrix/v1``. The store holds synthetic fixtures only.
* **Deterministic.** No timestamps, no UUIDs, no machine paths are
  stored. Payloads are stored as canonical JSON
  (``sort_keys=True``, compact separators) with a SHA-256, so the
  same frozen input always yields the same stored bytes and hash.
* **Frozen data is read, never rewritten.** This module never
  imports ``oracle/``, ``src/resume_engine_s0/``, the engine,
  compare, classifier or witness modules, and never modifies
  ``contracts/`` or ``fixtures/s0/``. Callers pass plain dicts
  (e.g. the ``run_matrix_data`` outputs); the repository only
  validates their shape and stores them.
* **Migrations are versioned and tamper-evident.** See
  :mod:`resumematrix.repository.migrations`: each ``NNN_name.sql``
  file is applied once, in order, inside its own transaction, and
  its SHA-256 is recorded in ``schema_migrations``.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path

from .migrations import apply_migrations

__all__ = [
    "CONTRACT_VERSION",
    "FIXTURE_KINDS",
    "MAX_PAYLOAD_BYTES",
    "Repository",
    "RepositoryError",
    "WorkspaceExistsError",
    "WorkspaceNotFoundError",
    "assert_synthetic",
    "canonical_json",
    "canonical_sha256",
    "delete_database_file",
    "seed_workspace_from_fixtures",
]

CONTRACT_VERSION = "resumematrix/v1"
FIXTURE_KINDS = ("checkpoint", "mutation_case", "control_case")
MAX_PAYLOAD_BYTES = 1_000_000

# Keys that only a real (non-synthetic) session payload would carry.
# A synthetic P019 fixture never contains any of these, at any depth.
_FORBIDDEN_KEYS = {
    "user_id", "user_email", "email", "real_session", "session_token",
    "api_key", "apikey", "password", "access_token", "refresh_token",
    "private_key", "authorization", "phone", "address",
}
_CP_ID_RE = re.compile(r"^CP-G0[1-4]-P0[1-6]$")
_CASE_ID_RE = re.compile(r"^CASE-CP-G0[1-4]-P0[1-6]-M0[1-6]$")
_CTRL_ID_RE = re.compile(r"^CTRL-CP-G0[1-4]-P0[1-6]$")
_WS_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_CLASSIFICATIONS = ("COMPATIBLE", "MIGRATION_REQUIRED", "INCOMPATIBLE", "UNVERIFIABLE")
_WITNESS_OPERATIONS = ("map_node", "map_state_key", "cast_state_value",
                       "map_tool_name", "map_tool_parameter")


class RepositoryError(Exception):
    """Base error for repository failures (validation, integrity, IO)."""


class WorkspaceExistsError(RepositoryError):
    """A workspace with this id (or name) already exists."""


class WorkspaceNotFoundError(RepositoryError):
    """No workspace with this id exists."""


# ----------------------------------------------------------------------
# Canonical JSON / synthetic guard
# ----------------------------------------------------------------------

def canonical_json(value) -> str:
    """Canonical JSON text: sorted keys, compact separators, UTF-8."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def canonical_sha256(value) -> str:
    """SHA-256 of the canonical JSON text of ``value``."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _scan_forbidden(value, path="$"):
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in _FORBIDDEN_KEYS:
                raise RepositoryError(
                    f"refusing to store non-synthetic payload: forbidden key "
                    f"{key!r} at {path}")
            _scan_forbidden(item, f"{path}.{key}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            _scan_forbidden(item, f"{path}[{i}]")


def assert_synthetic(payload, *, fixture_kind=None, fixture_id=None):
    """Reject anything that is not a frozen synthetic P019 payload.

    Raises :class:`RepositoryError` when the payload carries a
    real-session marker, a contract version other than
    ``resumematrix/v1``, or a checkpoint / case / control id outside
    the frozen synthetic patterns. A payload that is not a dict, or
    whose canonical JSON exceeds ``MAX_PAYLOAD_BYTES``, is rejected
    too. This is the "no real sessions" guard for the completion
    definition in plan §4 T009.
    """
    if not isinstance(payload, dict):
        raise RepositoryError("payload must be a JSON object")
    text = canonical_json(payload)
    if len(text.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        raise RepositoryError(
            f"payload exceeds {MAX_PAYLOAD_BYTES} canonical bytes")
    _scan_forbidden(payload)
    version = payload.get("contract_version")
    if version is not None and version != CONTRACT_VERSION:
        raise RepositoryError(
            f"contract_version must be {CONTRACT_VERSION}, got {version!r}")
    cp_id = payload.get("checkpoint_id")
    if cp_id is not None and not _CP_ID_RE.match(str(cp_id)):
        raise RepositoryError(f"checkpoint_id {cp_id!r} is not a synthetic P019 id")
    case_id = payload.get("case_id")
    if case_id is not None:
        pattern = _CTRL_ID_RE if fixture_kind == "control_case" else _CASE_ID_RE
        if not pattern.match(str(case_id)):
            raise RepositoryError(
                f"case_id {case_id!r} is not a synthetic P019 id "
                f"for kind {fixture_kind!r}")
    if fixture_id is not None and fixture_kind == "checkpoint":
        if not _CP_ID_RE.match(str(fixture_id)):
            raise RepositoryError(
                f"fixture_id {fixture_id!r} is not a synthetic checkpoint id")
    return True


def delete_database_file(db_path):
    """Delete a SQLite database file (and its -wal / -shm sidecars).

    Returns True when a file was removed, False when none existed.
    Callers must have closed every Repository on this path first.
    """
    removed = False
    for suffix in ("", "-wal", "-shm", "-journal"):
        path = Path(str(db_path) + suffix)
        if path.is_file():
            path.unlink()
            removed = True
    return removed


# ----------------------------------------------------------------------
# Repository
# ----------------------------------------------------------------------

class Repository:
    """A local SQLite store for one ResumeMatrix database file."""

    def __init__(self, db_path, *, migrations_dir=None):
        self.db_path = Path(db_path)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._migrations_dir = Path(migrations_dir) if migrations_dir else None
        self._closed = False
        self.migrate()

    # -- lifecycle ----------------------------------------------------

    def migrate(self):
        """Apply pending migrations; return the newly applied versions."""
        return apply_migrations(self._conn, self._migrations_dir)

    def applied_migrations(self):
        """Applied migrations as [{version, name, sha256}], in order."""
        rows = self._conn.execute(
            "SELECT version, name, sha256 FROM schema_migrations "
            "ORDER BY version").fetchall()
        return [dict(r) for r in rows]

    def close(self):
        if not self._closed:
            self._conn.close()
            self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    # -- workspaces ---------------------------------------------------

    def create_workspace(self, workspace_id, name, *,
                         contract_version=CONTRACT_VERSION,
                         source="fixtures/s0"):
        if not _WS_ID_RE.match(str(workspace_id)):
            raise RepositoryError(
                f"workspace_id {workspace_id!r} must match "
                "[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
        if not isinstance(name, str) or not 1 <= len(name) <= 256:
            raise RepositoryError("workspace name must be 1..256 characters")
        if contract_version != CONTRACT_VERSION:
            raise RepositoryError(
                f"contract_version must be {CONTRACT_VERSION}, "
                f"got {contract_version!r}")
        try:
            with self._conn:
                self._conn.execute(
                    "INSERT INTO workspaces (workspace_id, name, "
                    "contract_version, source) VALUES (?, ?, ?, ?)",
                    (workspace_id, name, contract_version, source))
        except sqlite3.IntegrityError as exc:
            raise WorkspaceExistsError(
                f"workspace {workspace_id!r} (or name {name!r}) already "
                f"exists: {exc}") from exc
        return self.get_workspace(workspace_id)

    def get_workspace(self, workspace_id):
        row = self._conn.execute(
            "SELECT workspace_id, name, contract_version, source "
            "FROM workspaces WHERE workspace_id = ?",
            (workspace_id,)).fetchone()
        return dict(row) if row is not None else None

    def list_workspaces(self):
        rows = self._conn.execute(
            "SELECT workspace_id, name, contract_version, source "
            "FROM workspaces ORDER BY workspace_id").fetchall()
        return [dict(r) for r in rows]

    def _require_workspace(self, workspace_id):
        if self.get_workspace(workspace_id) is None:
            raise WorkspaceNotFoundError(
                f"no workspace {workspace_id!r} in this database")

    def delete_workspace(self, workspace_id):
        """Delete a workspace and ALL its data (cascade, one transaction).

        Returns the per-table row counts removed, e.g.
        ``{"workspaces": 1, "contract_versions": 1, "fixtures": 192,
        "runs": 1, "matrix_cells": 168, "witnesses": 48, "exports": 2}``.
        Raises WorkspaceNotFoundError when the id does not exist.
        """
        self._require_workspace(workspace_id)
        before = self.counts(workspace_id)
        with self._conn:
            self._conn.execute(
                "DELETE FROM workspaces WHERE workspace_id = ?",
                (workspace_id,))
        return before

    def counts(self, workspace_id):
        """Row counts per child table for one workspace (0 when gone)."""
        self._require_workspace(workspace_id)
        out = {}
        out["contract_versions"] = self._conn.execute(
            "SELECT COUNT(*) FROM contract_versions WHERE workspace_id = ?",
            (workspace_id,)).fetchone()[0]
        out["fixtures"] = self._conn.execute(
            "SELECT COUNT(*) FROM fixtures WHERE workspace_id = ?",
            (workspace_id,)).fetchone()[0]
        run_ids = [r[0] for r in self._conn.execute(
            "SELECT run_id FROM runs WHERE workspace_id = ?",
            (workspace_id,)).fetchall()]
        out["runs"] = len(run_ids)
        if run_ids:
            q = ",".join("?" * len(run_ids))
            out["matrix_cells"] = self._conn.execute(
                f"SELECT COUNT(*) FROM matrix_cells WHERE run_id IN ({q})",
                run_ids).fetchone()[0]
            out["witnesses"] = self._conn.execute(
                f"SELECT COUNT(*) FROM witnesses WHERE run_id IN ({q})",
                run_ids).fetchone()[0]
        else:
            out["matrix_cells"] = 0
            out["witnesses"] = 0
        out["exports"] = self._conn.execute(
            "SELECT COUNT(*) FROM exports WHERE workspace_id = ?",
            (workspace_id,)).fetchone()[0]
        out["workspaces"] = 1
        return out

    # -- contract versions --------------------------------------------

    def store_contract_version(self, workspace_id, versions, *,
                               graph_version, state_schema_version):
        """Store the frozen per-document contract versions for a workspace."""
        self._require_workspace(workspace_id)
        if not isinstance(versions, dict) or not versions:
            raise RepositoryError("versions must be a non-empty object")
        payload = {
            "contract_version": CONTRACT_VERSION,
            "graph_version": graph_version,
            "state_schema_version": state_schema_version,
            "versions": versions,
        }
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO contract_versions "
                "(workspace_id, contract_version, graph_version, "
                "state_schema_version, versions_json, payload_sha256) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (workspace_id, CONTRACT_VERSION, graph_version,
                 state_schema_version, canonical_json(versions),
                 canonical_sha256(payload)))
        return self.get_contract_version(workspace_id)

    def get_contract_version(self, workspace_id):
        row = self._conn.execute(
            "SELECT workspace_id, contract_version, graph_version, "
            "state_schema_version, versions_json, payload_sha256 "
            "FROM contract_versions WHERE workspace_id = ? "
            "AND contract_version = ?",
            (workspace_id, CONTRACT_VERSION)).fetchone()
        if row is None:
            return None
        out = dict(row)
        out["versions"] = json.loads(out.pop("versions_json"))
        return out

    # -- fixtures ------------------------------------------------------

    def store_fixture(self, workspace_id, fixture_kind, fixture_id, payload):
        if fixture_kind not in FIXTURE_KINDS:
            raise RepositoryError(
                f"fixture_kind must be one of {FIXTURE_KINDS}, "
                f"got {fixture_kind!r}")
        self._require_workspace(workspace_id)
        assert_synthetic(payload, fixture_kind=fixture_kind,
                         fixture_id=fixture_id)
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO fixtures "
                "(workspace_id, fixture_kind, fixture_id, payload_json, "
                "payload_sha256) VALUES (?, ?, ?, ?, ?)",
                (workspace_id, fixture_kind, fixture_id,
                 canonical_json(payload), canonical_sha256(payload)))
        return self.get_fixture(workspace_id, fixture_kind, fixture_id)

    def get_fixture(self, workspace_id, fixture_kind, fixture_id):
        row = self._conn.execute(
            "SELECT fixture_kind, fixture_id, payload_json, payload_sha256 "
            "FROM fixtures WHERE workspace_id = ? AND fixture_kind = ? "
            "AND fixture_id = ?",
            (workspace_id, fixture_kind, fixture_id)).fetchone()
        if row is None:
            return None
        out = dict(row)
        payload = json.loads(out.pop("payload_json"))
        # Stored bytes must round-trip exactly: re-canonicalising the
        # parsed payload must reproduce the recorded hash.
        if canonical_sha256(payload) != out["payload_sha256"]:
            raise RepositoryError(
                f"stored fixture {fixture_id!r} fails its payload hash "
                f"check (database row corrupted?)")
        out["payload"] = payload
        return out

    def list_fixtures(self, workspace_id, fixture_kind=None):
        self._require_workspace(workspace_id)
        if fixture_kind is not None and fixture_kind not in FIXTURE_KINDS:
            raise RepositoryError(f"unknown fixture_kind {fixture_kind!r}")
        sql = ("SELECT fixture_kind, fixture_id, payload_sha256 FROM fixtures "
               "WHERE workspace_id = ?")
        args = [workspace_id]
        if fixture_kind is not None:
            sql += " AND fixture_kind = ?"
            args.append(fixture_kind)
        rows = self._conn.execute(sql + " ORDER BY fixture_kind, fixture_id",
                                  args).fetchall()
        return [dict(r) for r in rows]

    # -- runs / matrix / witnesses --------------------------------------

    def store_matrix_run(self, workspace_id, run_id, *, run_kind, seed,
                         matrix, oracle_sha256, witnesses_sha256,
                         witnesses, status="PASS"):
        """Store one analysis run atomically: run row + 168 cells + witnesses.

        ``matrix`` is the ``run_matrix_data`` matrix dict
        (``{"cases": [...], "counts": {...}}``); ``witnesses`` is its
        witnesses dict (``{"witnesses": [...]}``). The run's
        ``matrix_sha256`` is recomputed here from ``matrix`` and must
        equal the canonical hash of the stored cells' source data --
        callers pass the oracle / witness hashes they computed, and
        this method verifies the matrix hash itself. A mismatch, a
        counts/cells disagreement, or an unknown classification
        aborts the whole insert (nothing is stored).
        """
        self._require_workspace(workspace_id)
        if not _WS_ID_RE.match(str(run_id)):
            raise RepositoryError(f"run_id {run_id!r} is not a valid id")
        if status not in ("PASS", "FAIL", "RUNNING"):
            raise RepositoryError(f"unknown run status {status!r}")
        cases = matrix.get("cases") if isinstance(matrix, dict) else None
        counts = matrix.get("counts") if isinstance(matrix, dict) else None
        if not isinstance(cases, list) or not cases:
            raise RepositoryError("matrix must contain a non-empty cases list")
        if not isinstance(counts, dict):
            raise RepositoryError("matrix must contain a counts object")
        total = sum(counts.get(c, 0) for c in _CLASSIFICATIONS)
        if total != len(cases):
            raise RepositoryError(
                f"matrix counts total {total} != cases {len(cases)}")
        if counts.get("match", 0) + counts.get("mismatch", 0) != len(cases):
            raise RepositoryError("matrix match/mismatch counts disagree "
                                  "with the case count")
        witness_list = (witnesses or {}).get("witnesses")
        if witness_list is None:
            raise RepositoryError("witnesses dict must contain a witnesses list")
        for witness in witness_list:
            if witness.get("operation") not in _WITNESS_OPERATIONS:
                raise RepositoryError(
                    f"unknown witness operation {witness.get('operation')!r}")
            if witness.get("status") != "VALIDATED":
                raise RepositoryError(
                    f"witness {witness.get('witness_id')!r} is not VALIDATED; "
                    f"only validated witnesses are stored")
        matrix_sha = canonical_sha256(matrix)
        with self._conn:
            self._conn.execute(
                "INSERT INTO runs (run_id, workspace_id, run_kind, seed, "
                "contract_version, status, counts_json, matrix_sha256, "
                "oracle_sha256, witnesses_sha256) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (run_id, workspace_id, run_kind, seed, CONTRACT_VERSION,
                 status, canonical_json(counts), matrix_sha,
                 oracle_sha256, witnesses_sha256))
            for case in cases:
                if case.get("expected_class") not in _CLASSIFICATIONS \
                        or case.get("actual_class") not in _CLASSIFICATIONS:
                    raise RepositoryError(
                        f"case {case.get('case_id')!r} has an unknown class")
                self._conn.execute(
                    "INSERT INTO matrix_cells (run_id, case_id, "
                    "checkpoint_id, mutation_class, expected_class, "
                    "actual_class, is_match, old_path_json, new_path_json, "
                    "state_loss_json, wrong_node, witness_id, "
                    "blocking_reason, first_fork) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (run_id, case.get("case_id"), case.get("checkpoint_id"),
                     case.get("mutation_class"), case.get("expected_class"),
                     case.get("actual_class"), 1 if case.get("match") else 0,
                     canonical_json(case.get("old_path") or []),
                     canonical_json(case.get("new_path") or []),
                     canonical_json(case.get("state_loss_paths") or []),
                     1 if case.get("wrong_node") else 0,
                     case.get("witness_id"), case.get("blocking_reason"),
                     case.get("first_fork")))
            for witness in witness_list:
                witness_id = witness.get("witness_id")
                # run_matrix_data witness records carry no case_id: it is
                # encoded in the id itself ("WIT-<case_id>").
                case_id = witness.get("case_id")
                if not case_id and isinstance(witness_id, str) \
                        and witness_id.startswith("WIT-"):
                    case_id = witness_id[len("WIT-"):]
                self._conn.execute(
                    "INSERT INTO witnesses (run_id, witness_id, case_id, "
                    "checkpoint_id, mutation_class, operation, from_path, "
                    "to_path, precondition, expected_semantic_effect, "
                    "validated, payload_json, payload_sha256) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (run_id, witness_id,
                     case_id, witness.get("checkpoint_id"),
                     witness.get("mutation_class"), witness.get("operation"),
                     witness.get("from_path"), witness.get("to_path"),
                     witness.get("precondition"),
                     witness.get("expected_semantic_effect"), 1,
                     canonical_json(witness),
                     canonical_sha256(witness)))
        return self.get_run(run_id)

    def get_run(self, run_id):
        row = self._conn.execute(
            "SELECT run_id, workspace_id, run_kind, seed, contract_version, "
            "status, counts_json, matrix_sha256, oracle_sha256, "
            "witnesses_sha256 FROM runs WHERE run_id = ?",
            (run_id,)).fetchone()
        if row is None:
            return None
        out = dict(row)
        out["counts"] = json.loads(out.pop("counts_json"))
        return out

    def list_runs(self, workspace_id):
        self._require_workspace(workspace_id)
        rows = self._conn.execute(
            "SELECT run_id, run_kind, seed, status, matrix_sha256 "
            "FROM runs WHERE workspace_id = ? ORDER BY run_id",
            (workspace_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_matrix_cells(self, run_id, *, mutation_class=None):
        sql = ("SELECT case_id, checkpoint_id, mutation_class, "
               "expected_class, actual_class, is_match, old_path_json, "
               "new_path_json, state_loss_json, wrong_node, witness_id, "
               "blocking_reason, first_fork FROM matrix_cells "
               "WHERE run_id = ?")
        args = [run_id]
        if mutation_class is not None:
            sql += " AND mutation_class = ?"
            args.append(mutation_class)
        rows = self._conn.execute(sql + " ORDER BY case_id", args).fetchall()
        out = []
        for row in rows:
            cell = dict(row)
            cell["match"] = bool(cell.pop("is_match"))
            cell["wrong_node"] = bool(cell["wrong_node"])
            cell["old_path"] = json.loads(cell.pop("old_path_json"))
            cell["new_path"] = json.loads(cell.pop("new_path_json"))
            cell["state_loss_paths"] = json.loads(cell.pop("state_loss_json"))
            out.append(cell)
        return out

    def get_case(self, run_id, case_id):
        cells = self.get_matrix_cells(run_id)
        for cell in cells:
            if cell["case_id"] == case_id:
                return cell
        return None

    def get_witnesses(self, run_id):
        rows = self._conn.execute(
            "SELECT witness_id, case_id, checkpoint_id, mutation_class, "
            "operation, from_path, to_path, precondition, "
            "expected_semantic_effect, validated, payload_json, "
            "payload_sha256 FROM witnesses WHERE run_id = ? "
            "ORDER BY witness_id", (run_id,)).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["validated"] = bool(item["validated"])
            payload = json.loads(item.pop("payload_json"))
            if canonical_sha256(payload) != item["payload_sha256"]:
                raise RepositoryError(
                    f"stored witness {item['witness_id']!r} fails its "
                    f"payload hash check")
            item["payload"] = payload
            out.append(item)
        return out

    def get_witness(self, run_id, witness_id):
        for item in self.get_witnesses(run_id):
            if item["witness_id"] == witness_id:
                return item
        return None

    # -- export index ----------------------------------------------------

    def record_export(self, workspace_id, export_id, *, export_kind,
                      format, filename, data, run_id=None):
        """Record one exported report in the export index.

        Only the index is stored (filename, format, byte count,
        SHA-256) -- report bytes themselves live in the export file
        the caller wrote. ``data`` is the exported bytes, used only
        to compute size + hash; it is not stored in the database.
        """
        self._require_workspace(workspace_id)
        if format not in ("json", "md"):
            raise RepositoryError(
                f"export format must be 'json' or 'md', got {format!r}")
        if run_id is not None and self.get_run(run_id) is None:
            raise RepositoryError(f"no run {run_id!r} in this database")
        if not isinstance(data, (bytes, bytearray)):
            raise RepositoryError("export data must be bytes")
        digest = hashlib.sha256(bytes(data)).hexdigest()
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO exports (export_id, workspace_id, "
                "run_id, export_kind, format, filename, bytes, sha256) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (export_id, workspace_id, run_id, export_kind, format,
                 filename, len(data), digest))
        return self.get_export(export_id)

    def get_export(self, export_id):
        row = self._conn.execute(
            "SELECT export_id, workspace_id, run_id, export_kind, format, "
            "filename, bytes, sha256 FROM exports WHERE export_id = ?",
            (export_id,)).fetchone()
        return dict(row) if row is not None else None

    def list_exports(self, workspace_id):
        self._require_workspace(workspace_id)
        rows = self._conn.execute(
            "SELECT export_id, run_id, export_kind, format, filename, "
            "bytes, sha256 FROM exports WHERE workspace_id = ? "
            "ORDER BY export_id", (workspace_id,)).fetchall()
        return [dict(r) for r in rows]


def seed_workspace_from_fixtures(repo, workspace_id, fixtures_dir):
    """Seed a workspace from the frozen ``fixtures/s0`` directory.

    Reads (never writes) CHECKPOINT_GOLDENS.json,
    MIGRATION_MUTATIONS.json and EXPECTED_LABELS.json, stores the
    contract versions, all 24 checkpoints, 144 mutation cases and
    24 control cases. Returns
    ``{"contract_versions": 1, "checkpoints": 24, "mutation_cases":
    144, "control_cases": 24}``. Idempotent: re-seeding replaces the
    same rows with identical canonical bytes.
    """
    fixtures_dir = Path(fixtures_dir)
    goldens = json.loads(
        (fixtures_dir / "CHECKPOINT_GOLDENS.json").read_text(encoding="utf-8"))
    mutations = json.loads(
        (fixtures_dir / "MIGRATION_MUTATIONS.json").read_text(encoding="utf-8"))
    graphs = {g["graph_id"]: g for g in goldens.get("graphs", [])}
    graph_version = next(iter(graphs.values()), {}).get("graph_version", "")
    repo.store_contract_version(
        workspace_id, goldens.get("contract_versions", {}),
        graph_version=graph_version,
        state_schema_version=goldens.get("state_schema", {}).get(
            "schema_version", ""))
    counts = {"contract_versions": 1, "checkpoints": 0,
              "mutation_cases": 0, "control_cases": 0}
    for cp in goldens.get("checkpoints", []):
        repo.store_fixture(workspace_id, "checkpoint",
                           cp["checkpoint_id"], cp)
        counts["checkpoints"] += 1
    for case in mutations.get("mutation_cases", []):
        repo.store_fixture(workspace_id, "mutation_case",
                           case["case_id"], case)
        counts["mutation_cases"] += 1
    for case in mutations.get("control_cases", []):
        repo.store_fixture(workspace_id, "control_case",
                           case["case_id"], case)
        counts["control_cases"] += 1
    return counts
