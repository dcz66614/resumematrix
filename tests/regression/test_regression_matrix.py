"""T011 regression: the full 168-case S0 matrix in the integrated build.

Every assertion is against the frozen golden labels in
``fixtures/s0/EXPECTED_LABELS.json`` — the test never edits a golden
and never rewrites an expectation to match the actual result.
"""
import copy

from resumematrix import cli as cli_mod
from resumematrix.classifier import confusion_matrix

from tests.regression.conftest import EXPECTED_HASHES, fresh_matrix


def test_full_matrix_matches_goldens(s0_data):
    matrix, comparison, witnesses, rows = fresh_matrix(s0_data)
    assert matrix["counts"] == {
        "COMPATIBLE": 72, "MIGRATION_REQUIRED": 48,
        "INCOMPATIBLE": 48, "UNVERIFIABLE": 0,
        "match": 168, "mismatch": 0,
    }
    assert len(rows) == 168
    assert all(row["match"] for row in rows)
    assert not [r for r in rows if not r["match"]]
    # Every MIGRATION_REQUIRED case carries a validated witness.
    assert len(witnesses["witnesses"]) == 48
    assert all(w["status"] == "VALIDATED" for w in witnesses["witnesses"])
    witnessed_ids = {w["witness_id"] for w in witnesses["witnesses"]}
    for row in rows:
        if row["expected_class"] == "MIGRATION_REQUIRED":
            assert row["witness_id"] in witnessed_ids
    # Comparison artifact covers the same 168 cases, sorted by case id.
    assert [c["case_id"] for c in comparison["cases"]] == sorted(
        c["case_id"] for c in comparison["cases"])
    assert len(comparison["cases"]) == 168


def test_s0_gates_still_hold_integrated(s0_data):
    """The five S0 hard gates, recomputed from the integrated matrix."""
    matrix, _comparison, _witnesses, rows = fresh_matrix(s0_data)
    by_id = {r["case_id"]: r for r in rows}
    incompatible_expected = [r for r in rows
                             if r["expected_class"] == "INCOMPATIBLE"]
    detected = [r for r in incompatible_expected
                if r["actual_class"] == "INCOMPATIBLE"]
    assert len(detected) == 48 == len(incompatible_expected)
    compatible_expected = [r for r in rows
                           if r["expected_class"] == "COMPATIBLE"]
    false_blocked = [r for r in compatible_expected
                     if r["actual_class"] in ("INCOMPATIBLE", "UNVERIFIABLE")]
    assert false_blocked == []  # 0/72, limit is <=5% (<=3 of 72)
    silent_loss = [r for r in rows
                   if r["actual_class"] in ("COMPATIBLE", "MIGRATION_REQUIRED")
                   and r["state_loss_paths"]]
    assert silent_loss == []
    wrong_nodes = [r for r in rows
                   if r["actual_class"] in ("COMPATIBLE", "MIGRATION_REQUIRED")
                   and r["wrong_node"]]
    assert wrong_nodes == []
    # Witnesses: 48/48 expected MIGRATION_REQUIRED cases validated.
    migration_rows = [r for r in rows
                      if r["expected_class"] == "MIGRATION_REQUIRED"]
    assert len(migration_rows) == 48
    assert all(r["actual_class"] == "MIGRATION_REQUIRED"
               and r["witness_id"] for r in migration_rows)
    assert matrix["counts"]["UNVERIFIABLE"] == 0


