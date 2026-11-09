"""T011 regression: path boundaries and size limits.

Limits come from ``resumematrix.engine.validation`` (MAX_NODES 64,
MAX_EDGES 128, MAX_STATE_KEYS 128, MAX_TOOL_PARAMETERS 64,
MAX_STEPS 64). Each test checks both sides of one limit: at the
limit the input is accepted, one over it is rejected (fail-closed:
blocked / unverifiable, never ok). All inputs are synthetic.
"""
import copy

from resumematrix import cli as cli_mod
from resumematrix.engine import resume_new
from resumematrix.engine.validation import (
    validate_checkpoint,
    validate_graph,
    validate_tool_contracts,
)

from tests.regression.conftest import case_setup, control_setup


def _graph_with_n_nodes(graph, target):
    """Clone the last node to reach exactly ``target`` nodes, with
    unique node ids and semantic keys so only the size rule fires."""
    graph = copy.deepcopy(graph)
    template = copy.deepcopy(graph["nodes"][-1])
    while len(graph["nodes"]) < target:
        node = copy.deepcopy(template)
        node["node_id"] = f"extra.node.{len(graph['nodes'])}"
        node["semantic_key"] = f"extra.semantic.{len(graph['nodes'])}"
        graph["nodes"].append(node)
    return graph


def test_node_count_limit(s0_data, graphs, checkpoints):
    cp = checkpoints["CP-G01-P01"]
    graph = graphs[cp["graph_id"]]
    codes_64 = {p.code for p in validate_graph(
        _graph_with_n_nodes(graph, 64)).problems}
    assert "too_many_nodes" not in codes_64
    codes_65 = {p.code for p in validate_graph(
        _graph_with_n_nodes(graph, 65)).problems}
    assert "too_many_nodes" in codes_65


def test_state_key_count_limit(s0_data, graphs, checkpoints, old_contracts):
    cp = copy.deepcopy(checkpoints["CP-G01-P01"])
    schema, tools = old_contracts
    graph = graphs[cp["graph_id"]]
    ops = cli_mod.build_node_tool_ops(graph, tools)
    recorded = cli_mod.build_recorded_calls(cp, graph)

    at_limit = copy.deepcopy(cp)
    n = 0
    while len(at_limit["state"]) < 128:
        at_limit["state"][f"zz{n}"] = 1
        n += 1
    assert len(at_limit["state"]) == 128
    assert "too_many_state_keys" not in {
        p.code for p in validate_checkpoint(at_limit).problems}

    over_limit = copy.deepcopy(at_limit)
    over_limit["state"]["zz_overflow"] = 1
    assert len(over_limit["state"]) == 129
    assert "too_many_state_keys" in {
        p.code for p in validate_checkpoint(over_limit).problems}
    trace = resume_new(over_limit, graph, schema, tools, ops, recorded)
    assert trace["status"] in ("blocked", "unverifiable")
    assert trace["status"] != "ok"


def test_completed_path_length_limit(s0_data, checkpoints):
    cp = copy.deepcopy(checkpoints["CP-G01-P01"])
    cp["completed_path"] = [f"n.{i}" for i in range(64)]
    assert "bad_completed_path" not in {
        p.code for p in validate_checkpoint(cp).problems}
    cp["completed_path"] = [f"n.{i}" for i in range(65)]
    assert "bad_completed_path" in {
        p.code for p in validate_checkpoint(cp).problems}


def test_tool_parameter_count_limit(s0_data, old_contracts):
    _schema, tools = old_contracts
    tools_64 = copy.deepcopy(tools)
    tools_64[0]["parameters_schema"]["properties"] = {
        f"p{i}": {"type": "string"} for i in range(64)}
    assert "too_many_tool_parameters" not in {
        p.code for p in validate_tool_contracts(tools_64).problems}
    tools_65 = copy.deepcopy(tools)
    tools_65[0]["parameters_schema"]["properties"] = {
        f"p{i}": {"type": "string"} for i in range(65)}
    assert "too_many_tool_parameters" in {
        p.code for p in validate_tool_contracts(tools_65).problems}


def test_all_six_pause_positions_resume(s0_data):
    """Every frozen pause position has a control case, and each one
    resumes ok under the unchanged contracts."""
    goldens, mutations, _labels = s0_data
    positions = set()
    for case in mutations["control_cases"]:
        _cp, new_graph, new_schema, new_tools, ops, recorded = \
            control_setup(s0_data, case["case_id"])
        cp = next(c for c in goldens["checkpoints"]
                  if c["checkpoint_id"] == case["checkpoint_id"])
        positions.add(cp["paused_at"])
        trace = resume_new(copy.deepcopy(cp), new_graph, new_schema,
                           new_tools, ops, recorded)
        assert trace["status"] == "ok", case["case_id"]
    assert positions == {"BEFORE_NODE", "AFTER_NODE", "WAITING_APPROVAL",
                         "WAITING_TOOL_RESULT", "BEFORE_TOOL_DISPATCH",
                         "AFTER_TOOL_RESULT"}


def test_empty_completed_path_resumes_from_start(s0_data, graphs,
                                                checkpoints, old_contracts):
    """A checkpoint with nothing completed yet is a valid boundary:
    resume starts at the entry node and still reaches terminal."""
    cp = copy.deepcopy(checkpoints["CP-G01-P01"])
    cp["completed_path"] = []
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    ops = cli_mod.build_node_tool_ops(graph, tools)
    trace = resume_new(cp, graph, schema, tools, ops, [])
    assert trace["status"] == "ok"
    assert trace["node_path"][-1] == "terminal"


def test_empty_state_is_not_resumable(s0_data, graphs, checkpoints,
                                      old_contracts):
    """A checkpoint with no state at all fails closed: required keys
    are missing, so the engine must not pretend the resume worked."""
    cp = copy.deepcopy(checkpoints["CP-G01-P01"])
    cp["state"] = {}
    graph = graphs[cp["graph_id"]]
    schema, tools = old_contracts
    ops = cli_mod.build_node_tool_ops(graph, tools)
    trace = resume_new(cp, graph, schema, tools, ops, [])
    assert trace["status"] != "ok"


def test_pause_at_first_and_last_node(s0_data, graphs, checkpoints,
                                      old_contracts):
    """Boundary pauses: P01 checkpoints pause before the first real
    node, P06 after the last work node — both resume ok (controls)."""
    goldens, mutations, _labels = s0_data
    schema, tools = old_contracts
    for case_id in ("CTRL-CP-G01-P01", "CTRL-CP-G01-P06",
                    "CTRL-CP-G04-P01", "CTRL-CP-G04-P06"):
        cp, new_graph, new_schema, new_tools, ops, recorded = \
            control_setup(s0_data, case_id)
        trace = resume_new(copy.deepcopy(cp), new_graph, new_schema,
                           new_tools, ops, recorded)
        assert trace["status"] == "ok", case_id
