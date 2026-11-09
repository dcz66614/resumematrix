"""Full S0 matrix tests (T003): 168 cases vs frozen golden labels."""
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
from resumematrix import cli as cli_mod  # noqa: E402

FIXTURES = ROOT / "fixtures" / "s0"


def _fixture_hashes():
    manifest = json.loads((FIXTURES / "FIXTURE_MANIFEST.json").read_text())
    out = {}
    for entry in manifest["files"]:
        raw = (ROOT / entry["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == entry["sha256"]
        out[entry["path"]] = entry["sha256"]
    return out


@pytest.fixture(scope="module")
def matrix_result():
    before = _fixture_hashes()
    goldens, mutations, labels = cli_mod.load_s0_fixtures(FIXTURES)
    matrix, comparison, witnesses, rows = cli_mod.run_matrix_data(
        goldens, mutations, labels)
    after = _fixture_hashes()
    assert before == after, "fixture files changed during the matrix run"
    return matrix, comparison, witnesses, rows


def test_all_168_cases_match_golden_labels(matrix_result):
    matrix, _comp, _wit, rows = matrix_result
    assert len(rows) == 168
    mismatches = [r for r in rows if not r["match"]]
    assert mismatches == [], mismatches
    assert matrix["counts"] == {
        "COMPATIBLE": 72, "MIGRATION_REQUIRED": 48,
        "INCOMPATIBLE": 48, "UNVERIFIABLE": 0, "match": 168, "mismatch": 0}


def test_per_class_distribution_is_8_8_8(matrix_result):
    _matrix, _comp, _wit, rows = matrix_result
    for code in ("M01", "M02", "M03", "M04", "M05", "M06"):
        subset = [r for r in rows if r["case_id"].endswith(f"-{code}")]
        assert len(subset) == 24
        assert sum(1 for r in subset if r["actual_class"] == "COMPATIBLE") == 8
        assert sum(1 for r in subset if r["actual_class"] == "MIGRATION_REQUIRED") == 8
        assert sum(1 for r in subset if r["actual_class"] == "INCOMPATIBLE") == 8


def test_five_hard_gates_except_repeat(matrix_result):
    matrix, comparison, witnesses, _rows = matrix_result
    metrics = cli_mod.compute_metrics(matrix, comparison, witnesses, None)
    gates = metrics["gates"]
    assert gates["incompatible_detection"]["numerator"] == 48
    assert gates["incompatible_detection"]["denominator"] == 48
    assert gates["incompatible_detection"]["missed_case_ids"] == []
    assert gates["silent_state_loss"]["numerator"] == 0
    assert gates["silent_state_loss"]["case_ids"] == []
    assert gates["wrong_recovery_node"]["numerator"] == 0
    assert gates["wrong_recovery_node"]["case_ids"] == []
    assert gates["false_block_rate"]["numerator"] == 0
    assert gates["false_block_rate"]["denominator"] == 72
    assert metrics["migration_witnesses_validated"] == 48
    assert metrics["migration_witnesses_expected"] == 48


def test_witnesses_minimal_and_validated(matrix_result):
    _matrix, comparison, witnesses, rows = matrix_result
    assert len(witnesses["witnesses"]) == 48
    allowed = {"map_node", "map_state_key", "cast_state_value",
               "map_tool_name", "map_tool_parameter"}
    by_case = {c["case_id"]: c for c in comparison["cases"]}
    for wit in witnesses["witnesses"]:
        assert wit["operation"] in allowed
        assert wit["status"] == "VALIDATED"
        assert wit["oracle_validation"]["validated"] is True
        assert wit["oracle_validation"]["semantic_equal"] is True
        assert wit["evidence"], wit["witness_id"]
        assert wit["precondition"] and wit["expected_semantic_effect"]
        case_id = wit["witness_id"][len("WIT-"):]
        # Minimality: the witness is necessary -- the raw run differs.
        assert by_case[case_id]["raw_diffs"], case_id
    # Exactly one witness per MIGRATION_REQUIRED case, ids match rows.
    mig_rows = [r for r in rows if r["actual_class"] == "MIGRATION_REQUIRED"]
    assert sorted(r["witness_id"] for r in mig_rows) == sorted(
        w["witness_id"] for w in witnesses["witnesses"])


def test_incompatible_cases_carry_checkable_counterexample(matrix_result):
    _matrix, _comp, _wit, rows = matrix_result
    for row in rows:
        if row["actual_class"] == "INCOMPATIBLE":
            assert row["blocking_reason"], row["case_id"]
            assert row["first_fork"], row["case_id"]


def test_fixture_originals_unchanged_after_matrix_run(matrix_result):
    # Covered by the fixture-hash snapshot in the module fixture, but
    # re-asserted here so a failure names this test.
    assert _fixture_hashes()
