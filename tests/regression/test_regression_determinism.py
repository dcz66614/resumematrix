"""T011 regression: determinism.

The 100-run repeat gate is re-run here in-process (one matrix run
takes ~0.1s). Hashes must be identical across all 100 runs and equal
to the frozen S0 hashes. Report rendering must be byte-identical on
repeat. No timestamps, UUIDs or absolute paths may leak into the
canonical hash inputs.
"""
import copy

import pytest

from resumematrix import cli as cli_mod
from resumematrix.report import render_json, render_markdown

from tests.regression.conftest import EXPECTED_HASHES, ROOT, fresh_matrix


def test_repeat_100_runs_identical_hashes(s0_data):
    (_first, repeat_info) = cli_mod._repeat_hashes(
        ROOT / "fixtures" / "s0", 100)
    assert repeat_info["runs"] == 100
    assert repeat_info["all_identical"] is True
    assert repeat_info["distinct_hash_counts"] == {
        "compatibility_matrix_sha256": 1,
        "oracle_comparison_sha256": 1,
        "migration_witnesses_sha256": 1,
    }
    assert repeat_info["hashes"]["compatibility_matrix_sha256"] == \
        EXPECTED_HASHES["compatibility_matrix_sha256"]
    assert repeat_info["hashes"]["oracle_comparison_sha256"] == \
        EXPECTED_HASHES["oracle_comparison_sha256"]
    assert repeat_info["hashes"]["migration_witnesses_sha256"] == \
        EXPECTED_HASHES["migration_witnesses_sha256"]
    assert len(repeat_info["per_run"]) == 100
    assert all(r["compatibility_matrix_sha256"]
               == EXPECTED_HASHES["compatibility_matrix_sha256"]
               for r in repeat_info["per_run"])


def test_two_matrix_runs_byte_identical(s0_data):
    matrix1, comparison1, witnesses1, _ = fresh_matrix(s0_data)
    matrix2, comparison2, witnesses2, _ = fresh_matrix(s0_data)
    assert cli_mod.canonical_bytes(matrix1) == cli_mod.canonical_bytes(matrix2)
    assert cli_mod.canonical_bytes(comparison1) == \
        cli_mod.canonical_bytes(comparison2)
    assert cli_mod.canonical_bytes(witnesses1) == \
        cli_mod.canonical_bytes(witnesses2)


def test_report_rendering_is_deterministic(s0_data, tmp_path):
    """Same report dict rendered twice gives identical bytes (JSON
    and Markdown). Covers the T010 export path at the render layer;
    the CLI-level byte-identical re-export is covered by
    tests/cli/test_batch_cli.py."""
    from resumematrix.report import build_report

    matrix, comparison, witnesses, rows = fresh_matrix(s0_data)
    hashes = {
        "compatibility_matrix_sha256":
            cli_mod.canonical_sha256(matrix),
        "oracle_comparison_sha256":
            cli_mod.canonical_sha256(comparison),
        "migration_witnesses_sha256":
            cli_mod.canonical_sha256(witnesses),
    }
    report = build_report(
        run_id="t011-determinism", workspace_id=None, matrix=matrix,
        comparison=comparison, witnesses=witnesses, hashes=hashes,
        determinism={"runs": 2, "all_identical": True, "method": "in-process"},
        source="fixtures")
    assert render_json(report) == render_json(copy.deepcopy(report))
    assert render_markdown(report) == render_markdown(copy.deepcopy(report))
    assert b"USER_VALUE_NOT_MEASURED" in render_json(report)
    assert "USER_VALUE_NOT_MEASURED" in render_markdown(report)


def test_canonical_hash_rejects_nondeterministic_inputs():
    """Timestamps / UUIDs / absolute paths / non-finite floats must
    raise instead of being hashed — they would silently break
    repeat determinism."""
    with pytest.raises(ValueError, match="non-finite float"):
        cli_mod.canonical_sha256({"x": float("inf")})
    with pytest.raises(ValueError, match="non-finite float"):
        cli_mod.canonical_sha256({"x": float("nan")})
    with pytest.raises(ValueError, match="UUID"):
        cli_mod.canonical_sha256(
            {"run_id": "123e4567-e89b-12d3-a456-426614174000"})
    with pytest.raises(ValueError, match="absolute-path"):
        cli_mod.canonical_sha256({"path": "/home/sam/secret/run.json"})
    with pytest.raises(ValueError, match="absolute-path"):
        cli_mod.canonical_sha256({"path": "C:\\Users\\sam\\run.json"})
    # Excluded metadata keys are dropped, so they cannot break hashes.
    assert cli_mod.canonical_sha256({"a": 1, "timestamp": "2026-11-08"}) == \
        cli_mod.canonical_sha256({"a": 1})
