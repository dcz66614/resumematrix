"""Unit + derivation tests for the T006 witness generator.

Covers: per-operation application semantics (on deep copies only),
derivation against the frozen fixture witnesses (cross-check only --
the generator never reads them), fail-closed behaviour, minimality,
verification of both blocked and ok MIGRATION_REQUIRED cases, and
the independence guarantee (deleting the fixture witness must not
change what is generated).
"""
import copy

import pytest

from resumematrix.witness import (
    OPERATIONS,
    apply_witness,
    build_minimal_witness,
    build_minimal_witness_detailed,
    check_minimal,
    verify_witness,
    witness_for_case,
)
from resumematrix.classifier import classify_case, confusion_matrix
from resumematrix.compare import compare_traces
from resumematrix.engine import resume_new
from resumematrix import cli as cli_mod

from tests.witness.conftest import (
    all_cases,
    case_by_id,
    case_inputs,
    raw_diff_for,
    run_pair,
    witness_kwargs,
)


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------

def _gen(s0_data, case):
    ref, act = run_pair(s0_data, case)
    diff = raw_diff_for(s0_data, case, ref, act)
    kw = witness_kwargs(s0_data, case, ref, act, diff)
    return ref, act, diff, build_minimal_witness(diff, **kw), kw


def _fixture_witness_triple(case):
    w = case.get("migration_witness") or {}
    return (w.get("operation"), w.get("from_path"), w.get("to_path"))


def _generated_triple(witness):
    if witness is None:
        return None
    return (witness.get("operation"), witness.get("from_path"),
            witness.get("to_path"))


def _verify_kwargs(s0_data, case):
    cp, og, ng, ns, nt, ops, rec = case_inputs(s0_data, case)
    _, _, labels_doc = s0_data
    labels = {i["case_id"]: i for i in labels_doc["labels"]}
    return {
        "checkpoint": cp,
        "new_graph": ng,
        "new_schema": ns,
        "new_tools": nt,
        "node_tool_ops": ops,
        "recorded_calls": rec,
        "protected_state_paths":
            labels[case["case_id"]].get("protected_state_paths") or [],
    }


# ----------------------------------------------------------------------
# Application semantics (one operation at a time, copies only)
# ----------------------------------------------------------------------

def test_apply_map_node_rewrites_paused_and_completed():
    witness = {"operation": "map_node",
               "from_path": "$.graph.nodes.prepare",
               "to_path": "$.graph.nodes.prepare.v2"}
    cp = {"checkpoint_id": "CP-X", "paused_node_id": "prepare",
          "completed_path": ["start", "prepare"], "state": {}}
    original = copy.deepcopy(cp)
    assert apply_witness(witness, cp, {"nodes": []}, {}, [], []) is None
    assert cp["paused_node_id"] == "prepare.v2"
    assert cp["completed_path"] == ["start", "prepare.v2"]
    # The caller's *other* objects are untouched: only the handed-in
    # copy was mutated (here cp itself is the copy; original proves
    # the pre-image).
    assert original["paused_node_id"] == "prepare"


def test_apply_map_state_key_rewrites_state_and_graph():
    witness = {"operation": "map_state_key",
               "from_path": "$.state.lookup_result",
               "to_path": "$.state.lookup_result_v2"}
    cp = {"state": {"lookup_result": {"item": "x"}, "other": 1}}
    graph = {"nodes": [{"node_id": "a", "reads": ["lookup_result"],
                        "writes": ["lookup_result"]}]}
    assert apply_witness(witness, cp, graph, {}, [], []) is None
    assert cp["state"] == {"lookup_result_v2": {"item": "x"}, "other": 1}
    assert graph["nodes"][0]["reads"] == ["lookup_result_v2"]
    assert graph["nodes"][0]["writes"] == ["lookup_result_v2"]


