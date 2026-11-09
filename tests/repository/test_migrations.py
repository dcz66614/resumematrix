"""T009 migration tests: ordered, idempotent, tamper-evident, atomic."""

from __future__ import annotations

import sqlite3

import pytest

from resumematrix.repository import Repository, apply_migrations
from resumematrix.repository.migrations import MigrationError


def test_fresh_db_applies_001_and_logs_it(db_path):
    repo = Repository(db_path)
    try:
        applied = repo.applied_migrations()
        assert len(applied) == 1
        assert applied[0]["version"] == 1
        assert applied[0]["name"] == "initial"
        assert len(applied[0]["sha256"]) == 64
        # All T009 tables exist.
        tables = {r[0] for r in repo._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        for expected in ("schema_migrations", "workspaces",
                         "contract_versions", "fixtures", "runs",
                         "matrix_cells", "witnesses", "exports"):
            assert expected in tables
    finally:
        repo.close()


def test_reopen_is_idempotent(db_path):
    repo = Repository(db_path)
    repo.close()
    repo2 = Repository(db_path)
    try:
        assert repo2.migrate() == []
        assert len(repo2.applied_migrations()) == 1
    finally:
        repo2.close()


def test_apply_migrations_returns_new_versions_only(db_path):
    conn = sqlite3.connect(str(db_path))
    try:
        assert apply_migrations(conn) == [1]
        assert apply_migrations(conn) == []
    finally:
        conn.close()


def test_foreign_keys_enforced(db_path):
    repo = Repository(db_path)
    try:
        assert repo._conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            with repo._conn:
                repo._conn.execute(
                    "INSERT INTO fixtures (workspace_id, fixture_kind, "
                    "fixture_id, payload_json, payload_sha256) "
                    "VALUES ('no-such-ws', 'checkpoint', 'CP-G01-P01', "
                    "'{}', '00')")
    finally:
        repo.close()


def test_tampered_migration_is_refused(tmp_path):
    import shutil
    from pathlib import Path
    migrations = tmp_path / "migrations"
    shutil.copytree(Path(__file__).resolve().parents[2] / "migrations",
                    migrations)
    db = tmp_path / "t.sqlite3"
    conn = sqlite3.connect(str(db))
    try:
        assert apply_migrations(conn, migrations) == [1]
    finally:
        conn.close()
    # Tamper with the applied file: re-running must refuse, not re-apply.
    target = migrations / "001_initial.sql"
    target.write_text(target.read_text(encoding="utf-8") + "\n-- tampered\n",
                      encoding="utf-8")
    conn = sqlite3.connect(str(db))
    try:
        with pytest.raises(MigrationError, match="changed after being applied"):
            apply_migrations(conn, migrations)
        # The recorded hash is untouched.
        row = conn.execute(
            "SELECT sha256 FROM schema_migrations WHERE version = 1"
        ).fetchone()
        assert row is not None and len(row[0]) == 64
    finally:
        conn.close()


def test_failing_migration_rolls_back(tmp_path):
    bad_dir = tmp_path / "migrations"
    bad_dir.mkdir()
    (bad_dir / "001_initial.sql").write_text(
        "CREATE TABLE t1 (id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    (bad_dir / "002_broken.sql").write_text(
        "CREATE TABLE t2 (id INTEGER PRIMARY KEY);\nTHIS IS NOT SQL;\n",
        encoding="utf-8")
    db = tmp_path / "t.sqlite3"
    conn = sqlite3.connect(str(db))
    try:
        with pytest.raises(MigrationError, match="002_broken.*rolled back"):
            apply_migrations(conn, bad_dir)
        # 001 stayed applied; 002 left nothing behind (no t2 table).
        assert conn.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall() == [(1,)]
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert "t1" in tables
        assert "t2" not in tables
    finally:
        conn.close()


def test_missing_migrations_dir_raises(tmp_path):
    conn = sqlite3.connect(str(tmp_path / "t.sqlite3"))
    try:
        with pytest.raises(MigrationError, match="not found"):
            apply_migrations(conn, tmp_path / "no-such-dir")
    finally:
        conn.close()
