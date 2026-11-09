"""Unit tests for resumematrix.classifier (T005).

Every classification rule is exercised on synthetic diffs, plus
golden spot-checks through the real Oracle / T004 engine pair.
"""
import copy

import pytest

from resumematrix.classifier import (
    CLASSIFICATIONS,
    classify_case,
    classify_traces,
    confusion_matrix,
    summarise_results,
)
from resumematrix.compare import compare_traces
from tests.classifier.conftest import (
    all_cases,
    enter,
    intent,
    make_trace,
    read,
    run_pair,
    run_witnessed,
    simple_pair,
    terminal,
    write,
)


def _diff(**overrides):
    """A well-formed ok/ok exact-equal diff, overridable per test."""
    ref, act = simple_pair()
    diff = compare_traces(ref, act, ["$.state.request_id"])
    diff.update(overrides)
    return diff


WITNESS = {"witness_id": "WIT-X", "operation": "map_node",
           "from_path": "$.graph.nodes.prepare",
           "to_path": "$.graph.nodes.prepare.replacement"}


# --- rule 1: fail-closed -------------------------------------------------

def test_none_or_empty_diff_is_unverifiable():
    assert classify_case(None)["classification"] == "UNVERIFIABLE"
    assert classify_case({})["classification"] == "UNVERIFIABLE"
    assert classify_case("nope")["classification"] == "UNVERIFIABLE"


def test_unverifiable_diff_never_compatible():
    diff = _diff(unverifiable=True)
    assert classify_case(diff)["classification"] == "UNVERIFIABLE"
    ref, act = simple_pair()
    act["status"] = "unverifiable"
    act["blocked_reason"] = "unsupported node kind"
    diff = compare_traces(ref, act)
    assert classify_case(diff)["classification"] == "UNVERIFIABLE"


def test_reference_not_ok_is_unverifiable():
    ref, act = simple_pair()
    ref["status"] = "unverifiable"
    ref["blocked_reason"] = "old graph has no nodes"
    diff = compare_traces(ref, act)
    assert classify_case(diff)["classification"] == "UNVERIFIABLE"


def test_malformed_diff_is_unverifiable():
    diff = _diff(malformed_reason="actual trace is missing 'events'")
    assert classify_case(diff)["classification"] == "UNVERIFIABLE"


def test_classifications_are_exactly_the_four_frozen_values():
    assert tuple(CLASSIFICATIONS) == (
        "COMPATIBLE", "MIGRATION_REQUIRED", "INCOMPATIBLE", "UNVERIFIABLE")


# --- rule 4: exact equal --------------------------------------------------

def test_exact_equal_is_compatible():
    result = classify_case(_diff())
    assert result["classification"] == "COMPATIBLE"


def test_exact_equal_with_witness_is_still_compatible():
    # Witness exists but the change does not touch the resume path.
    result = classify_case(_diff(), witness=WITNESS)
    assert result["classification"] == "COMPATIBLE"


# --- rule 2: blocked ------------------------------------------------------

def test_blocked_without_witness_is_incompatible():
    ref, act = simple_pair()
    act = make_trace([], [], None, status="blocked",
                     blocked_reason="paused node not in the new graph")
    diff = compare_traces(ref, act, ["$.state.request_id"])
    result = classify_case(diff)
    assert result["classification"] == "INCOMPATIBLE"
    assert "blocked" in result["reason"]


def test_blocked_with_witness_but_no_witnessed_diff_is_unverifiable():
    ref, act = simple_pair()
    act = make_trace([], [], None, status="blocked",
                     blocked_reason="paused node not in the new graph")
    diff = compare_traces(ref, act, ["$.state.request_id"])
    result = classify_case(diff, witness=WITNESS)
    assert result["classification"] == "UNVERIFIABLE"
    assert "not been verified" in result["reason"] or \
        "not verified" in result["reason"]


def test_blocked_with_verified_witnessed_diff_is_migration_required():
    ref, act = simple_pair()
    act = make_trace([], [], None, status="blocked",
                     blocked_reason="paused node not in the new graph")
    diff = compare_traces(ref, act, ["$.state.request_id"])
    witnessed = compare_traces(ref, simple_pair()[1],
                               ["$.state.request_id"], witness=WITNESS)
    result = classify_case(diff, witness=WITNESS,
                           witnessed_diff=witnessed)
    assert result["classification"] == "MIGRATION_REQUIRED"
    assert result["witness_id"] == "WIT-X"


