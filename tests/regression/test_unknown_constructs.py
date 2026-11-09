"""T011 regression: unknown / unsupported constructs must fail closed.

Nothing unknown may ever be scored COMPATIBLE. A blocked or
unverifiable outcome (or a raised ValueError at build time) is the
required behaviour; silently treating the input as unchanged is a
failure. All inputs here are synthetic — no golden fixture is touched.
"""
import copy

import pytest

from resumematrix import cli as cli_mod
from resumematrix.classifier import classify_case, classify_traces
from resumematrix.compare import compare_traces
from resumematrix.engine import resume_new
from resumematrix.engine.validation import (
    resume_hard_problems,
    validate_checkpoint,
    validate_graph,
)

from tests.regression.conftest import case_setup


def test_unknown_node_kind_is_unverifiable(s0_data, graphs, checkpoints,
                                           old_contracts):
    cp = checkpoints["CP-G01-P01"]
    graph = copy.deepcopy(graphs[cp["graph_id"]])
    graph["nodes"][0]["kind"] = "quantum"
    schema, tools = old_contracts
    report = validate_graph(graph)
    assert "unsupported_node_kind" in {p.code for p in
                                       resume_hard_problems(report)}
    ops = cli_mod.build_node_tool_ops(graphs[cp["graph_id"]], tools)
    recorded = cli_mod.build_recorded_calls(cp, graphs[cp["graph_id"]])
    trace = resume_new(copy.deepcopy(cp), graph, schema, tools, ops, recorded)
    assert trace["status"] == "unverifiable"
    assert trace["status"] != "ok"


def test_unknown_graph_shape_is_unverifiable(s0_data, checkpoints,
                                             old_contracts):
    cp = checkpoints["CP-G01-P01"]
    schema, tools = old_contracts
    trace = resume_new(copy.deepcopy(cp),
                       {"graph_id": "X", "nodes": []},
                       schema, tools, {}, [])
    assert trace["status"] == "unverifiable"


def test_unknown_mutation_code_raises(s0_data, graphs, checkpoints,
                                      old_contracts):
    goldens, mutations, _labels = s0_data
    cp = checkpoints["CP-G01-P01"]
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    case = copy.deepcopy(mutations["mutation_cases"][0])
    for bad_code in ("M99", "M07", "", "m01", "M01 "):
        case["mutation_code"] = bad_code
        with pytest.raises(ValueError, match="unknown mutation_code"):
            cli_mod.build_new_contracts(case, cp, graph, schema, tools)
    # The known codes still build (guard must not break the matrix).
    # NOTE (FIX-P1-01): each code needs its own real change dict —
    # reusing the M01 change for M03/M04/M05/M06 now correctly raises
    # ValueError, because those codes' referenced targets are absent
    # from the M01 change.
    for good_code in ("M01", "M02", "M03", "M04", "M05", "M06"):
        good_case = copy.deepcopy(next(
            c for c in mutations["mutation_cases"]
            if c["mutation_code"] == good_code))
        cli_mod.build_new_contracts(good_case, cp, graph, schema, tools)
    case["mutation_code"] = "CTRL"
    cli_mod.build_new_contracts(case, cp, graph, schema, tools)


@pytest.mark.parametrize("code,field,bad_value", [
    # FIX-P1-01: one dangling reference per known mutation code.
    ("M01", "old_node_id", "no.such.node"),
    ("M02", "target_node", "no.such.node"),
    ("M03", "old_state_key", "no_such_key"),
    ("M04", "field", "no_such_field"),
    ("M05", "old_tool_name", "no_such_tool"),
    ("M06", "target_tool", "no_such_tool"),
])
def test_dangling_reference_raises(s0_data, graphs, checkpoints,
                                   old_contracts, code, field, bad_value):
    """FIX-P1-01: a known mutation code whose referenced target does
    not exist in the old contracts must raise ValueError (fail-closed),
    never silently return the old contracts, which downstream would
    score COMPATIBLE. Each case starts from a real frozen case for
    that code and dangles exactly one reference; all inputs are
    synthetic copies — no golden fixture is touched."""
    goldens, mutations, _labels = s0_data
    cp = checkpoints["CP-G01-P01"]
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    case = copy.deepcopy(next(
        c for c in mutations["mutation_cases"]
        if c["mutation_code"] == code))
    assert case["checkpoint_id"] == "CP-G01-P01"
    case["change"][field] = bad_value
    with pytest.raises(ValueError, match=code):
        cli_mod.build_new_contracts(case, cp, graph, schema, tools)