def test_apply_cast_state_value_integral_and_lossy():
    ok_w = {"operation": "cast_state_value",
            "from_path": "$.state.score", "to_path": "$.state.score"}
    cp = {"state": {"score": 4.0}}
    assert apply_witness(ok_w, cp, {"nodes": []}, {}, [], []) is None
    assert cp["state"]["score"] == 4 and isinstance(cp["state"]["score"], int)
    cp = {"state": {"score": 2.5}}
    err = apply_witness(ok_w, cp, {"nodes": []}, {}, [], [])
    assert err is not None and "cannot be cast" in err
    assert cp["state"]["score"] == 2.5  # lossy value left untouched
    cp = {"state": {}}
    assert apply_witness(ok_w, cp, {"nodes": []}, {}, [], []) is not None
    cp = {"state": {"score": True}}
    assert apply_witness(ok_w, cp, {"nodes": []}, {}, [], []) is not None


def test_apply_map_tool_name_pending_and_recorded():
    witness = {"operation": "map_tool_name",
               "from_path": "lookup", "to_path": "find_item"}
    cp = {"pending_action": {"tool_name": "lookup", "parameters": {}}}
    recorded = [{"tool_name": "lookup", "operation_id": "catalog.lookup.v1"},
                {"tool_name": "other", "operation_id": "x.v1"}]
    assert apply_witness(witness, cp, {"nodes": []}, {}, [], recorded) is None
    assert cp["pending_action"]["tool_name"] == "find_item"
    assert recorded[0]["tool_name"] == "find_item"
    assert recorded[1]["tool_name"] == "other"


def test_apply_map_tool_parameter_pending_and_recorded():
    witness = {"operation": "map_tool_parameter",
               "from_path": "key", "to_path": "query_key"}
    cp = {"pending_action": {"parameters": {"key": "synthetic-item-01"}}}
    recorded = [{"parameters": {"key": "v1"}}, {"parameters": {"other": 1}}]
    assert apply_witness(witness, cp, {"nodes": []}, {}, [], recorded) is None
    assert cp["pending_action"]["parameters"] == {"query_key": "synthetic-item-01"}
    assert recorded[0]["parameters"] == {"query_key": "v1"}
    assert recorded[1]["parameters"] == {"other": 1}


def test_apply_unknown_operation_is_error():
    err = apply_witness({"operation": "teleport"}, {"state": {}},
                        {"nodes": []}, {}, [], [])
    assert err is not None and "unknown witness operation" in err
    assert apply_witness(None, {"state": {}}, {"nodes": []}, {}, [], []) is not None


def test_apply_never_touches_originals_when_given_copies(s0_data):
    case = case_by_id(s0_data, "CASE-CP-G01-P03-M03")
    ref, act, diff, witness, kw = _gen(s0_data, case)
    assert witness is not None
    cp, og, ng, ns, nt, ops, rec = case_inputs(s0_data, case)
    before = (copy.deepcopy(cp), copy.deepcopy(ng), copy.deepcopy(ns),
              copy.deepcopy(nt), copy.deepcopy(rec))
    cp2, g2, s2, t2, rec2 = (copy.deepcopy(cp), copy.deepcopy(ng),
                             copy.deepcopy(ns), copy.deepcopy(nt),
                             copy.deepcopy(rec))
    assert apply_witness(witness, cp2, g2, s2, t2, rec2) is None
    # The copies changed (the witness did something), the originals did not.
    assert (cp, ng, ns, nt, rec) == before
    assert cp2 != cp or g2 != ng


# ----------------------------------------------------------------------
# Derivation: one MIGRATION_REQUIRED case per operation, incl. the
# AFTER_NODE paused-node rename the probe first missed.
# ----------------------------------------------------------------------

