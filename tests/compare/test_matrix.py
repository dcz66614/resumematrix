"""Full-matrix test for T005 (P019).

Runs the Oracle (reference) and the T004 engine (actual) on all 168
S0 cases, compares with ``resumematrix.compare`` and classifies with
``resumematrix.classifier``. Witness cases get a witnessed re-run
(temporary copies only, mirroring the S0 flow) when the raw run is
blocked. Asserts the complete evidence set the task card requires:

* per-case diff (every row carries its diff),
* classification confusion matrix vs the frozen EXPECTED_LABELS,
* silent-state-loss count and wrong-route count.
"""
import copy
import json

from resumematrix.classifier import (
    classify_traces,
    confusion_matrix,
    summarise_results,
)
from resumematrix.compare import compare_traces
from tests.compare.conftest import all_cases, run_pair, run_witnessed


def run_full_matrix(s0_data, labels):
    """Classify all 168 cases; returns (rows, summary)."""
    rows = []
    for case in all_cases(s0_data):
        case_id = case["case_id"]
        label = labels[case_id]
        ref, act = run_pair(s0_data, case)
        witness = case.get("migration_witness")
        witnessed_trace = None
        if witness is not None and act.get("status") == "blocked":
            witnessed_trace, err = run_witnessed(s0_data, case)
            assert err is None, f"{case_id}: witness apply failed: {err}"
        diff, result, witnessed_diff = classify_traces(
            ref, act,
            protected_state_paths=label["protected_state_paths"],
            witness=witness, witnessed_trace=witnessed_trace)
        rows.append({
            "case_id": case_id,
            "checkpoint_id": case["checkpoint_id"],
            "mutation_class": case["mutation_class"],
            "expected_class": label["expected_class"],
            "actual_class": result["classification"],
            "reason": result["reason"],
            "witness_id": result["witness_id"],
            "raw_status": act.get("status"),
            "diff": diff,
            "witnessed_diff": witnessed_diff,
        })
    return rows, summarise_results(rows)


def test_full_matrix_matches_golden_labels(s0_data, labels):
    rows, summary = run_full_matrix(s0_data, labels)
    assert summary["total"] == 168
    assert summary["label_match"] == 168, (
        "mismatches: " + ",".join(summary["mismatched_case_ids"]))
    assert summary["label_mismatch"] == 0
    assert summary["mismatched_case_ids"] == []
    assert summary["counts_actual"] == {
        "COMPATIBLE": 72, "MIGRATION_REQUIRED": 48,
        "INCOMPATIBLE": 48, "UNVERIFIABLE": 0}


def test_full_matrix_confusion_is_diagonal(s0_data, labels):
    rows, summary = run_full_matrix(s0_data, labels)
    matrix = summary["confusion_matrix"]
    for exp in ("COMPATIBLE", "MIGRATION_REQUIRED", "INCOMPATIBLE",
                "UNVERIFIABLE"):
        for act in ("COMPATIBLE", "MIGRATION_REQUIRED", "INCOMPATIBLE",
                    "UNVERIFIABLE"):
            want = {"COMPATIBLE": 72, "MIGRATION_REQUIRED": 48,
                    "INCOMPATIBLE": 48, "UNVERIFIABLE": 0}[exp] \
                if exp == act else 0
            assert matrix[exp][act] == want, (
                f"matrix[{exp}][{act}] = {matrix[exp][act]}, want {want}")
    assert summary["false_block"] == 0
    assert summary["false_block_case_ids"] == []


def test_full_matrix_no_silent_loss_no_wrong_route(s0_data, labels):
    rows, summary = run_full_matrix(s0_data, labels)
    assert summary["silent_state_loss"] == 0
    assert summary["silent_state_loss_case_ids"] == []
    assert summary["wrong_recovery_node"] == 0
    assert summary["wrong_recovery_node_case_ids"] == []
    assert summary["tool_misrouting_cases"] == 0
    assert summary["tool_misrouting_case_ids"] == []
    # Tool mis-routing: no case may report a routing error while ok;
    # blocked INCOMPATIBLE cases carry their block as the reason.
    ok_misrouted = [r for r in rows
                    if r["raw_status"] == "ok"
                    and r["diff"]["tool_routing_errors"] > 0]
    assert ok_misrouted == []


def test_full_matrix_per_case_diff_present(s0_data, labels):
    rows, _ = run_full_matrix(s0_data, labels)
    for row in rows:
        diff = row["diff"]
        assert isinstance(diff, dict)
        assert diff["reference_status"] == "ok"
        assert diff["actual_status"] in ("ok", "blocked")
        assert diff["unverifiable"] is False
        # Every row is JSON-serialisable (evidence artifact shape).
        json.dumps(row, sort_keys=True)


def test_full_matrix_raw_blocked_counts(s0_data, labels):
    # Recorded behaviour of the T004 engine on the frozen matrix:
    # all 48 INCOMPATIBLE cases block, and 38 of the 48
    # MIGRATION_REQUIRED cases block raw (the other 10 -- 8x M05 tool
    # rename + 2x M06 param rename -- resume ok and differ only in
    # the exact event sequence). No COMPATIBLE case blocks.
    rows, _ = run_full_matrix(s0_data, labels)
    blocked = [r for r in rows if r["raw_status"] == "blocked"]
    assert len(blocked) == 86
    by_expected = {}
    for r in blocked:
        by_expected.setdefault(r["expected_class"], 0)
        by_expected[r["expected_class"]] += 1
    assert by_expected == {"INCOMPATIBLE": 48, "MIGRATION_REQUIRED": 38}


def test_full_matrix_is_deterministic(s0_data, labels):
    rows1, summary1 = run_full_matrix(s0_data, labels)
    rows2, summary2 = run_full_matrix(s0_data, labels)
    assert summary1 == summary2
    for r1, r2 in zip(rows1, rows2):
        assert r1 == r2


def test_full_matrix_per_class_breakdown(s0_data, labels):
    rows, _ = run_full_matrix(s0_data, labels)
    by_class = {}
    for r in rows:
        by_class.setdefault(r["mutation_class"], {}).setdefault(
            r["actual_class"], 0)
        by_class[r["mutation_class"]][r["actual_class"]] += 1
    for cls in ("M01_NODE_RENAME", "M02_NODE_DELETE",
                "M03_STATE_KEY_RENAME", "M04_FIELD_TYPE_NARROWING",
                "M05_TOOL_NAME_CHANGE", "M06_PENDING_TOOL_PARAM_CHANGE"):
        assert by_class[cls] == {"COMPATIBLE": 8,
                                 "MIGRATION_REQUIRED": 8,
                                 "INCOMPATIBLE": 8}, cls
    assert by_class["CONTROL"] == {"COMPATIBLE": 24}