def test_m01_coordinator_repro_now_raises(s0_data, graphs, checkpoints,
                                           old_contracts):
    """FIX-P1-01: the coordinator's exact repro — CASE-CP-G01-P01-M01
    with change.old_node_id pointed at a nonexistent node — must now
    raise ValueError instead of returning contracts identical to the
    old ones apart from the version stamp."""
    goldens, mutations, _labels = s0_data
    cp = checkpoints["CP-G01-P01"]
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    case = copy.deepcopy(next(
        c for c in mutations["mutation_cases"]
        if c["case_id"] == "CASE-CP-G01-P01-M01"))
    case["change"]["old_node_id"] = "no.such.node"
    with pytest.raises(ValueError, match="M01"):
        cli_mod.build_new_contracts(case, cp, graph, schema, tools)


@pytest.mark.parametrize("field,bad_value", [
    ("removed_parameter", "no_such_param"),
    ("renamed_parameter", {"old": "no_such_param", "new": "query_key"}),
])
def test_m06_dangling_parameter_raises(s0_data, graphs, checkpoints,
                                       old_contracts, field, bad_value):
    """FIX-P1-01 (M06, second dangling surface): the target tool
    exists but the named parameter does not — removing or renaming a
    nonexistent parameter must also raise, not silently no-op."""
    goldens, mutations, _labels = s0_data
    cp = checkpoints["CP-G01-P01"]
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    case = copy.deepcopy(next(
        c for c in mutations["mutation_cases"]
        if c["case_id"] == "CASE-CP-G01-P01-M06"))
    case["change"]["removed_parameter"] = None
    case["change"]["renamed_parameter"] = None
    case["change"][field] = bad_value
    with pytest.raises(ValueError, match="M06"):
        cli_mod.build_new_contracts(case, cp, graph, schema, tools)


@pytest.mark.parametrize("removed,renamed,added", [
    # FIX-N02: an M06 change naming no parameter operation at all.
    (None, None, None),
    # The exact N-02 repro shape: renamed_parameter present but {}.
    (None, {}, None),
    # Empty-string removed is also "no operation named".
    ("", {}, None),
])
def test_m06_empty_parameter_op_raises(s0_data, graphs, checkpoints,
                                       old_contracts, removed, renamed,
                                       added):
    """FIX-N02: an M06 change that names no parameter operation
    (removed_parameter, renamed_parameter and added_parameter all
    missing or empty — including renamed_parameter: {}) must raise
    ValueError (fail-closed, same as P1-01), not silently return the
    old tool contracts with only the version stamp bumped, which
    downstream would score COMPATIBLE. All inputs are synthetic
    copies — no golden fixture is touched."""
    goldens, mutations, _labels = s0_data
    cp = checkpoints["CP-G01-P01"]
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    case = copy.deepcopy(next(
        c for c in mutations["mutation_cases"]
        if c["case_id"] == "CASE-CP-G01-P01-M06"))
    case["change"]["removed_parameter"] = removed
    case["change"]["renamed_parameter"] = renamed
    case["change"]["added_parameter"] = added
    with pytest.raises(ValueError, match="M06.*no parameter operation"):
        cli_mod.build_new_contracts(case, cp, graph, schema, tools)


