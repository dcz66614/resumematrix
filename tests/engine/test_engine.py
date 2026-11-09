"""T004 engine tests: resume semantics on the frozen S0 fixtures."""
import ast
import copy
import json
from pathlib import Path

import pytest

from resumematrix.engine import ResumeEngine, resume_new
from resumematrix.engine.engine import canonical_trace_sha256
from tests.engine.conftest import case_setup, control_setup, run_new

ROOT = Path(__file__).resolve().parents[2]
S0_FIELDS = ("checkpoint_id", "version", "status", "events", "node_path",
             "terminal_state", "blocked_reason", "first_fork",
             "state_loss_paths", "type_violations", "tool_name_mismatches")


# --- Controls: all 24 checkpoints resume cleanly on the old graph ---

def test_all_24_control_checkpoints_resume_ok(s0_data):
    goldens, mutations, _ = s0_data
    for case in mutations["control_cases"]:
        cp, g, s, t, ops, rec = control_setup(s0_data, case["case_id"])
        trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
        assert trace["status"] == "ok", case["case_id"]
        assert trace["node_path"][-1] == "terminal"
        assert trace["terminal_state"] is not None
        assert trace["state_loss_paths"] == []
        assert trace["mock_tool_calls"] or "tool" not in trace["node_path"]


def test_control_traces_match_oracle_expected_paths(s0_data):
    """New engine node_path == Oracle old path == frozen expected path."""
    import sys
    sys.path.insert(0, str(ROOT))
    from oracle.reference_oracle import resume_old
    goldens, mutations, labels_doc = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    expected = {item["case_id"]: item["expected_old_path"]
                for item in labels_doc["labels"]}
    for case in mutations["control_cases"]:
        cp, g, s, t, ops, rec = control_setup(s0_data, case["case_id"])
        trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
        oracle = resume_old(cp, graphs[cp["graph_id"]],
                            goldens["tool_contracts"])
        assert oracle["status"] == "ok"
        assert trace["node_path"] == oracle["node_path"] == \
            expected[case["case_id"]], case["case_id"]
        assert trace["terminal_state"] == oracle["terminal_state"]


def test_every_pause_position_has_trace_whitelist_and_mock_log(s0_data):
    """Each of the 6 pause positions: trace, whitelist, mock log."""
    goldens, mutations, _ = s0_data
    seen_positions = set()
    for case in mutations["control_cases"]:
        cp, g, s, t, ops, rec = control_setup(s0_data, case["case_id"])
        trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
        seen_positions.add(trace["pause_position"])
        assert trace["paused_node_id"] == cp["paused_node_id"]
        assert trace["resume_start_node"] in trace["node_path"]
        assert trace["protected_state_keys"], case["case_id"]
        assert trace["whitelist"]["node_kinds"] == sorted(
            ["approval", "conditional", "start", "task", "terminal", "tool"])
        assert trace["whitelist"]["tool_operation_ids"] == \
            ["catalog.archive.v1", "catalog.enrich.v1", "catalog.lookup.v1"]
        # Every tool node entered produced exactly one mock call record.
        tool_nodes = [n for n in trace["node_path"]
                      if n.startswith("tool.")]
        assert len(trace["mock_tool_calls"]) == len(tool_nodes), case["case_id"]
        for call in trace["mock_tool_calls"]:
            assert call["operation_id"] in trace["whitelist"]["tool_operation_ids"]
            assert call["mock_status"] == "ok"
            assert isinstance(call["mock_payload"], dict)
            assert call["seq"] >= 1
    assert seen_positions == {"BEFORE_NODE", "AFTER_NODE", "WAITING_APPROVAL",
                              "WAITING_TOOL_RESULT", "BEFORE_TOOL_DISPATCH",
                              "AFTER_TOOL_RESULT"}


def test_resume_start_rule_per_pause_position(s0_data):
    """AFTER_* starts at the successor; all other positions at the node."""
    goldens, mutations, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    for case in mutations["control_cases"]:
        cp, g, s, t, ops, rec = control_setup(s0_data, case["case_id"])
        trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
        if cp["paused_at"] in ("AFTER_NODE", "AFTER_TOOL_RESULT"):
            assert trace["resume_start_node"] != cp["paused_node_id"]
            assert trace["node_path"][0] == trace["resume_start_node"]
        else:
            assert trace["resume_start_node"] == cp["paused_node_id"]


def test_all_four_templates_resume(s0_data):
    goldens, mutations, _ = s0_data
    seen = set()
    for case in mutations["control_cases"]:
        cp, g, s, t, ops, rec = control_setup(s0_data, case["case_id"])
        seen.add(cp["graph_id"])
        assert resume_new(copy.deepcopy(cp), g, s, t, ops, rec)["status"] == "ok"
    assert seen == {"G01-linear", "G02-conditional", "G03-approval",
                    "G04-tool-chain"}


