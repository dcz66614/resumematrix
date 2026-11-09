"""Versioned SQLite migrations for P019 T009.

Each migration is one ``NNN_name.sql`` file in ``migrations/``
(sibling of the repository root). Rules:

* Files apply in numeric order, each inside its own transaction:
  a failing migration rolls back completely and raises
  :class:`MigrationError`; no partial schema is ever left behind.
* A migration that already ran is skipped -- but only when the
  file's current SHA-256 matches the hash recorded in
  ``schema_migrations``. A changed file for an applied version is
  tampering, not an upgrade: it raises ``MigrationError`` instead
  of re-applying.
* ``schema_migrations`` itself is created by the runner (not by a
  migration file), so a fresh database always has a place to record
  what ran.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from pathlib import Path

__all__ = ["MigrationError", "apply_migrations", "default_migrations_dir"]

_FILENAME_RE = re.compile(r"^(\d+)_([A-Za-z0-9_]+)\.sql$")


class MigrationError(Exception):
    """A migration file is missing, malformed, tampered or failed."""


def default_migrations_dir():
    """The ``migrations/`` directory at the repository root."""
    return Path(__file__).resolve().parents[3] / "migrations"


def _migration_files(migrations_dir):
    migrations_dir = Path(migrations_dir)
    if not migrations_dir.is_dir():
        raise MigrationError(
            f"migrations directory not found: {migrations_dir}")
    files = []
    for path in sorted(migrations_dir.iterdir()):
        match = _FILENAME_RE.match(path.name)
        if path.is_file() and match:
            files.append((int(match.group(1)), match.group(2), path))
    files.sort(key=lambda item: item[0])
    versions = [v for v, _, _ in files]
    if len(set(versions)) != len(versions):
        raise MigrationError("duplicate migration version numbers")
    return files


def _split_statements(sql):
    """Split SQL text into individual statements.

    ``sqlite3.executescript`` implicitly commits before running, so
    a mid-file failure would leave earlier statements applied -- not
    atomic. Splitting and executing statement-by-statement inside
    one ``with conn`` block keeps a migration all-or-nothing.
    """
    statements = []
    buffer = ""
    for line in sql.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            text = buffer.strip()
            if text:
                statements.append(text)
            buffer = ""
    tail = buffer.strip()
    if tail:
        statements.append(tail)
    return statements


def apply_migrations(conn, migrations_dir=None):
    """Apply pending migrations to an open SQLite connection.

    Returns the list of newly applied version numbers (``[]`` when
    the database is already up to date -- re-running is safe).
    ``PRAGMA foreign_keys = ON`` is enforced first: a database
    whose child tables cannot cascade is not a valid T009 store.
    """
    if migrations_dir is None:
        migrations_dir = default_migrations_dir()
    files = _migration_files(migrations_dir)
    if not files:
        raise MigrationError(f"no migration files in {migrations_dir}")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, name TEXT NOT NULL, "
        "sha256 TEXT NOT NULL)")
    applied = {
        row[0]: (row[1], row[2])
        for row in conn.execute(
            "SELECT version, name, sha256 FROM schema_migrations")}
    newly_applied = []
    for version, name, path in files:
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if version in applied:
            old_name, old_digest = applied[version]
            if old_name != name or old_digest != digest:
                raise MigrationError(
                    f"migration {version:03d}_{name} changed after being "
                    f"applied (recorded sha256 {old_digest[:16]}..., "
                    f"current {digest[:16]}...); refusing to re-apply")
            continue
        sql = raw.decode("utf-8")
        # Explicit transaction management: with the default
        # isolation_level, sqlite3 implicitly commits before DDL
        # statements, so a mid-migration failure would leave earlier
        # statements applied. With isolation_level=None (autocommit)
        # plus an explicit BEGIN, SQLite's own transactional DDL
        # makes the whole migration all-or-nothing.
        old_isolation = conn.isolation_level
        try:
            conn.isolation_level = None
            conn.execute("BEGIN")
            try:
                for statement in _split_statements(sql):
                    conn.execute(statement)
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, sha256) "
                    "VALUES (?, ?, ?)", (version, name, digest))
                conn.execute("COMMIT")
            except sqlite3.Error:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise
        except sqlite3.Error as exc:
            raise MigrationError(
                f"migration {version:03d}_{name} failed and was rolled "
                f"back: {exc}") from exc
        finally:
            conn.isolation_level = old_isolation
        newly_applied.append(version)
    return newly_applied