def test_blocked_with_failed_witnessed_diff_is_incompatible():
    ref, act = simple_pair()
    act = make_trace([], [], None, status="blocked",
                     blocked_reason="paused node not in the new graph")
    diff = compare_traces(ref, act, ["$.state.request_id"])
    bad_act = copy.deepcopy(simple_pair()[1])
    bad_act["terminal_state"] = {"request_id": "REQ-OTHER",
                                 "lookup_result": {"item": "x"}}
    witnessed = compare_traces(ref, bad_act, ["$.state.request_id"],
                               witness=WITNESS)
    result = classify_case(diff, witness=WITNESS,
                           witnessed_diff=witnessed)
    assert result["classification"] == "INCOMPATIBLE"


def test_blocked_with_unverifiable_witnessed_diff_is_unverifiable():
    ref, act = simple_pair()
    act = make_trace([], [], None, status="blocked",
                     blocked_reason="paused node not in the new graph")
    diff = compare_traces(ref, act, ["$.state.request_id"])
    witnessed = {"unverifiable": True, "differences": ["bad"],
                 "reference_status": "ok", "actual_status": "unverifiable"}
    result = classify_case(diff, witness=WITNESS,
                           witnessed_diff=witnessed)
    assert result["classification"] == "UNVERIFIABLE"


# --- rule 3: ok but unsafe -------------------------------------------------

def test_silent_state_loss_is_incompatible_not_compatible():
    ref, act = simple_pair()
    act["terminal_state"] = {"lookup_result": {"item": "x"}}
    diff = compare_traces(ref, act, ["$.state.request_id"])
    assert diff["silent_state_loss"] is True
    assert classify_case(diff)["classification"] == "INCOMPATIBLE"


def test_wrong_recovery_node_is_incompatible():
    ref, act = simple_pair()
    act["node_path"] = ["other", "tool.lookup", "terminal"]
    act["events"] = [dict(e, node_id="other", semantic_key="other")
                     if e.get("node_id") == "prepare" else e
                     for e in act["events"]]
    diff = compare_traces(ref, act)
    assert classify_case(diff)["classification"] == "INCOMPATIBLE"


def test_tool_misrouting_is_incompatible():
    ref, act = simple_pair()
    for e in act["events"]:
        if e.get("event") == "tool_intent":
            e["operation_id"] = "catalog.enrich.v1"
    diff = compare_traces(ref, act)
    assert classify_case(diff)["classification"] == "INCOMPATIBLE"


def test_tool_name_only_change_is_not_misrouting():
    ref, act = simple_pair()
    for e in act["events"]:
        if e.get("event") == "tool_intent":
            e["tool_name"] = "lookup.v2"
    diff = compare_traces(ref, act)
    assert classify_case(diff)["classification"] == "COMPATIBLE"


# --- rule 5: semantic equal with exact diffs -------------------------------

def test_semantic_equal_with_witness_is_migration_required():
    ref, act = simple_pair()
    for e in act["events"]:
        if e.get("event") == "tool_intent":
            e["tool_name"] = "lookup.v2"
    witness = {"witness_id": "WIT-M05", "operation": "map_tool_name",
               "from_path": "lookup", "to_path": "lookup.v2"}
    diff = compare_traces(ref, act, witness=witness)
    assert diff["exact_equal"] is False
    assert diff["semantic_equal"] is True
    result = classify_case(diff, witness=witness)
    assert result["classification"] == "MIGRATION_REQUIRED"


def test_semantic_equal_without_witness_name_only_is_compatible():
    ref, act = simple_pair()
    act["node_path"] = ["prepare.v2", "tool.lookup", "terminal"]
    act["events"] = [dict(e, node_id="prepare.v2")
                     if e.get("node_id") == "prepare" else e
                     for e in act["events"]]
    diff = compare_traces(ref, act)
    assert diff["semantic_equal"] is True
    assert diff["exact_equal"] is False
    assert classify_case(diff)["classification"] == "COMPATIBLE"


def test_semantic_unequal_with_exact_diffs_is_incompatible():
    ref, act = simple_pair()
    act["terminal_state"] = dict(act["terminal_state"])
    act["terminal_state"]["lookup_result"] = {"item": "y"}
    diff = compare_traces(ref, act)
    assert diff["semantic_equal"] is False
    assert classify_case(diff)["classification"] == "INCOMPATIBLE"


# --- classify_traces convenience ------------------------------------------

def test_classify_traces_returns_triple():
    ref, act = simple_pair()
    diff, result, witnessed = classify_traces(
        ref, act, protected_state_paths=["$.state.request_id"])
    assert result["classification"] == "COMPATIBLE"
    assert witnessed is None
    assert diff["exact_equal"] is True