@pytest.mark.parametrize("case_id", [
    "CASE-CP-G01-P05-M01",  # map_node, paused node renamed (BEFORE_TOOL_DISPATCH)
    "CASE-CP-G01-P02-M01",  # map_node, AFTER_NODE pause (renamed paused node absent from ref path)
    "CASE-CP-G01-P01-M02",  # map_node, deleted node with replacement
    "CASE-CP-G01-P03-M03",  # map_state_key
    "CASE-CP-G01-P02-M04",  # cast_state_value
    "CASE-CP-G01-P01-M05",  # map_tool_name
    "CASE-CP-G01-P03-M06",  # map_tool_parameter
])
def test_derivation_matches_frozen_witness(s0_data, case_id):
    case = case_by_id(s0_data, case_id)
    _, _, _, witness, _ = _gen(s0_data, case)
    assert witness is not None, f"no witness derived for {case_id}"
    assert _generated_triple(witness) == _fixture_witness_triple(case)
    assert witness["witness_id"] == f"WIT-{case_id}"
    assert witness["checkpoint_id"] == case["checkpoint_id"]
    assert witness["mutation_class"] == case["mutation_class"]
    assert witness["operation"] in OPERATIONS
    assert witness["precondition"] and witness["expected_semantic_effect"]


def test_generator_never_reads_fixture_witness(s0_data):
    """Deleting migration_witness from the case must not change output."""
    case = case_by_id(s0_data, "CASE-CP-G01-P03-M03")
    _, _, _, witness_with, _ = _gen(s0_data, case)
    stripped = copy.deepcopy(case)
    stripped.pop("migration_witness", None)
    ref, act = run_pair(s0_data, stripped)
    diff = raw_diff_for(s0_data, stripped, ref, act)
    kw = witness_kwargs(s0_data, stripped, ref, act, diff)
    witness_without = build_minimal_witness(diff, **kw)
    assert witness_with is not None and witness_without is not None
    assert _generated_triple(witness_with) == _generated_triple(witness_without)
    assert witness_with == witness_without


def test_derivation_is_deterministic(s0_data):
    case = case_by_id(s0_data, "CASE-CP-G02-P04-M06")
    assert _gen(s0_data, case)[3] == _gen(s0_data, case)[3]


# ----------------------------------------------------------------------
# Fail-closed
# ----------------------------------------------------------------------

@pytest.mark.parametrize("case_id", [
    "CASE-CP-G01-P01-M03",  # M03 INCOMPATIBLE: rename, no declared mapping
    "CASE-CP-G01-P04-M03",  # M03 INCOMPATIBLE: rename, no declared mapping
    "CASE-CP-G01-P03-M01",  # M01 INCOMPATIBLE: semantic_key changed
])
def test_no_witness_without_declared_mapping_or_identity(s0_data, case_id):
    case = case_by_id(s0_data, case_id)
    _, _, _, witness, _ = _gen(s0_data, case)
    assert witness is None


def test_no_witness_for_lossy_cast(s0_data):
    # Genuine M04 INCOMPATIBLE case: score 2.5 cannot narrow to integer.
    case = case_by_id(s0_data, "CASE-CP-G01-P03-M04")
    _, _, _, witness, _ = _gen(s0_data, case)
    assert witness is None


def test_no_witness_when_operation_id_changed(s0_data):
    # M05 INCOMPATIBLE: tool renamed AND operation_id changed.
    case = next(c for c in all_cases(s0_data)
                if c["mutation_code"] == "M05"
                and c["expected_class"] == "INCOMPATIBLE")
    _, _, _, witness, _ = _gen(s0_data, case)
    assert witness is None


def test_no_witness_when_required_parameter_removed(s0_data):
    # M06 INCOMPATIBLE: required parameter removed, no replacement.
    case = next(c for c in all_cases(s0_data)
                if c["mutation_code"] == "M06"
                and c["expected_class"] == "INCOMPATIBLE")
    _, _, _, witness, _ = _gen(s0_data, case)
    assert witness is None