def test_confusion_matrix_is_diagonal(s0_data):
    _matrix, _comparison, _witnesses, rows = fresh_matrix(s0_data)
    pairs = [(r["expected_class"], r["actual_class"]) for r in rows]
    cm = confusion_matrix(pairs)
    assert cm["total"] == 168
    assert cm["match"] == 168
    assert cm["mismatch"] == 0
    assert cm["false_block"] == 0
    assert cm["unknown"] == {"expected": 0, "actual": 0}
    assert cm["matrix"]["COMPATIBLE"]["COMPATIBLE"] == 72
    assert cm["matrix"]["MIGRATION_REQUIRED"]["MIGRATION_REQUIRED"] == 48
    assert cm["matrix"]["INCOMPATIBLE"]["INCOMPATIBLE"] == 48
    assert cm["matrix"]["UNVERIFIABLE"]["UNVERIFIABLE"] == 0
    for expected in ("COMPATIBLE", "MIGRATION_REQUIRED", "INCOMPATIBLE"):
        for actual in ("COMPATIBLE", "MIGRATION_REQUIRED",
                       "INCOMPATIBLE", "UNVERIFIABLE"):
            if expected != actual:
                assert cm["matrix"][expected][actual] == 0


def test_matrix_hashes_equal_frozen_s0(s0_data):
    """Canonical hashes of a fresh integrated run equal the S0 hashes."""
    matrix, comparison, witnesses, _rows = fresh_matrix(s0_data)
    assert cli_mod.canonical_sha256(matrix) == \
        EXPECTED_HASHES["compatibility_matrix_sha256"]
    assert cli_mod.canonical_sha256(comparison) == \
        EXPECTED_HASHES["oracle_comparison_sha256"]
    assert cli_mod.canonical_sha256(witnesses) == \
        EXPECTED_HASHES["migration_witnesses_sha256"]


def test_per_class_distribution(s0_data, labels_by_id):
    """Each mutation class is exactly 8/8/8; controls are COMPATIBLE."""
    _matrix, _comparison, _witnesses, rows = fresh_matrix(s0_data)
    full_names = ("M01_NODE_RENAME", "M02_NODE_DELETE",
                  "M03_STATE_KEY_RENAME", "M04_FIELD_TYPE_NARROWING",
                  "M05_TOOL_NAME_CHANGE", "M06_PENDING_TOOL_PARAM_CHANGE")
    for cls in full_names:
        # Count from the frozen labels, not from the row's free text.
        dist = {}
        for row in rows:
            label = labels_by_id[row["case_id"]]
            if label.get("mutation_class") == cls:
                dist[row["actual_class"]] = dist.get(row["actual_class"], 0) + 1
        assert dist == {"COMPATIBLE": 8, "MIGRATION_REQUIRED": 8,
                        "INCOMPATIBLE": 8}, cls
    controls = [r for r in rows if r["case_id"].startswith("CTRL-")]
    assert len(controls) == 24
    assert all(r["actual_class"] == "COMPATIBLE" for r in controls)


def test_g02_false_branch_oracle_and_engine_agree(s0_data, graphs, checkpoints):
    """S0 note, regression-covered (synthetic, NOT a golden change):

    the G02 false branch (``approved`` is false) has no golden
    checkpoint, but the Oracle implements it. The production engine
    must agree with the Oracle on the false branch too: the resume
    takes the reject path to ``terminal`` and stays ok.
    """
    from oracle.reference_oracle import resume_old
    from resumematrix.engine import resume_new

    goldens, _mutations, _labels = s0_data
    cp = copy.deepcopy(checkpoints["CP-G02-P01"])
    assert cp["state"]["approved"] is True
    cp["state"]["approved"] = False
    graph = graphs[cp["graph_id"]]
    schema, tools = goldens["state_schema"], goldens["tool_contracts"]
    ops = cli_mod.build_node_tool_ops(graph, tools)
    recorded = cli_mod.build_recorded_calls(cp, graph)
    oracle_trace = resume_old(cp, graph, tools)
    engine_trace = resume_new(copy.deepcopy(cp), graph, schema, tools,
                              ops, copy.deepcopy(recorded))
    assert oracle_trace["status"] == "ok"
    assert engine_trace["status"] == "ok"
    assert oracle_trace["node_path"] == ["check.approved", "terminal"]
    assert engine_trace["node_path"] == oracle_trace["node_path"]
    assert engine_trace["terminal_state"] == oracle_trace["terminal_state"]