def test_classify_traces_with_witnessed_trace():
    ref, act = simple_pair()
    blocked = make_trace([], [], None, status="blocked",
                         blocked_reason="paused node not in graph")
    diff, result, witnessed = classify_traces(
        ref, blocked, protected_state_paths=["$.state.request_id"],
        witness=WITNESS, witnessed_trace=act)
    assert witnessed is not None
    assert witnessed["semantic_equal"] is True
    assert result["classification"] == "MIGRATION_REQUIRED"


# --- confusion matrix ------------------------------------------------------

def test_confusion_matrix_diagonal_and_false_block():
    pairs = [("COMPATIBLE", "COMPATIBLE")] * 72 \
        + [("MIGRATION_REQUIRED", "MIGRATION_REQUIRED")] * 48 \
        + [("INCOMPATIBLE", "INCOMPATIBLE")] * 48
    cm = confusion_matrix(pairs)
    assert cm["total"] == 168
    assert cm["match"] == 168
    assert cm["mismatch"] == 0
    assert cm["false_block"] == 0
    assert cm["matrix"]["COMPATIBLE"]["COMPATIBLE"] == 72
    assert cm["matrix"]["MIGRATION_REQUIRED"]["MIGRATION_REQUIRED"] == 48
    assert cm["matrix"]["INCOMPATIBLE"]["INCOMPATIBLE"] == 48
    assert cm["counts_actual"] == {"COMPATIBLE": 72,
                                   "MIGRATION_REQUIRED": 48,
                                   "INCOMPATIBLE": 48, "UNVERIFIABLE": 0}


def test_confusion_matrix_false_block_counts_compatible_blocked():
    pairs = [("COMPATIBLE", "INCOMPATIBLE"),
             ("COMPATIBLE", "UNVERIFIABLE"),
             ("COMPATIBLE", "COMPATIBLE"),
             ("INCOMPATIBLE", "COMPATIBLE")]
    cm = confusion_matrix(pairs)
    assert cm["false_block"] == 2
    assert cm["match"] == 1
    assert cm["mismatch"] == 3


def test_confusion_matrix_unknown_labels_never_count_as_compatible():
    cm = confusion_matrix([("COMPATIBLE", "MAYBE"),
                           ("SOMETHING", "COMPATIBLE")])
    assert cm["unknown"] == {"expected": 1, "actual": 1}
    assert cm["counts_actual"]["COMPATIBLE"] == 1
    assert cm["match"] == 0


def test_summarise_results_aggregates_counts():
    ref, act = simple_pair()
    rows = [
        {"case_id": "C1", "expected_class": "COMPATIBLE",
         "actual_class": "COMPATIBLE",
         "diff": compare_traces(ref, act)},
        {"case_id": "C2", "expected_class": "COMPATIBLE",
         "actual_class": "INCOMPATIBLE",
         "diff": compare_traces(
             ref, make_trace([], [], None, status="blocked",
                             blocked_reason="x"))},
    ]
    summary = summarise_results(rows)
    assert summary["total"] == 2
    assert summary["label_match"] == 1
    assert summary["label_mismatch"] == 1
    assert summary["false_block"] == 1
    assert summary["false_block_case_ids"] == ["C2"]
    assert summary["silent_state_loss"] == 0
    assert summary["wrong_recovery_node"] == 0


# --- golden spot-checks ------------------------------------------------------

@pytest.mark.parametrize("case_id,expected", [
    ("CTRL-CP-G01-P01", "COMPATIBLE"),
    ("CASE-CP-G01-P01-M01", "COMPATIBLE"),
    ("CASE-CP-G01-P01-M02", "MIGRATION_REQUIRED"),
    ("CASE-CP-G01-P01-M03", "INCOMPATIBLE"),
    ("CASE-CP-G01-P01-M05", "MIGRATION_REQUIRED"),
    ("CASE-CP-G01-P02-M02", "INCOMPATIBLE"),
])
def test_golden_spot_classifications(s0_data, labels, case_id, expected):
    case = next(c for c in all_cases(s0_data)
                if c["case_id"] == case_id)
    ref, act = run_pair(s0_data, case)
    label = labels[case_id]
    witness = case.get("migration_witness")
    witnessed_trace = None
    if witness is not None and act.get("status") == "blocked":
        witnessed_trace, err = run_witnessed(s0_data, case)
        assert err is None
    diff, result, _ = classify_traces(
        ref, act, protected_state_paths=label["protected_state_paths"],
        witness=witness, witnessed_trace=witnessed_trace)
    assert result["classification"] == expected, (
        f"{case_id}: got {result['classification']}, "
        f"reason={result['reason']}, diff={diff['differences']}")
    assert result["classification"] == label["expected_class"]