@pytest.mark.parametrize("case_id", [
    "CASE-CP-G01-P01-M06",  # removed-only
    "CASE-CP-G01-P02-M06",  # added-only
    "CASE-CP-G01-P03-M06",  # renamed-only
])
def test_m06_single_parameter_op_still_builds(s0_data, graphs, checkpoints,
                                              old_contracts, case_id):
    """FIX-N02 guard: each legitimate frozen M06 shape names exactly
    one parameter operation, so all three must still build. In
    particular the added-only shape has removed_parameter and
    renamed_parameter both absent — a removed+renamed-only emptiness
    check would wrongly reject it, which is why the FIX-N02 guard
    counts added_parameter too. All inputs are frozen cases read
    through the loader; nothing is written back."""
    goldens, mutations, _labels = s0_data
    case = copy.deepcopy(next(
        c for c in mutations["mutation_cases"]
        if c["case_id"] == case_id))
    cp = checkpoints[case["checkpoint_id"]]
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    new_graph, _new_schema, new_tools = cli_mod.build_new_contracts(
        case, cp, graph, schema, tools)
    assert new_graph is not None
    assert new_tools is not None


def test_unknown_witness_operation_returns_error(s0_data, graphs,
                                                 checkpoints, old_contracts):
    cp = checkpoints["CP-G01-P01"]
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    witness = {"operation": "teleport",
               "from_path": "$.graph.nodes.start",
               "to_path": "$.graph.nodes.elsewhere"}
    snapshot = copy.deepcopy(cp)
    error = cli_mod.apply_witness(
        witness, copy.deepcopy(cp), copy.deepcopy(graph),
        copy.deepcopy(schema), copy.deepcopy(tools), [])
    assert isinstance(error, str)
    assert error.startswith("unknown witness operation")
    # The caller's objects are untouched when the witness is rejected.
    assert cp == snapshot


@pytest.mark.parametrize("field,value,report_invalid", [
    # paused_at / contract_version are caught by the checkpoint validator.
    ("paused_at", "MID_AIR", True),
    ("contract_version", "resumematrix/v9", True),
    # An unknown paused node id passes the shape regex but the engine
    # cannot find a resume start, so the resume itself must block.
    ("paused_node_id", "no.such.node", False),
])
def test_unknown_checkpoint_fields_fail_closed(s0_data, graphs, checkpoints,
                                               old_contracts, field, value,
                                               report_invalid):
    cp = copy.deepcopy(checkpoints["CP-G01-P01"])
    cp[field] = value
    schema, tools = old_contracts
    graph = graphs[cp["graph_id"]]
    report = validate_checkpoint(cp)
    assert report.valid is (not report_invalid)
    ops = cli_mod.build_node_tool_ops(graph, tools)
    recorded = cli_mod.build_recorded_calls(
        checkpoints["CP-G01-P01"], graph)
    trace = resume_new(cp, graph, schema, tools, ops, recorded)
    assert trace["status"] in ("blocked", "unverifiable")
    assert trace["status"] != "ok"


def test_unknown_pending_kind_fail_closed(s0_data, graphs, checkpoints,
                                          old_contracts):
    cp = copy.deepcopy(checkpoints["CP-G01-P03"])
    cp["pending_action"] = {"kind": "telepathy"}
    schema, tools = old_contracts
    graph = graphs[cp["graph_id"]]
    report = validate_checkpoint(cp)
    assert "bad_pending_kind" in {p.code for p in report.problems}
    ops = cli_mod.build_node_tool_ops(graph, tools)
    trace = resume_new(cp, graph, schema, tools, ops, [])
    assert trace["status"] != "ok"


