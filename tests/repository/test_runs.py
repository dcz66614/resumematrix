"""T009 run / matrix / witness storage tests (incl. one real S0 run)."""

from __future__ import annotations

import pytest

from resumematrix.cli import canonical_sha256, load_s0_fixtures, run_matrix_data
from resumematrix.repository import RepositoryError, canonical_sha256 as repo_sha
from tests.repository.conftest import (
    FIXTURES_DIR,
    small_matrix,
    small_witnesses,
)


def test_store_small_matrix_run(repo, workspace):
    matrix = small_matrix()
    run = repo.store_matrix_run(
        workspace, "run-small", run_kind="test-matrix",
        seed="P019-RESUMEMATRIX-S0-2026-01", matrix=matrix,
        oracle_sha256="0" * 64, witnesses_sha256="1" * 64,
        witnesses={"witnesses": []})
    assert run["run_id"] == "run-small"
    assert run["status"] == "PASS"
    assert run["counts"] == matrix["counts"]
    assert run["matrix_sha256"] == repo_sha(matrix)
    cells = repo.get_matrix_cells("run-small")
    assert len(cells) == 2
    assert cells[0]["case_id"] == "CASE-CP-G01-P01-M01"
    assert cells[0]["match"] is True
    assert cells[1]["actual_class"] == "INCOMPATIBLE"
    assert cells[1]["blocking_reason"] == "node deleted"
    assert cells[1]["first_fork"] == "b"
    assert repo.get_case("run-small", "CASE-CP-G01-P01-M02")["wrong_node"] is False
    assert repo.get_case("run-small", "CASE-NOPE") is None
    assert repo.list_runs(workspace)[0]["run_id"] == "run-small"


def test_store_run_rejects_counts_mismatch(repo, workspace):
    matrix = small_matrix()
    matrix["counts"] = dict(matrix["counts"], COMPATIBLE=2)  # total 3 != 2 cells
    with pytest.raises(RepositoryError, match="counts total"):
        repo.store_matrix_run(workspace, "run-bad", run_kind="test",
                              seed="s", matrix=matrix, oracle_sha256="0" * 64,
                              witnesses_sha256="0" * 64,
                              witnesses={"witnesses": []})
    assert repo.get_run("run-bad") is None  # atomic: nothing stored


def test_store_run_rejects_unknown_class_and_unvalidated_witness(repo, workspace):
    matrix = small_matrix()
    matrix["cases"][0]["actual_class"] = "MAYBE"
    with pytest.raises(RepositoryError, match="unknown class"):
        repo.store_matrix_run(workspace, "run-bad2", run_kind="test",
                              seed="s", matrix=matrix, oracle_sha256="0" * 64,
                              witnesses_sha256="0" * 64,
                              witnesses={"witnesses": []})
    matrix = small_matrix()
    bad_witnesses = small_witnesses()
    bad_witnesses["witnesses"][0]["status"] = "UNVALIDATED"
    with pytest.raises(RepositoryError, match="not VALIDATED"):
        repo.store_matrix_run(workspace, "run-bad3", run_kind="test",
                              seed="s", matrix=matrix, oracle_sha256="0" * 64,
                              witnesses_sha256="0" * 64,
                              witnesses=bad_witnesses)
    assert repo.list_runs(workspace) == []


def test_store_run_with_validated_witness(repo, workspace):
    # The 2-cell matrix has no MIGRATION_REQUIRED case; the witness is
    # stored alongside it and must round-trip with its payload hash.
    matrix = small_matrix()
    matrix["cases"].append(
        {"case_id": "CASE-CP-G01-P01-M03", "checkpoint_id": "CP-G01-P01",
         "mutation_class": "M03_STATE_KEY_RENAME",
         "expected_class": "MIGRATION_REQUIRED",
         "actual_class": "MIGRATION_REQUIRED", "match": True,
         "old_path": ["a"], "new_path": ["a"], "state_loss_paths": [],
         "wrong_node": False,
         "witness_id": "WIT-CASE-CP-G01-P01-M03",
         "blocking_reason": None, "first_fork": None})
    matrix["counts"] = {"COMPATIBLE": 1, "MIGRATION_REQUIRED": 1,
                        "INCOMPATIBLE": 1, "UNVERIFIABLE": 0,
                        "match": 3, "mismatch": 0}
    repo.store_matrix_run(workspace, "run-wit", run_kind="test",
                          seed="P019-RESUMEMATRIX-S0-2026-01",
                          matrix=matrix, oracle_sha256="0" * 64,
                          witnesses_sha256="1" * 64,
                          witnesses=small_witnesses())
    stored = repo.get_witnesses("run-wit")
    assert len(stored) == 1
    assert stored[0]["witness_id"] == "WIT-CASE-CP-G01-P01-M03"
    assert stored[0]["operation"] == "map_state_key"
    assert stored[0]["validated"] is True
    assert stored[0]["payload"]["operation"] == "map_state_key"
    assert repo.get_witness("run-wit", "WIT-CASE-CP-G01-P01-M03") is not None
    assert repo.get_witness("run-wit", "WIT-NOPE") is None
    assert repo.get_matrix_cells("run-wit", mutation_class="M03_STATE_KEY_RENAME")[0]["witness_id"] == "WIT-CASE-CP-G01-P01-M03"


@pytest.fixture(scope="module")
def real_matrix():
    """One real S0 matrix run (168 cases), computed once per module."""
    goldens, mutations, labels_doc = load_s0_fixtures(FIXTURES_DIR)
    matrix, comparison, witnesses, _rows = run_matrix_data(
        goldens, mutations, labels_doc)
    return matrix, comparison, witnesses


def test_store_real_s0_run(repo, workspace, real_matrix):
    matrix, comparison, witnesses = real_matrix
    run = repo.store_matrix_run(
        workspace, "run-s0", run_kind="s0-matrix",
        seed="P019-RESUMEMATRIX-S0-2026-01", matrix=matrix,
        oracle_sha256=canonical_sha256(comparison),
        witnesses_sha256=canonical_sha256(witnesses),
        witnesses=witnesses)
    assert run["counts"] == {"COMPATIBLE": 72, "MIGRATION_REQUIRED": 48,
                             "INCOMPATIBLE": 48, "UNVERIFIABLE": 0,
                             "match": 168, "mismatch": 0}
    assert run["matrix_sha256"] == canonical_sha256(matrix)
    assert run["oracle_sha256"] == canonical_sha256(comparison)
    assert run["witnesses_sha256"] == canonical_sha256(witnesses)
    cells = repo.get_matrix_cells("run-s0")
    assert len(cells) == 168
    assert len(repo.get_matrix_cells("run-s0", mutation_class="M03_STATE_KEY_RENAME")) == 24
    stored_witnesses = repo.get_witnesses("run-s0")
    assert len(stored_witnesses) == 48
    assert all(w["validated"] for w in stored_witnesses)
    assert all(w["payload"]["status"] == "VALIDATED"
               for w in stored_witnesses)
    # Every MIGRATION_REQUIRED cell points at a stored witness.
    mr_cells = [c for c in cells if c["actual_class"] == "MIGRATION_REQUIRED"]
    assert len(mr_cells) == 48
    witness_ids = {w["witness_id"] for w in stored_witnesses}
    assert {c["witness_id"] for c in mr_cells} == witness_ids
    # Spot-check one cell against the in-memory matrix row.
    row = next(c for c in matrix["cases"]
               if c["case_id"] == "CASE-CP-G01-P01-M01")
    assert repo.get_case("run-s0", "CASE-CP-G01-P01-M01")["old_path"] == \
        row["old_path"]
