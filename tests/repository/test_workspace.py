"""T009 workspace lifecycle tests: create / read / list / delete."""

from __future__ import annotations

import pytest

from resumematrix.repository import (
    Repository,
    RepositoryError,
    WorkspaceExistsError,
    WorkspaceNotFoundError,
)


def test_create_and_get_workspace(repo):
    created = repo.create_workspace("ws-a", "Alpha workspace")
    assert created["workspace_id"] == "ws-a"
    assert created["name"] == "Alpha workspace"
    assert created["contract_version"] == "resumematrix/v1"
    assert created["source"] == "fixtures/s0"
    assert repo.get_workspace("ws-a") == created
    assert repo.get_workspace("ws-missing") is None


def test_create_workspace_rejects_bad_ids_and_names(repo):
    for bad_id in ("", "has space", "ws/a", "-lead", "x" * 129):
        with pytest.raises(RepositoryError):
            repo.create_workspace(bad_id, "Name")
    for bad_name in ("", "x" * 257):
        with pytest.raises(RepositoryError):
            repo.create_workspace("ws-ok", bad_name)


def test_create_workspace_rejects_other_contract_versions(repo):
    with pytest.raises(RepositoryError, match="resumematrix/v1"):
        repo.create_workspace("ws-b", "B", contract_version="resumematrix/v2")


def test_duplicate_id_and_duplicate_name_rejected(repo):
    repo.create_workspace("ws-a", "Alpha")
    with pytest.raises(WorkspaceExistsError):
        repo.create_workspace("ws-a", "Different name")
    with pytest.raises(WorkspaceExistsError):
        repo.create_workspace("ws-b", "Alpha")


def test_list_workspaces_sorted(repo):
    repo.create_workspace("ws-z", "Zulu")
    repo.create_workspace("ws-a", "Alpha")
    assert [w["workspace_id"] for w in repo.list_workspaces()] == [
        "ws-a", "ws-z"]


def test_delete_missing_workspace_raises(repo):
    with pytest.raises(WorkspaceNotFoundError):
        repo.delete_workspace("ws-nope")


def test_delete_workspace_returns_counts_and_removes_it(repo, workspace):
    removed = repo.delete_workspace(workspace)
    assert removed == {"contract_versions": 0, "fixtures": 0, "runs": 0,
                       "matrix_cells": 0, "witnesses": 0, "exports": 0,
                       "workspaces": 1}
    assert repo.get_workspace(workspace) is None
    assert repo.list_workspaces() == []
    with pytest.raises(WorkspaceNotFoundError):
        repo.counts(workspace)


def test_workspace_survives_reopen(db_path):
    repo = Repository(db_path)
    repo.create_workspace("ws-persist", "Persistent")
    repo.close()
    repo2 = Repository(db_path)
    try:
        assert repo2.get_workspace("ws-persist")["name"] == "Persistent"
    finally:
        repo2.close()