def test_g02_false_branch_synthetic(s0_data):
    """Golden checkpoints never exercise G02 false; synthetic input does."""
    goldens, _, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cp = next(c for c in goldens["checkpoints"]
              if c["checkpoint_id"] == "CP-G02-P01")
    cp = copy.deepcopy(cp)
    cp["state"]["approved"] = False
    from resumematrix import cli as cli_mod
    ops = cli_mod.build_node_tool_ops(graphs["G02-conditional"],
                                      goldens["tool_contracts"])
    recorded = cli_mod.build_recorded_calls(cp, graphs["G02-conditional"])
    trace = resume_new(cp, graphs["G02-conditional"],
                       goldens["state_schema"], goldens["tool_contracts"],
                       ops, recorded)
    assert trace["status"] == "ok"
    assert trace["node_path"] == ["check.approved", "terminal"]


def test_g04_tool_chain_mock_log_has_both_tools_in_order(s0_data):
    cp, g, s, t, ops, rec = control_setup(s0_data, "CTRL-CP-G04-P01")
    trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
    assert trace["status"] == "ok"
    assert [c["operation_id"] for c in trace["mock_tool_calls"]] == \
        ["catalog.lookup.v1", "catalog.enrich.v1"]
    assert [c["node_id"] for c in trace["mock_tool_calls"]] == \
        ["tool.lookup", "tool.enrich"]
    assert trace["mock_tool_calls"][0]["parameters"] == \
        {"key": "synthetic-item-19"}  # CP-G04-P01 run SYNTH-RUN-019
    assert trace["mock_tool_calls"][1]["parameters"] == \
        {"item": "synthetic-item-19"}


# --- Blocking behaviour (fail-closed, same reasons as S0) ---

def test_blocks_deleted_paused_node_with_first_fork(s0_data):
    trace = run_new(s0_data, "CASE-CP-G01-P02-M02")
    assert trace["status"] == "blocked"
    assert trace["first_fork"] == "prepare"
    assert "prepare" in (trace["blocked_reason"] or "")


def test_blocks_unmapped_protected_state_key_as_loss(s0_data):
    trace = run_new(s0_data, "CASE-CP-G01-P01-M03")
    assert trace["status"] == "blocked"
    assert trace["state_loss_paths"] == ["$.state.request_id"]


def test_blocks_lossy_type_narrowing(s0_data):
    trace = run_new(s0_data, "CASE-CP-G01-P03-M04")
    assert trace["status"] == "blocked"
    assert trace["type_violations"], trace


def test_blocks_changed_operation_id(s0_data):
    trace = run_new(s0_data, "CASE-CP-G01-P02-M05")
    assert trace["status"] == "blocked"
    assert "catalog.lookup" in (trace["blocked_reason"] or "")


def test_blocks_removed_required_tool_parameter(s0_data):
    trace = run_new(s0_data, "CASE-CP-G01-P01-M06")
    assert trace["status"] == "blocked"


def test_blocks_pending_tool_operation_mismatch(s0_data):
    # CASE-CP-G01-P05-M05: paused at tool.lookup with a pending dispatch
    # whose operation_id was changed to catalog.lookup.v2; the recorded
    # call cannot be attributed to any new tool contract -> blocked.
    cp, g, s, t, ops, rec = case_setup(s0_data, "CASE-CP-G01-P05-M05")
    trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
    assert trace["status"] == "blocked"


def test_tool_resolved_by_operation_id_not_name(s0_data):
    trace = run_new(s0_data, "CASE-CP-G01-P01-M05")
    assert trace["status"] == "ok"
    intent = next(e for e in trace["events"] if e["event"] == "tool_intent")
    assert intent["tool_name"] == "find_item"
    assert intent["operation_id"] == "catalog.lookup.v1"
    assert trace["tool_name_mismatches"], "rename must be recorded, not silent"
    assert trace["mock_tool_calls"][0]["tool_name"] == "find_item"
    assert trace["mock_tool_calls"][0]["operation_id"] == "catalog.lookup.v1"


def test_recorded_call_revalidation_blocks_invalid_params(s0_data):
    cp, g, s, t, ops, rec = control_setup(s0_data, "CTRL-CP-G01-P06")
    rec = copy.deepcopy(rec)
    rec[0]["parameters"] = {"key": 123}  # wrong type under new contract
    trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
    assert trace["status"] == "blocked"


# --- UNVERIFIABLE: engine verdict only, never a node result ---

def test_unverifiable_on_unknown_node_kind(s0_data):
    goldens, _, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][1]["kind"] = "agent_loop"
    cp = next(c for c in goldens["checkpoints"]
              if c["checkpoint_id"] == "CP-G01-P01")
    from resumematrix import cli as cli_mod
    ops = cli_mod.build_node_tool_ops(graphs["G01-linear"],
                                      goldens["tool_contracts"])
    trace = resume_new(copy.deepcopy(cp), graph, goldens["state_schema"],
                       goldens["tool_contracts"], ops, [])
    assert trace["status"] == "unverifiable"


