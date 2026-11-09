"""Unit tests for resumematrix.compare (T005).

Synthetic traces exercise every comparison dimension; golden
spot-checks exercise the real Oracle / T004 engine pair.
"""
import copy

import pytest

from resumematrix.compare import (
    compare_traces,
    event_signature,
    semantic_signature,
    values_equal,
    witness_key_map,
)
from tests.compare.conftest import (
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


# --- values_equal -------------------------------------------------------

def test_values_equal_strict_bool():
    assert values_equal(True, True)
    assert not values_equal(True, 1)
    assert not values_equal(1, True)
    assert not values_equal(False, 0)


def test_values_equal_numbers_and_nesting():
    assert values_equal(4, 4.0)  # cast_state_value: int 4 == float 4.0
    assert not values_equal(4, 5)
    assert values_equal({"a": [1, True]}, {"a": [1, True]})
    assert not values_equal({"a": [1, True]}, {"a": [1, 1]})
    assert not values_equal([1, 2], [1, 2, 3])


def test_witness_key_map_only_key_renames():
    state_map, param_map = witness_key_map(
        {"operation": "map_state_key",
         "from_path": "$.state.request_id",
         "to_path": "$.state.req_id"})
    assert state_map == {"req_id": "request_id"}
    assert param_map == {}
    state_map, param_map = witness_key_map(
        {"operation": "map_tool_parameter",
         "from_path": "key", "to_path": "query"})
    assert param_map == {"query": "key"}
    # Node/tool renames imply no key map: identity is semantic_key/op id.
    assert witness_key_map({"operation": "map_node"}) == ({}, {})
    assert witness_key_map({"operation": "map_tool_name"}) == ({}, {})
    assert witness_key_map({"operation": "cast_state_value"}) == ({}, {})
    assert witness_key_map(None) == ({}, {})


# --- identical traces ---------------------------------------------------

def test_identical_traces_exact_and_semantic_equal():
    ref, act = simple_pair()
    diff = compare_traces(ref, act, ["$.state.request_id"])
    assert diff["exact_equal"] is True
    assert diff["semantic_equal"] is True
    assert diff["event_exact_equal"] is True
    assert diff["node_path_exact_equal"] is True
    assert diff["first_fork"] is None
    assert diff["protected_state_loss"] == []
    assert diff["silent_state_loss"] is False
    assert diff["wrong_recovery_node"] is False
    assert diff["tool_routing_errors"] == 0
    assert diff["differences"] == []
    assert diff["unverifiable"] is False


def test_compare_is_deterministic_and_does_not_mutate_inputs():
    ref, act = simple_pair()
    before = (copy.deepcopy(ref), copy.deepcopy(act))
    d1 = compare_traces(ref, act, ["$.state.request_id"])
    d2 = compare_traces(ref, act, ["$.state.request_id"])
    assert d1 == d2
    assert (ref, act) == before


# --- node routing -------------------------------------------------------

def test_node_rename_same_semantic_key_is_semantic_equal_not_exact():
    ref, act = simple_pair()
    act["node_path"] = ["prepare.v2", "tool.lookup", "terminal"]
    act["events"] = [dict(e, node_id="prepare.v2")
                     if e.get("node_id") == "prepare" else e
                     for e in act["events"]]
    diff = compare_traces(ref, act)
    assert diff["node_path_exact_equal"] is False
    assert diff["node_path_semantic_equal"] is True
    assert diff["semantic_equal"] is True
    assert diff["exact_equal"] is False
    assert diff["first_fork"] is None
    assert diff["wrong_recovery_node"] is False


def test_wrong_recovery_node_sets_first_fork():
    ref, act = simple_pair()
    act["node_path"] = ["other", "tool.lookup", "terminal"]
    act["events"] = [dict(e, node_id="other", semantic_key="other")
                     if e.get("node_id") == "prepare" else e
                     for e in act["events"]]
    diff = compare_traces(ref, act)
    assert diff["wrong_recovery_node"] is True
    assert diff["resume_start_equal"] is False
    assert diff["resume_start_actual"] == "other"
    assert diff["first_fork"] == "other"
    assert diff["first_divergence_index"] == 0
    assert diff["semantic_equal"] is False


def test_mid_path_divergence_first_fork_is_diverging_node():
    ref, act = simple_pair()
    act["node_path"] = ["prepare", "tool.enrich", "terminal"]
    act["events"] = [dict(e, node_id="tool.enrich",
                          semantic_key="enrich")
                     if e.get("node_id") == "tool.lookup" else e
                     for e in act["events"]]
    diff = compare_traces(ref, act)
    assert diff["wrong_recovery_node"] is False
    assert diff["first_fork"] == "tool.enrich"
    assert diff["first_divergence_index"] == 1


def test_after_pause_resume_start_is_successor():
    # AFTER_NODE pause: both traces start at the successor node.
    events = [enter("task.finalize", "finalize"),
              enter("terminal", "terminal", "terminal"), terminal()]
    ref = make_trace(["task.finalize", "terminal"], events,
                     {"request_id": "REQ-1"})
    act = copy.deepcopy(ref)
    diff = compare_traces(ref, act)
    assert diff["resume_start_reference"] == "finalize"
    assert diff["resume_start_equal"] is True
    assert diff["semantic_equal"] is True


# --- tools --------------------------------------------------------------

def test_tool_name_change_same_operation_id_is_not_routing_error():
    ref, act = simple_pair()
    for e in act["events"]:
        if e.get("event") == "tool_intent":
            e["tool_name"] = "lookup.v2"
    diff = compare_traces(ref, act)
    assert diff["tool_routing_errors"] == 0
    assert diff["tool_intent_operation_ids_equal"] is True
    assert diff["semantic_equal"] is True
    assert diff["exact_equal"] is False


def test_tool_operation_id_change_is_routing_error():
    ref, act = simple_pair()
    for e in act["events"]:
        if e.get("event") == "tool_intent":
            e["operation_id"] = "catalog.enrich.v1"
    diff = compare_traces(ref, act)
    assert diff["tool_routing_errors"] >= 1
    assert diff["tool_intent_operation_ids_equal"] is False
    assert diff["semantic_equal"] is False


def test_pending_tool_parameter_rename_needs_witness_mapping():
    ref, act = simple_pair()
    for e in act["events"]:
        if e.get("event") == "tool_intent":
            e["parameters"] = {"query": "synthetic-item-01"}
    diff = compare_traces(ref, act)
    assert diff["tool_routing_errors"] == 1
    assert diff["semantic_equal"] is False
    witness = {"operation": "map_tool_parameter",
               "from_path": "key", "to_path": "query"}
    diff2 = compare_traces(ref, act, witness=witness)
    assert diff2["tool_routing_errors"] == 0
    assert diff2["semantic_equal"] is True


def test_missing_tool_intent_is_routing_error():
    ref, act = simple_pair()
    act["events"] = [e for e in act["events"]
                     if e.get("event") != "tool_intent"]
    diff = compare_traces(ref, act)
    assert diff["tool_routing_errors"] >= 1
    assert diff["semantic_equal"] is False


# --- protected state ----------------------------------------------------

def test_protected_state_loss_while_ok_is_silent():
    ref, act = simple_pair()
    act["terminal_state"] = {"lookup_result": {"item": "x"}}
    diff = compare_traces(ref, act, ["$.state.request_id"])
    assert diff["protected_state_loss"] == ["$.state.request_id"]
    assert diff["silent_state_loss"] is True
    assert diff["semantic_equal"] is False


def test_protected_state_value_change_is_loss():
    ref, act = simple_pair()
    act["terminal_state"] = dict(act["terminal_state"])
    act["terminal_state"]["request_id"] = "REQ-OTHER"
    diff = compare_traces(ref, act, ["$.state.request_id"])
    assert diff["protected_state_loss"] == ["$.state.request_id"]
    assert diff["silent_state_loss"] is True


def test_unprotected_key_drift_is_not_loss():
    # A key never read on the resume path is drift, not loss: the
    # comparator only checks caller-supplied protected paths.
    ref, act = simple_pair()
    act["terminal_state"] = dict(act["terminal_state"])
    act["terminal_state"]["run_note"] = "drift"
    diff = compare_traces(ref, act, ["$.state.request_id"])
    assert diff["protected_state_loss"] == []
    assert diff["silent_state_loss"] is False
    assert diff["terminal_state_only_actual"] == ["run_note"]


def test_state_key_rename_with_witness_is_no_loss():
    ref, act = simple_pair()
    act["terminal_state"] = {"req_id": "REQ-1",
                             "lookup_result": {"item": "x"}}
    witness = {"operation": "map_state_key",
               "from_path": "$.state.request_id",
               "to_path": "$.state.req_id"}
    diff = compare_traces(ref, act, ["$.state.request_id"],
                          witness=witness)
    assert diff["protected_state_loss"] == []
    assert diff["silent_state_loss"] is False
    assert diff["terminal_state_equal"] is True


def test_state_key_rename_without_witness_is_loss():
    ref, act = simple_pair()
    act["terminal_state"] = {"req_id": "REQ-1",
                             "lookup_result": {"item": "x"}}
    diff = compare_traces(ref, act, ["$.state.request_id"])
    assert diff["protected_state_loss"] == ["$.state.request_id"]
    assert diff["silent_state_loss"] is True


# --- terminal state -----------------------------------------------------

def test_terminal_state_changed_value_listed():
    ref, act = simple_pair()
    act["terminal_state"] = dict(act["terminal_state"])
    act["terminal_state"]["lookup_result"] = {"item": "y"}
    diff = compare_traces(ref, act)
    assert diff["terminal_state_changed"] == ["lookup_result"]
    assert diff["semantic_equal"] is False


# --- blocked / unverifiable / malformed ---------------------------------

def test_blocked_actual_is_not_semantic_equal():
    ref, act = simple_pair()
    act = make_trace([], [], None, status="blocked",
                     blocked_reason="paused node not in the new graph")
    diff = compare_traces(ref, act, ["$.state.request_id"])
    assert diff["actual_status"] == "blocked"
    assert diff["semantic_equal"] is False
    assert diff["exact_equal"] is False
    assert diff["unverifiable"] is False
    assert diff["protected_state_loss"] == ["$.state.request_id"]
    assert diff["silent_state_loss"] is False  # blocked, not silent
    assert any("blocked" in d for d in diff["differences"])


def test_unverifiable_actual():
    ref, act = simple_pair()
    act["status"] = "unverifiable"
    act["blocked_reason"] = "unsupported node kind"
    act["node_path"] = []
    act["events"] = []
    act["terminal_state"] = None
    diff = compare_traces(ref, act)
    assert diff["unverifiable"] is True
    assert diff["semantic_equal"] is False


def test_reference_not_ok_is_unverifiable():
    ref, act = simple_pair()
    ref["status"] = "unverifiable"
    ref["blocked_reason"] = "old graph has no nodes"
    diff = compare_traces(ref, act)
    assert diff["unverifiable"] is True
    assert diff["semantic_equal"] is False


@pytest.mark.parametrize("bad", [
    None, "not-a-trace", 42, [], {"status": "ok"},
    {"status": "ok", "events": [], "node_path": []},  # missing? no: has all 3
])
def test_malformed_inputs_are_unverifiable(bad):
    ref, act = simple_pair()
    # {"status": "ok", "events": [], "node_path": []} is well-formed
    # (empty trace); the rest are malformed.
    diff = compare_traces(bad, act)
    if isinstance(bad, dict) and set(bad) >= {"status", "events", "node_path"}:
        assert diff["unverifiable"] is False
    else:
        assert diff["unverifiable"] is True
        assert diff["malformed_reason"]
    diff2 = compare_traces(ref, bad)
    if isinstance(bad, dict) and set(bad) >= {"status", "events", "node_path"}:
        assert diff2["unverifiable"] is False
    else:
        assert diff2["unverifiable"] is True


def test_unknown_status_is_malformed():
    ref, act = simple_pair()
    act["status"] = "weird"
    diff = compare_traces(ref, act)
    assert diff["unverifiable"] is True
    assert diff["malformed_reason"]


def test_checkpoint_id_mismatch_flagged_not_fatal():
    ref, act = simple_pair()
    act["checkpoint_id"] = "CP-G01-P02"
    diff = compare_traces(ref, act)
    assert diff["checkpoint_ids_match"] is False
    assert diff["semantic_equal"] is True  # ids are metadata, not path


def test_event_signatures_cover_all_event_kinds():
    ref, act = simple_pair()
    assert len(event_signature(ref)) == len(ref["events"])
    assert len(semantic_signature(ref)) == len(ref["events"])
    assert semantic_signature(ref) == semantic_signature(act)


# --- golden spot-checks (real Oracle vs T004 engine) --------------------

def test_golden_control_is_exact_equal(s0_data, labels):
    case = next(c for c in all_cases(s0_data)
                if c["case_id"] == "CTRL-CP-G01-P01")
    ref, act = run_pair(s0_data, case)
    diff = compare_traces(ref, act, labels[case["case_id"]][
        "protected_state_paths"])
    assert diff["exact_equal"] is True
    assert diff["semantic_equal"] is True


def test_golden_compatible_mutation_is_exact_equal(s0_data, labels):
    # M01 rename of an already-completed node: resume path untouched.
    case = next(c for c in all_cases(s0_data)
                if c["case_id"] == "CASE-CP-G01-P01-M01")
    ref, act = run_pair(s0_data, case)
    diff = compare_traces(ref, act, labels[case["case_id"]][
        "protected_state_paths"])
    assert diff["exact_equal"] is True


def test_golden_incompatible_state_rename_is_blocked_with_loss(
        s0_data, labels):
    case = next(c for c in all_cases(s0_data)
                if c["case_id"] == "CASE-CP-G01-P01-M03")
    ref, act = run_pair(s0_data, case)
    diff = compare_traces(ref, act, labels[case["case_id"]][
        "protected_state_paths"])
    assert diff["actual_status"] == "blocked"
    assert diff["protected_state_loss"] == ["$.state.request_id"]
    assert diff["semantic_equal"] is False


def test_golden_migration_node_delete_blocked_raw_semantic_after_witness(
        s0_data, labels):
    # M02 replacement: raw run blocked, witnessed run semantic-equal.
    case = next(c for c in all_cases(s0_data)
                if c["case_id"] == "CASE-CP-G01-P01-M02")
    ref, act = run_pair(s0_data, case)
    label = labels[case["case_id"]]
    diff = compare_traces(ref, act, label["protected_state_paths"])
    assert diff["actual_status"] == "blocked"
    witnessed, err = run_witnessed(s0_data, case)
    assert err is None
    wdiff = compare_traces(ref, witnessed, label["protected_state_paths"],
                           witness=case["migration_witness"])
    assert wdiff["semantic_equal"] is True
    assert wdiff["protected_state_loss"] == []
    assert wdiff["wrong_recovery_node"] is False


def test_golden_migration_tool_rename_ok_raw_semantic_with_witness(
        s0_data, labels):
    # M05 rename on the resume path: raw run ok, exact events differ
    # by tool name only, semantic equal under the witness mapping.
    case = next(c for c in all_cases(s0_data)
                if c["case_id"] == "CASE-CP-G01-P01-M05")
    ref, act = run_pair(s0_data, case)
    label = labels[case["case_id"]]
    diff = compare_traces(ref, act, label["protected_state_paths"],
                          witness=case["migration_witness"])
    assert diff["actual_status"] == "ok"
    assert diff["exact_equal"] is False
    assert diff["semantic_equal"] is True
    assert diff["tool_routing_errors"] == 0
