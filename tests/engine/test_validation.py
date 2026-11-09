"""T004 validation / whitelist tests: the restricted DSL is enforced."""
import copy

from resumematrix.engine import (
    ALLOWED_NODE_KINDS,
    build_whitelist,
    validate_checkpoint,
    validate_graph,
    validate_state_schema,
    validate_tool_contracts,
)


def test_whitelist_is_exactly_the_six_frozen_kinds():
    assert ALLOWED_NODE_KINDS == {
        "start", "task", "conditional", "approval", "tool", "terminal"}


def test_valid_g01_graph_passes(graphs, s0_data):
    goldens, _, _ = s0_data
    report = validate_graph(graphs["G01-linear"])
    assert report.valid, report.problems
    wl = build_whitelist(graphs["G01-linear"], goldens["state_schema"],
                         goldens["tool_contracts"])
    assert wl["node_kinds"] == sorted(ALLOWED_NODE_KINDS)
    assert wl["node_ids"] == ["prepare", "start", "task.finalize",
                              "terminal", "tool.lookup"]
    assert wl["tool_operation_ids"] == ["catalog.archive.v1",
                                        "catalog.enrich.v1",
                                        "catalog.lookup.v1"]
    assert wl["pause_positions"] == sorted(
        ["BEFORE_NODE", "AFTER_NODE", "WAITING_APPROVAL",
         "WAITING_TOOL_RESULT", "BEFORE_TOOL_DISPATCH", "AFTER_TOOL_RESULT"])
    assert "lookup_key" in wl["state_keys"]


def test_all_four_templates_validate(graphs):
    for gid in ("G01-linear", "G02-conditional", "G03-approval",
                "G04-tool-chain"):
        assert validate_graph(graphs[gid]).valid, gid


def test_unknown_node_kind_is_hard_problem(graphs):
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][1]["kind"] = "agent_loop"
    report = validate_graph(graph)
    assert not report.valid
    assert any(p.code == "unsupported_node_kind" for p in report.problems)


def test_duplicate_node_id_and_semantic_key(graphs):
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"].append(copy.deepcopy(graph["nodes"][1]))
    report = validate_graph(graph)
    assert not report.valid
    codes = {p.code for p in report.problems}
    assert "duplicate_node_id" in codes
    assert "duplicate_semantic_key" in codes


def test_code_like_node_field_is_rejected(graphs):
    for bad_field in ("code", "expression", "script", "eval", "function"):
        graph = copy.deepcopy(graphs["G01-linear"])
        graph["nodes"][1][bad_field] = "print('x')"
        report = validate_graph(graph)
        assert not report.valid, bad_field
        assert any(p.code == "node_code_field" for p in report.problems), bad_field


def test_node_may_not_declare_an_explicit_outcome(graphs):
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][1]["returns"] = "ok"
    report = validate_graph(graph)
    assert not report.valid
    assert any(p.code == "node_explicit_outcome" for p in report.problems)


def test_node_may_not_explicitly_return_unverifiable(graphs):
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][1]["outcome"] = "UNVERIFIABLE"
    report = validate_graph(graph)
    assert not report.valid
    assert any(p.code in ("node_explicit_outcome",
                          "node_explicit_unverifiable")
               for p in report.problems)
    # Even a plain string value of UNVERIFIABLE on a node is rejected.
    graph2 = copy.deepcopy(graphs["G01-linear"])
    graph2["nodes"][1]["result"] = "UNVERIFIABLE"
    report2 = validate_graph(graph2)
    assert not report2.valid


def test_branches_only_on_conditional_and_terminal_next_null(graphs):
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][1]["branches"] = {"true": "terminal"}
    assert not validate_graph(graph).valid
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][-1]["next"] = "start"
    report = validate_graph(graph)
    assert not report.valid
    assert any(p.code == "terminal_next_not_null" for p in report.problems)


def test_start_count_and_entry_node(graphs):
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][0]["kind"] = "task"
    assert any(p.code == "start_count"
               for p in validate_graph(graph).problems)
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["entry_node"] = "no-such-node"
    assert any(p.code == "bad_entry_node"
               for p in validate_graph(graph).problems)


def test_node_and_edge_bounds(graphs):
    graph = copy.deepcopy(graphs["G01-linear"])
    node = copy.deepcopy(graph["nodes"][1])
    for i in range(60):
        extra = copy.deepcopy(node)
        extra["node_id"] = f"extra{i}"
        extra["semantic_key"] = f"extra-{i}"
        graph["nodes"].append(extra)
    assert any(p.code == "too_many_nodes"
               for p in validate_graph(graph).problems)


def test_checkpoint_validation_covers_all_six_pause_positions(checkpoints):
    positions = {c["paused_at"] for c in checkpoints.values()}
    assert positions == {"BEFORE_NODE", "AFTER_NODE", "WAITING_APPROVAL",
                         "WAITING_TOOL_RESULT", "BEFORE_TOOL_DISPATCH",
                         "AFTER_TOOL_RESULT"}
    for cp in checkpoints.values():
        assert validate_checkpoint(cp).valid, cp["checkpoint_id"]
    bad = copy.deepcopy(next(iter(checkpoints.values())))
    bad["paused_at"] = "MID_NODE"
    assert not validate_checkpoint(bad).valid
    bad2 = copy.deepcopy(next(iter(checkpoints.values())))
    bad2["pending_action"] = {"kind": "teleport"}
    assert not validate_checkpoint(bad2).valid


def test_state_schema_rejects_unsupported_type(s0_data):
    goldens, _, _ = s0_data
    schema = copy.deepcopy(goldens["state_schema"])
    schema["properties"]["score"] = {"type": "datetime"}
    report = validate_state_schema(schema)
    assert not report.valid
    assert any(p.code == "unsupported_state_type" for p in report.problems)
    assert validate_state_schema(goldens["state_schema"]).valid


def test_tool_contracts_reject_duplicate_operation_and_bad_mock(s0_data):
    goldens, _, _ = s0_data
    tools = copy.deepcopy(goldens["tool_contracts"])
    assert validate_tool_contracts(tools).valid
    dup = copy.deepcopy(tools)
    dup.append(copy.deepcopy(tools[0]))
    assert any(p.code == "duplicate_operation_id"
               for p in validate_tool_contracts(dup).problems)
    bad = copy.deepcopy(tools)
    bad[0]["mock_result"]["status"] = "maybe"
    assert any(p.code == "bad_mock_status"
               for p in validate_tool_contracts(bad).problems)
    bad2 = copy.deepcopy(tools)
    del bad2[0]["mock_result"]
    assert not validate_tool_contracts(bad2).valid
