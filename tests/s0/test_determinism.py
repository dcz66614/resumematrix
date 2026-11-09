"""Canonical-hash + 100-run determinism tests (T003)."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
from resumematrix import cli as cli_mod  # noqa: E402

FIXTURES = ROOT / "fixtures" / "s0"


def test_canonical_hash_matches_documented_example():
    value = {
        "case_id": "CASE-CP-G01-P04-M05",
        "classification": "MIGRATION_REQUIRED",
        "new_path": ["tool.find_item", "task.finalize", "terminal"],
        "old_path": ["tool.lookup", "task.finalize", "terminal"],
        "state_loss_paths": [],
        "wrong_recovery_node": False,
    }
    assert cli_mod.canonical_sha256(value) == (
        "987d253305a4c631b47508c00db69d453cf3e22c7d2da552359b072301ea5c61")


def test_canonical_hash_drops_excluded_metadata_keys():
    base = {"case_id": "X", "classification": "COMPATIBLE"}
    with_meta = dict(base, created_at="2026-11-08T00:00:00Z", pid=123)
    assert cli_mod.canonical_sha256(base) == cli_mod.canonical_sha256(with_meta)
    assert cli_mod.canonical_bytes({"a": 1, "b": 2}) == b'{"a":1,"b":2}'


def test_canonical_hash_rejects_uuid_and_absolute_path():
    with pytest.raises(ValueError):
        cli_mod.canonical_sha256({"run_id": "123e4567-e89b-12d3-a456-426614174000"})
    with pytest.raises(ValueError):
        cli_mod.canonical_sha256({"path": "/home/hatch/workspace/x.json"})
    with pytest.raises(ValueError):
        cli_mod.canonical_sha256({"v": float("nan")})


def test_repeat_100_runs_identical_hashes():
    (first, repeat_info) = cli_mod._repeat_hashes(FIXTURES, 100)
    assert repeat_info["runs"] == 100
    assert repeat_info["all_identical"] is True
    assert repeat_info["distinct_hash_counts"] == {
        "compatibility_matrix_sha256": 1,
        "oracle_comparison_sha256": 1,
        "migration_witnesses_sha256": 1}
    matrix, comparison, witnesses = first
    metrics = cli_mod.compute_metrics(matrix, comparison, witnesses, repeat_info)
    assert metrics["verdict"] == "PASS"
    assert metrics["gates"]["repeat_hash"]["passed"] is True
    # Hashes recorded in the repeat info are the canonical hashes.
    assert repeat_info["hashes"]["compatibility_matrix_sha256"] == \
        cli_mod.canonical_sha256(matrix)
