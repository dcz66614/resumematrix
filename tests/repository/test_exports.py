"""T009 export-index tests: index rows only, hash + size, cascade."""

from __future__ import annotations

import pytest

from resumematrix.repository import RepositoryError
from tests.repository.conftest import small_matrix


def test_record_and_list_exports(repo, workspace):
    data = b'{"cases": [], "counts": {}}'
    recorded = repo.record_export(
        workspace, "exp-1", export_kind="matrix", format="json",
        filename="matrix.json", data=data)
    assert recorded["bytes"] == len(data)
    assert len(recorded["sha256"]) == 64
    assert recorded["run_id"] is None
    assert repo.get_export("exp-1") == recorded
    assert repo.get_export("exp-missing") is None
    assert [e["export_id"] for e in repo.list_exports(workspace)] == ["exp-1"]


def test_export_with_run_link(repo, workspace):
    repo.store_matrix_run(workspace, "run-e", run_kind="test",
                          seed="s", matrix=small_matrix(),
                          oracle_sha256="0" * 64, witnesses_sha256="0" * 64,
                          witnesses={"witnesses": []})
    repo.record_export(workspace, "exp-2", export_kind="matrix",
                       format="md", filename="matrix.md",
                       data=b"# matrix\n", run_id="run-e")
    assert repo.get_export("exp-2")["run_id"] == "run-e"


def test_export_rejects_bad_format_unknown_run_and_non_bytes(repo, workspace):
    with pytest.raises(RepositoryError, match="format"):
        repo.record_export(workspace, "exp-bad", export_kind="matrix",
                           format="pdf", filename="x.pdf", data=b"x")
    with pytest.raises(RepositoryError, match="no run"):
        repo.record_export(workspace, "exp-bad2", export_kind="matrix",
                           format="json", filename="x.json", data=b"x",
                           run_id="run-nope")
    with pytest.raises(RepositoryError, match="bytes"):
        repo.record_export(workspace, "exp-bad3", export_kind="matrix",
                           format="json", filename="x.json", data="{not bytes}")


def test_export_index_hash_matches_bytes(repo, workspace):
    import hashlib
    data = b"# ResumeMatrix\n\n168 cases.\n"
    repo.record_export(workspace, "exp-3", export_kind="report",
                       format="md", filename="report.md", data=data)
    assert repo.get_export("exp-3")["sha256"] == hashlib.sha256(data).hexdigest()


def test_exports_vanish_with_workspace(repo, workspace):
    repo.record_export(workspace, "exp-4", export_kind="matrix",
                       format="json", filename="m.json", data=b"{}")
    assert len(repo.list_exports(workspace)) == 1
    repo.delete_workspace(workspace)
    assert repo._conn.execute("SELECT COUNT(*) FROM exports").fetchone()[0] == 0
