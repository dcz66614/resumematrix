"""P019 T009 -- SQLite persistence and workspace lifecycle.

Local SQLite only: workspaces, frozen contract versions, synthetic
fixtures, analysis runs (matrix cells + validated witnesses) and an
export index. Deleting a workspace cascades to all of its data.
See ``repository.py`` and ``migrations.py``.
"""

from __future__ import annotations

from .migrations import MigrationError, apply_migrations
from .repository import (
    CONTRACT_VERSION,
    FIXTURE_KINDS,
    MAX_PAYLOAD_BYTES,
    Repository,
    RepositoryError,
    WorkspaceExistsError,
    WorkspaceNotFoundError,
    assert_synthetic,
    canonical_json,
    canonical_sha256,
    delete_database_file,
    seed_workspace_from_fixtures,
)

__all__ = [
    "CONTRACT_VERSION",
    "FIXTURE_KINDS",
    "MAX_PAYLOAD_BYTES",
    "MigrationError",
    "Repository",
    "RepositoryError",
    "WorkspaceExistsError",
    "WorkspaceNotFoundError",
    "apply_migrations",
    "assert_synthetic",
    "canonical_json",
    "canonical_sha256",
    "delete_database_file",
    "seed_workspace_from_fixtures",
]
