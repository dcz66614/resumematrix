"""T009 cascade-delete proof: deleting a workspace leaves no data behind."""

from __future__ import annotations

import pytest

from resumematrix.repository import (
    WorkspaceNotFoundError,
    delete_database_file,
    seed_workspace_from_fixtures,
)
from resumematrix.cli import canonical_sha256, load_s0_fixtures, run_matrix_data
from tests.repository.conftest import FIXTURES_DIR, small_matrix


def _seed_full_workspace(repo, workspace_id):
    """Workspace with fixtures + a run + witnesses + export rows."""
    repo.create_workspace(workspace_id, f"Workspace {workspace_id}")
    seed_workspace_from_fixtures(repo, workspace_id, FIXTURES_DIR)
    goldens, mutations, labels_doc = load_s0_fixtures(FIXTURES_DIR)
    matrix, comparison, witnesses, _rows = run_matrix_data(
        goldens, mutations, labels_doc)
    repo.store_matrix_run(
        workspace_id, f"run-{workspace_id}", run_kind="s0-matrix",
        seed="P019-RESUMEMATRIX-S0-2026-01", matrix=matrix,
        oracle_sha256=canonical_sha256(comparison),
        witnesses_sha256=canonical_sha256(witnesses), witnesses=witnesses)
    repo.record_export(workspace_id, f"exp-{workspace_id}-json",
                       export_kind="matrix", format="json",
                       filename="matrix.json", data=b'{"cases": []}',
                       run_id=f"run-{workspace_id}")
    repo.record_export(workspace_id, f"exp-{workspace_id}-md",
                       export_kind="matrix", format="md",
                       filename="matrix.md", data=b"# matrix\n")
    return matrix


def test_delete_workspace_cascades_everything(repo):
    _seed_full_workspace(repo, "ws-full")
    before = repo.counts("ws-full")
    assert before == {"contract_versions": 1, "fixtures": 192, "runs": 1,
                      "matrix_cells": 168, "witnesses": 48, "exports": 2,
                      "workspaces": 1}
    removed = repo.delete_workspace("ws-full")
    assert removed == before
    # Direct SQL: no row in ANY child table references the workspace.
    assert repo._conn.execute(
        "SELECT COUNT(*) FROM contract_versions WHERE workspace_id = 'ws-full'"
    ).fetchone()[0] == 0
    assert repo._conn.execute(
        "SELECT COUNT(*) FROM fixtures WHERE workspace_id = 'ws-full'"
    ).fetchone()[0] == 0
    assert repo._conn.execute(
        "SELECT COUNT(*) FROM runs WHERE workspace_id = 'ws-full'"
    ).fetchone()[0] == 0
    assert repo._conn.execute(
        "SELECT COUNT(*) FROM matrix_cells").fetchone()[0] == 0
    assert repo._conn.execute(
        "SELECT COUNT(*) FROM witnesses").fetchone()[0] == 0
    assert repo._conn.execute(
        "SELECT COUNT(*) FROM exports WHERE workspace_id = 'ws-full'"
    ).fetchone()[0] == 0
    assert repo.get_workspace("ws-full") is None
    assert repo.get_run("run-ws-full") is None
    assert repo.get_matrix_cells("run-ws-full") == []
    assert repo.get_witnesses("run-ws-full") == []
    with pytest.raises(WorkspaceNotFoundError):
        repo.delete_workspace("ws-full")


def test_delete_one_workspace_leaves_sibling_untouched(repo):
    _seed_full_workspace(repo, "ws-keep")
    repo.create_workspace("ws-drop", "Drop me")
    repo.store_fixture("ws-drop", "checkpoint", "CP-G01-P01",
                       {"checkpoint_id": "CP-G01-P01",
                        "contract_version": "resumematrix/v1"})
    repo.delete_workspace("ws-drop")
    kept = repo.counts("ws-keep")
    assert kept["fixtures"] == 192
    assert kept["matrix_cells"] == 168
    assert kept["witnesses"] == 48
    assert repo.get_workspace("ws-keep") is not None


def test_delete_database_file_removes_everything(db_path):
    from resumematrix.repository import Repository as Repo
    r = Repo(db_path)
    r.create_workspace("ws-x", "X")
    r.close()
    assert db_path.is_file()
    assert delete_database_file(db_path) is True
    assert not db_path.exists()
    assert delete_database_file(db_path) is False
    # A fresh database on the same path starts empty.
    r2 = Repo(db_path)
    try:
        assert r2.list_workspaces() == []
    finally:
        r2.close()
