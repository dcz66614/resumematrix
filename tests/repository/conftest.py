"""Shared fixtures for T009 repository tests (all temp files)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from resumematrix.repository import Repository

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "fixtures" / "s0"


@pytest.fixture()
def db_path(tmp_path):
    return tmp_path / "test.sqlite3"


@pytest.fixture()
def repo(db_path):
    with Repository(db_path) as repository:
        yield repository


@pytest.fixture()
def workspace(repo):
    repo.create_workspace("ws-1", "Test workspace")
    return "ws-1"


def load_fixture_json(name):
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def small_matrix():
    """A 2-cell matrix + counts, for fast validation tests."""
    cases = [
        {"case_id": "CASE-CP-G01-P01-M01", "checkpoint_id": "CP-G01-P01",
         "mutation_class": "M01_NODE_RENAME", "expected_class": "COMPATIBLE",
         "actual_class": "COMPATIBLE", "match": True,
         "old_path": ["a", "b"], "new_path": ["a", "b"],
         "state_loss_paths": [], "wrong_node": False,
         "witness_id": None, "blocking_reason": None, "first_fork": None},
        {"case_id": "CASE-CP-G01-P01-M02", "checkpoint_id": "CP-G01-P01",
         "mutation_class": "M02_NODE_DELETE", "expected_class": "INCOMPATIBLE",
         "actual_class": "INCOMPATIBLE", "match": True,
         "old_path": ["a", "b"], "new_path": ["a"],
         "state_loss_paths": [], "wrong_node": False,
         "witness_id": None, "blocking_reason": "node deleted",
         "first_fork": "b"},
    ]
    counts = {"COMPATIBLE": 1, "MIGRATION_REQUIRED": 0, "INCOMPATIBLE": 1,
              "UNVERIFIABLE": 0, "match": 2, "mismatch": 0}
    return {"seed": "P019-RESUMEMATRIX-S0-2026-01",
            "contract_version": "resumematrix/v1",
            "cases": cases, "counts": counts}


def small_witnesses():
    witness = {
        "witness_id": "WIT-CASE-CP-G01-P01-M03",
        "checkpoint_id": "CP-G01-P01",
        "mutation_class": "M03_STATE_KEY_RENAME",
        "case_id": "CASE-CP-G01-P01-M03",
        "operation": "map_state_key",
        "from_path": "$.state.lookup_key",
        "to_path": "$.state.lookup_key_v2",
        "precondition": "old value preserved under the new key (mapping declared)",
        "expected_semantic_effect": "Reads on the resume path resolve to the preserved value.",
        "status": "VALIDATED",
    }
    return {"seed": "P019-RESUMEMATRIX-S0-2026-01",
            "contract_version": "resumematrix/v1",
            "witnesses": [witness]}
