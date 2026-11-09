"""T009 fixture + contract-version tests, incl. the synthetic-only guard."""

from __future__ import annotations

import pytest

from resumematrix.repository import RepositoryError, seed_workspace_from_fixtures
from tests.repository.conftest import FIXTURES_DIR, load_fixture_json


def test_store_and_read_checkpoint_round_trips(repo, workspace):
    goldens = load_fixture_json("CHECKPOINT_GOLDENS.json")
    cp = goldens["checkpoints"][0]
    stored = repo.store_fixture(workspace, "checkpoint",
                                cp["checkpoint_id"], cp)
    assert stored["fixture_id"] == cp["checkpoint_id"]
    assert len(stored["payload_sha256"]) == 64
    back = repo.get_fixture(workspace, "checkpoint", cp["checkpoint_id"])
    assert back["payload"] == cp
    # Canonical bytes are deterministic: re-storing changes nothing.
    repo.store_fixture(workspace, "checkpoint", cp["checkpoint_id"], cp)
    assert repo.get_fixture(workspace, "checkpoint",
                            cp["checkpoint_id"])["payload_sha256"] == \
        stored["payload_sha256"]


def test_store_fixture_rejects_unknown_workspace(repo):
    with pytest.raises(Exception, match="no workspace"):
        repo.store_fixture("ws-missing", "checkpoint", "CP-G01-P01",
                           {"checkpoint_id": "CP-G01-P01",
                            "contract_version": "resumematrix/v1"})


def test_store_fixture_rejects_bad_kind(repo, workspace):
    with pytest.raises(RepositoryError, match="fixture_kind"):
        repo.store_fixture(workspace, "real_session", "x", {})


def test_synthetic_guard_rejects_real_session_markers(repo, workspace):
    base = {"checkpoint_id": "CP-G01-P01",
            "contract_version": "resumematrix/v1"}
    for bad in (
            {"user_id": "u-123"},
            {"session_token": "abc"},
            {"api_key": "sk-live"},
            {"nested": {"email": "someone@example.com"}},
            {"pending_action": {"password": "hunter2"}},
    ):
        payload = dict(base)
        payload.update(bad)
        with pytest.raises(RepositoryError, match="non-synthetic"):
            repo.store_fixture(workspace, "checkpoint", "CP-G01-P01", payload)
    # Nothing was stored for any rejected payload.
    assert repo.list_fixtures(workspace) == []


def test_synthetic_guard_rejects_wrong_contract_and_bad_ids(repo, workspace):
    with pytest.raises(RepositoryError, match="contract_version"):
        repo.store_fixture(workspace, "checkpoint", "CP-G01-P01",
                           {"checkpoint_id": "CP-G01-P01",
                            "contract_version": "resumematrix/v2"})
    with pytest.raises(RepositoryError, match="not a synthetic"):
        repo.store_fixture(workspace, "checkpoint", "REAL-SESSION-1",
                           {"checkpoint_id": "REAL-SESSION-1",
                            "contract_version": "resumematrix/v1"})
    with pytest.raises(RepositoryError, match="not a synthetic"):
        repo.store_fixture(workspace, "mutation_case", "CASE-REAL-1",
                           {"case_id": "CASE-REAL-1",
                            "contract_version": "resumematrix/v1"})
    assert repo.list_fixtures(workspace) == []


def test_seed_from_frozen_fixtures(repo, workspace):
    counts = seed_workspace_from_fixtures(repo, workspace, FIXTURES_DIR)
    assert counts == {"contract_versions": 1, "checkpoints": 24,
                      "mutation_cases": 144, "control_cases": 24}
    assert len(repo.list_fixtures(workspace, "checkpoint")) == 24
    assert len(repo.list_fixtures(workspace, "mutation_case")) == 144
    assert len(repo.list_fixtures(workspace, "control_case")) == 24
    # Re-seeding is idempotent: same rows, same hashes.
    assert seed_workspace_from_fixtures(repo, workspace, FIXTURES_DIR) == counts
    assert len(repo.list_fixtures(workspace)) == 192
    # Spot-check one stored payload equals the frozen file content.
    goldens = load_fixture_json("CHECKPOINT_GOLDENS.json")
    cp = goldens["checkpoints"][5]
    assert repo.get_fixture(workspace, "checkpoint",
                            cp["checkpoint_id"])["payload"] == cp
    mutations = load_fixture_json("MIGRATION_MUTATIONS.json")
    case = mutations["mutation_cases"][0]
    assert repo.get_fixture(workspace, "mutation_case",
                            case["case_id"])["payload"] == case


def test_contract_version_round_trip(repo, workspace):
    goldens = load_fixture_json("CHECKPOINT_GOLDENS.json")
    stored = repo.store_contract_version(
        workspace, goldens["contract_versions"],
        graph_version="1.0.0", state_schema_version="1.0.0")
    assert stored["graph_version"] == "1.0.0"
    assert stored["state_schema_version"] == "1.0.0"
    assert stored["versions"] == goldens["contract_versions"]
    assert len(stored["payload_sha256"]) == 64
    assert repo.get_contract_version(workspace)["versions"] == \
        goldens["contract_versions"]


def test_get_missing_fixture_returns_none(repo, workspace):
    assert repo.get_fixture(workspace, "checkpoint", "CP-G01-P01") is None
    assert repo.get_contract_version(workspace) is None