def test_classifier_fail_closed_on_empty_and_malformed(s0_data, graphs,
                                                       checkpoints,
                                                       old_contracts):
    from oracle.reference_oracle import resume_old

    cp = checkpoints["CP-G01-P01"]
    graph = graphs[cp["graph_id"]]
    _schema, tools = old_contracts
    reference = resume_old(cp, graph, tools)
    assert reference["status"] == "ok"

    assert classify_case({})["classification"] == "UNVERIFIABLE"
    assert classify_case(
        {"malformed_reason": "trace is not an object"}
    )["classification"] == "UNVERIFIABLE"
    # An actual trace with an unknown status can never classify.
    diff, result, _ = classify_traces(
        reference,
        {"status": "bogus", "events": [], "node_path": [],
         "terminal_state": None})
    assert diff["unverifiable"] is True
    assert result["classification"] == "UNVERIFIABLE"
    # A blocked reference trace is unverifiable, not compatible.
    diff = compare_traces({"status": "blocked", "events": [],
                           "node_path": [], "terminal_state": None},
                          reference)
    assert classify_case(diff)["classification"] == "UNVERIFIABLE"


def test_unknown_recorded_tool_call_blocks_resume(s0_data):
    """A recorded call the new contract cannot attribute must block,
    not be silently replayed as if it had succeeded."""
    cp, new_graph, new_schema, new_tools, ops, recorded = case_setup(
        s0_data, "CASE-CP-G01-P03-M01")
    assert recorded, "fixture case must have a recorded tool call"
    assert new_graph is not None
    # Re-run against the OLD contracts so the only unknown is the call.
    goldens, _m, _l = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    old_graph = graphs[cp["graph_id"]]
    schema, tools = goldens["state_schema"], goldens["tool_contracts"]
    bad = copy.deepcopy(recorded)
    bad[0]["operation_id"] = "nope.v9"
    bad[0]["tool_name"] = "nope"
    trace = resume_new(copy.deepcopy(cp), old_graph, schema, tools,
                       ops, bad)
    assert trace["status"] == "blocked"
    assert "nope.v9" in (trace.get("blocked_reason") or "")
    bad_params = copy.deepcopy(recorded)
    bad_params[0]["parameters"] = {"key": 12345}
    trace = resume_new(copy.deepcopy(cp), old_graph, schema, tools,
                       ops, bad_params)
    assert trace["status"] == "blocked"


def test_p1_02_coordinator_repro_now_raises(s0_data, graphs, checkpoints):
    """FIX-P1-02: the coordinator's exact repro — CP-G01-P03 with
    state.lookup_key AND state.lookup_result deleted — must now raise
    ValueError instead of silently returning [] (which dropped the one
    completed tool.lookup call and skipped its M05/M06 re-verification).
    All inputs are synthetic copies — no golden fixture is touched."""
    cp = copy.deepcopy(checkpoints["CP-G01-P03"])
    graph = graphs[cp["graph_id"]]
    assert cli_mod.build_recorded_calls(
        copy.deepcopy(checkpoints["CP-G01-P03"]), graph)
    del cp["state"]["lookup_key"]
    del cp["state"]["lookup_result"]
    with pytest.raises(ValueError, match="build_recorded_calls"):
        cli_mod.build_recorded_calls(cp, graph)


def test_p1_02_coordinator_repro_message_names_call(s0_data, graphs,
                                                    checkpoints):
    """FIX-P1-02: the raised error must name the unparseable call and
    the checkpoint, so the failure is diagnosable, not just loud."""
    cp = copy.deepcopy(checkpoints["CP-G01-P03"])
    graph = graphs[cp["graph_id"]]
    del cp["state"]["lookup_key"]
    del cp["state"]["lookup_result"]
    with pytest.raises(ValueError) as exc:
        cli_mod.build_recorded_calls(cp, graph)
    assert "tool.lookup" in str(exc.value)
    assert "CP-G01-P03" in str(exc.value)