def test_unverifiable_on_code_carrying_node(s0_data):
    goldens, _, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][1]["code"] = "import os; os.system('x')"
    cp = next(c for c in goldens["checkpoints"]
              if c["checkpoint_id"] == "CP-G01-P01")
    from resumematrix import cli as cli_mod
    ops = cli_mod.build_node_tool_ops(graphs["G01-linear"],
                                      goldens["tool_contracts"])
    trace = resume_new(copy.deepcopy(cp), graph, goldens["state_schema"],
                       goldens["tool_contracts"], ops, [])
    assert trace["status"] == "unverifiable"
    assert "code" in (trace["blocked_reason"] or "")


def test_unverifiable_on_node_declaring_unverifiable_outcome(s0_data):
    goldens, _, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cp = next(c for c in goldens["checkpoints"]
              if c["checkpoint_id"] == "CP-G01-P01")
    from resumematrix import cli as cli_mod
    ops = cli_mod.build_node_tool_ops(graphs["G01-linear"],
                                      goldens["tool_contracts"])
    for field, value in (("returns", "UNVERIFIABLE"),
                         ("outcome", "UNVERIFIABLE")):
        graph = copy.deepcopy(graphs["G01-linear"])
        graph["nodes"][1][field] = value
        trace = resume_new(copy.deepcopy(cp), graph, goldens["state_schema"],
                           goldens["tool_contracts"], ops, [])
        assert trace["status"] == "unverifiable", field
        # The trace status is the engine's verdict; the node never
        # gets to "return" anything.
        assert trace["node_path"] == []


def test_unverifiable_on_missing_tool_binding(s0_data):
    cp, g, s, t, ops, rec = control_setup(s0_data, "CTRL-CP-G01-P05")
    ops = {k: v for k, v in ops.items() if k != "tool.lookup"}
    trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
    assert trace["status"] == "unverifiable"


def test_cycle_is_unverifiable_not_infinite(s0_data):
    goldens, _, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    graph = copy.deepcopy(graphs["G01-linear"])
    # prepare loops to itself; terminal exists but is unreachable.
    graph["nodes"][1]["next"] = "prepare"
    cp = next(c for c in goldens["checkpoints"]
              if c["checkpoint_id"] == "CP-G01-P01")
    from resumematrix import cli as cli_mod
    ops = cli_mod.build_node_tool_ops(graphs["G01-linear"],
                                      goldens["tool_contracts"])
    trace = resume_new(copy.deepcopy(cp), graph, goldens["state_schema"],
                       goldens["tool_contracts"], ops, [])
    assert trace["status"] == "unverifiable"
    assert trace["step_count"] == 65  # 64-step limit + the step that trips it


# --- Purity / independence ---

def test_input_checkpoint_is_not_mutated(s0_data):
    cp, g, s, t, ops, rec = control_setup(s0_data, "CTRL-CP-G04-P04")
    before = copy.deepcopy(cp)
    resume_new(cp, g, s, t, ops, copy.deepcopy(rec))
    assert cp == before


def test_engine_source_has_no_arbitrary_code_execution():
    """AST check: no eval/exec/__import__/compile calls in engine/."""
    engine_dir = ROOT / "src" / "resumematrix" / "engine"
    forbidden = {"eval", "exec", "__import__", "compile"}
    for path in sorted(engine_dir.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in forbidden, f"{path}: {node.func.id}"
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    assert "oracle" not in alias.name, f"{path} imports oracle"
                    assert "resume_engine_s0" not in alias.name, \
                        f"{path} imports the S0 engine"


def test_engine_does_not_import_oracle_or_s0_engine():
    """AST check: no import statement in engine/ names oracle / S0 engine."""
    engine_dir = ROOT / "src" / "resumematrix" / "engine"
    for path in sorted(engine_dir.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert "oracle" not in alias.name, f"{path} imports oracle"
                    assert "resume_engine_s0" not in alias.name, \
                        f"{path} imports the S0 engine"
            if isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert "oracle" not in mod, f"{path} imports oracle"
                assert "resume_engine_s0" not in mod, \
                    f"{path} imports the S0 engine"


# --- Full-matrix equivalence with the S0 minimal engine ---

def test_all_168_cases_match_s0_engine(s0_data):
    """New engine == S0 engine on every S0 field, for all 168 cases."""
    from resume_engine_s0 import resume_new as s0_resume_new
    goldens, mutations, _ = s0_data
    cases = list(mutations["mutation_cases"]) + list(mutations["control_cases"])
    mismatches = []
    for case in cases:
        case_id = case["case_id"]
        if case_id.startswith("CTRL-"):
            cp, g, s, t, ops, rec = control_setup(s0_data, case_id)
            old_graph = g
        else:
            cp, g, s, t, ops, rec = case_setup(s0_data, case_id)
        new_trace = resume_new(copy.deepcopy(cp), g, s, t, ops,
                               copy.deepcopy(rec))
        s0_trace = s0_resume_new(copy.deepcopy(cp), g, s, t, ops,
                                 copy.deepcopy(rec))
        for field in S0_FIELDS:
            if new_trace[field] != s0_trace[field]:
                mismatches.append((case_id, field,
                                   new_trace[field], s0_trace[field]))
    assert mismatches == [], mismatches[:5]