def test_no_witness_when_raw_run_exactly_equal(s0_data):
    # COMPATIBLE cases: raw run already exactly equal, even when a
    # rename exists off the resume path (e.g. renamed completed node).
    compat = [c for c in all_cases(s0_data)
              if c["expected_class"] == "COMPATIBLE"]
    assert len(compat) == 72
    for case in compat:
        _, _, diff, witness, _ = _gen(s0_data, case)
        assert diff["exact_equal"] is True
        assert witness is None, case["case_id"]


def test_no_witness_for_unverifiable_or_malformed_diff(s0_data):
    case = case_by_id(s0_data, "CASE-CP-G01-P01-M02")
    ref, act = run_pair(s0_data, case)
    diff = raw_diff_for(s0_data, case, ref, act)
    kw = witness_kwargs(s0_data, case, ref, act, diff)
    bad = dict(diff, unverifiable=True)
    assert build_minimal_witness(bad, **kw) is None
    bad = dict(diff, reference_status="blocked")
    assert build_minimal_witness(bad, **kw) is None
    assert build_minimal_witness(None, **kw) is None
    assert build_minimal_witness({}, **kw) is None
    detailed = build_minimal_witness_detailed({}, **kw)
    assert detailed["witness"] is None and detailed["note"]


def test_ambiguous_candidates_fail_closed():
    """Two implicated renames at once -> no witness (ambiguous)."""
    from resumematrix.witness import build_minimal_witness as bmw
    diff = {
        "reference_status": "ok", "actual_status": "blocked",
        "exact_equal": False, "unverifiable": False,
        "malformed_reason": None,
        "node_path_reference": ["prepare", "tool.lookup"],
        "protected_state_loss": [], "terminal_state_only_reference": [],
        "tool_intent_reference": [],
    }
    old_graph = {"nodes": [
        {"node_id": "prepare", "semantic_key": "prepare"},
        {"node_id": "tool.lookup", "semantic_key": "lookup"}]}
    new_graph = {"nodes": [
        {"node_id": "prepare.v2", "semantic_key": "prepare"},
        {"node_id": "tool.lookup.v2", "semantic_key": "lookup"}]}
    witness = bmw(diff, case_id="CASE-SYNTH-AMB", checkpoint_id="CP-SYNTH",
                  mutation_class="M01_NODE_RENAME", case={"change": {}},
                  checkpoint={"checkpoint_id": "CP-SYNTH",
                              "paused_node_id": "prepare", "state": {}},
                  old_graph=old_graph, new_graph=new_graph,
                  old_schema={"properties": {}}, new_schema={"properties": {}},
                  old_tools=[], new_tools=[], recorded_calls=[])
    assert witness is None


# ----------------------------------------------------------------------
# Verification: blocked and ok MIGRATION_REQUIRED cases
# ----------------------------------------------------------------------

def test_verify_blocked_migration_case(s0_data):
    # 38 of the 48 MIGRATION_REQUIRED cases have a blocked raw run.
    case = case_by_id(s0_data, "CASE-CP-G01-P01-M02")
    ref, act, diff, witness, _ = _gen(s0_data, case)
    assert act["status"] == "blocked"
    assert witness is not None
    vk = _verify_kwargs(s0_data, case)
    verification = verify_witness(witness, ref, act, resume_new_fn=resume_new, **vk)
    assert verification["validated"] is True
    assert verification["apply_error"] is None
    assert verification["witnessed_status"] == "ok"
    assert verification["witnessed_diff"]["semantic_equal"] is True
    assert verification["classification"] == "MIGRATION_REQUIRED"
    ok, reason = check_minimal(witness, diff, verification)
    assert ok, reason


def test_verify_ok_migration_case_tool_rename(s0_data):
    # 8x M05 tool renames have an ok raw run (only the tool name differs).
    case = case_by_id(s0_data, "CASE-CP-G01-P01-M05")
    ref, act, diff, witness, _ = _gen(s0_data, case)
    assert act["status"] == "ok"
    assert diff["exact_equal"] is False
    assert witness is not None
    vk = _verify_kwargs(s0_data, case)
    verification = verify_witness(witness, ref, act, resume_new_fn=resume_new, **vk)
    assert verification["validated"] is True
    assert verification["classification"] == "MIGRATION_REQUIRED"
    ok, reason = check_minimal(witness, diff, verification)
    assert ok, reason