@pytest.mark.parametrize("drop", ["lookup_key", "lookup_result"])
def test_p1_02_single_missing_still_derives(s0_data, graphs, checkpoints,
                                            drop):
    """FIX-P1-02: only the DOUBLE-missing case is unparseable. With
    exactly one derivation basis left, the completed call must still
    be recorded with the same parameter as the frozen baseline."""
    cp = copy.deepcopy(checkpoints["CP-G01-P03"])
    graph = graphs[cp["graph_id"]]
    baseline = cli_mod.build_recorded_calls(copy.deepcopy(cp), graph)
    assert len(baseline) == 1
    del cp["state"][drop]
    recorded = cli_mod.build_recorded_calls(cp, graph)
    assert recorded == baseline
    assert recorded[0]["parameters"] == {"key": "synthetic-item-03"}


def test_p1_02_result_without_item_still_raises(s0_data, graphs,
                                                checkpoints):
    """FIX-P1-02: lookup_result present but carrying no item is the
    same as double-missing — lookup_key absent and
    lookup_result.item absent — so it must also raise."""
    cp = copy.deepcopy(checkpoints["CP-G01-P03"])
    graph = graphs[cp["graph_id"]]
    del cp["state"]["lookup_key"]
    cp["state"]["lookup_result"] = {}
    with pytest.raises(ValueError, match="build_recorded_calls"):
        cli_mod.build_recorded_calls(cp, graph)


def test_p1_02_enrich_double_missing_raises(s0_data, graphs, checkpoints):
    """FIX-P1-02: the same fail-closed rule covers tool.enrich, whose
    parameter is derived from the same two bases (CP-G04-P02 has both
    tool.lookup and tool.enrich completed)."""
    cp = copy.deepcopy(checkpoints["CP-G04-P02"])
    graph = graphs[cp["graph_id"]]
    baseline = cli_mod.build_recorded_calls(copy.deepcopy(cp), graph)
    assert [c["node_id"] for c in baseline] == [
        "tool.lookup", "tool.enrich"]
    del cp["state"]["lookup_key"]
    del cp["state"]["lookup_result"]
    with pytest.raises(ValueError, match="build_recorded_calls"):
        cli_mod.build_recorded_calls(cp, graph)


def test_p1_02_double_missing_fails_matrix_loudly(s0_data, graphs,
                                                  checkpoints):
    """FIX-P1-02: run_matrix_data must not silently complete the
    matrix when a checkpoint's recorded history is unparseable — the
    ValueError from build_recorded_calls must propagate, not be
    swallowed into a scored row."""
    goldens, mutations, labels_doc = s0_data
    bad_goldens = copy.deepcopy(goldens)
    for bad_cp in bad_goldens["checkpoints"]:
        if bad_cp["checkpoint_id"] == "CP-G01-P03":
            del bad_cp["state"]["lookup_key"]
            del bad_cp["state"]["lookup_result"]
    with pytest.raises(ValueError, match="build_recorded_calls"):
        cli_mod.run_matrix_data(bad_goldens, mutations, labels_doc)


def test_unknown_state_key_in_protected_read_blocks(s0_data, graphs,
                                                    checkpoints,
                                                    old_contracts):
    """A checkpoint whose protected read key is absent from the new
    schema must block (silent loss), never resume as COMPATIBLE."""
    cp = copy.deepcopy(checkpoints["CP-G01-P01"])
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    # Drop the protected key from the schema (properties AND required,
    # so the schema itself stays valid and the engine reaches the
    # protected-read check instead of the schema check).
    new_schema = copy.deepcopy(schema)
    new_schema["properties"] = {
        k: v for k, v in schema["properties"].items()
        if k != "request_id"}
    new_schema["required"] = [k for k in schema.get("required", [])
                              if k != "request_id"]
    ops = cli_mod.build_node_tool_ops(graph, tools)
    recorded = cli_mod.build_recorded_calls(cp, graph)
    trace = resume_new(cp, graph, new_schema, tools, ops, recorded)
    assert trace["status"] == "blocked"
    assert trace["state_loss_paths"] == ["$.state.request_id"]
    assert "request_id" in (trace.get("blocked_reason") or "")