def test_verify_ok_migration_case_parameter_rename(s0_data):
    # 2x M06 parameter renames have an ok raw run.
    ok_m06 = []
    for c in all_cases(s0_data):
        if c["mutation_code"] == "M06" and c["expected_class"] == "MIGRATION_REQUIRED":
            ref, act = run_pair(s0_data, c)
            if act["status"] == "ok":
                ok_m06.append(c["case_id"])
    assert len(ok_m06) == 2
    for case_id in ok_m06:
        case = case_by_id(s0_data, case_id)
        ref, act, diff, witness, _ = _gen(s0_data, case)
        assert witness is not None
        vk = _verify_kwargs(s0_data, case)
        verification = verify_witness(witness, ref, act, resume_new_fn=resume_new, **vk)
        assert verification["validated"] is True, case_id
        assert verification["classification"] == "MIGRATION_REQUIRED", case_id


def test_witness_for_case_full_pipeline(s0_data):
    for case_id, expected in [("CASE-CP-G01-P01-M02", "MIGRATION_REQUIRED"),
                              ("CASE-CP-G01-P01-M03", "INCOMPATIBLE"),
                              ("CASE-CP-G01-P01-M01", "COMPATIBLE")]:
        case = case_by_id(s0_data, case_id)
        ref, act, diff, _, kw = _gen(s0_data, case)
        vk = _verify_kwargs(s0_data, case)
        out = witness_for_case(
            case, ref, act, diff, checkpoint=vk["checkpoint"],
            old_graph=kw["old_graph"], new_graph=vk["new_graph"],
            old_schema=kw["old_schema"], new_schema=vk["new_schema"],
            old_tools=kw["old_tools"], new_tools=vk["new_tools"],
            node_tool_ops=vk["node_tool_ops"],
            recorded_calls=vk["recorded_calls"],
            protected_state_paths=vk["protected_state_paths"],
            resume_new_fn=resume_new)
        assert out["classification"] == expected, (case_id, out)
        assert out["derivation_note"]
        if expected == "MIGRATION_REQUIRED":
            assert out["witness"] is not None
            assert out["verification"]["validated"] is True
        else:
            assert out["witness"] is None or not (
                out["verification"] or {}).get("validated", False)


def test_check_minimal_rejects_unneeded_and_unverified(s0_data):
    case = case_by_id(s0_data, "CASE-CP-G01-P01-M02")
    ref, act, diff, witness, _ = _gen(s0_data, case)
    ok, _ = check_minimal(witness, diff, {"validated": False})
    assert ok is False
    ok, _ = check_minimal(None, diff, {"validated": True})
    assert ok is False
    ok, _ = check_minimal({"operation": "teleport"}, diff, {"validated": True})
    assert ok is False
    # A witness is not minimal when the raw run was already exact.
    compat = case_by_id(s0_data, "CASE-CP-G01-P01-M01")
    _, _, cdiff, _, _ = _gen(s0_data, compat)
    assert cdiff["exact_equal"] is True
    ok, _ = check_minimal(witness, cdiff, {"validated": True})
    assert ok is False


def test_verify_never_mutates_inputs(s0_data):
    case = case_by_id(s0_data, "CASE-CP-G01-P03-M03")
    ref, act, diff, witness, _ = _gen(s0_data, case)
    vk = _verify_kwargs(s0_data, case)
    before = copy.deepcopy(vk)
    before_ref = copy.deepcopy(ref)
    verify_witness(witness, ref, act, resume_new_fn=resume_new, **vk)
    assert vk == before
    assert ref == before_ref
