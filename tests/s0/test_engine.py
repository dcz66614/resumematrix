"""Minimal new-version engine tests (T003): blocking is fail-closed."""
import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
from resume_engine_s0 import resume_new  # noqa: E402
from resumematrix import cli as cli_mod  # noqa: E402


def _load():
    goldens, mutations, labels = cli_mod.load_s0_fixtures(ROOT / "fixtures" / "s0")
    return goldens, mutations, labels


def _case_setup(case_id):
    goldens, mutations, _ = _load()
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    checkpoints = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    case = next(c for c in mutations["mutation_cases"] if c["case_id"] == case_id)
    cp = checkpoints[case["checkpoint_id"]]
    old_graph = graphs[cp["graph_id"]]
    new_graph, new_schema, new_tools = cli_mod.build_new_contracts(
        case, cp, old_graph, goldens["state_schema"], goldens["tool_contracts"])
    ops = cli_mod.build_node_tool_ops(old_graph, goldens["tool_contracts"])
    recorded = cli_mod.build_recorded_calls(cp, old_graph)
    return cp, new_graph, new_schema, new_tools, ops, recorded


def test_engine_blocks_deleted_paused_node_with_first_fork():
    cp, g, s, t, ops, rec = _case_setup("CASE-CP-G01-P02-M02")
    trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
    assert trace["status"] == "blocked"
    assert trace["first_fork"] == "prepare"
    assert "prepare" in (trace["blocked_reason"] or "")


def test_engine_blocks_unmapped_protected_state_key_as_loss():
    cp, g, s, t, ops, rec = _case_setup("CASE-CP-G01-P01-M03")
    trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
    assert trace["status"] == "blocked"
    assert trace["state_loss_paths"] == ["$.state.request_id"]


def test_engine_blocks_lossy_type_narrowing():
    # score 2.5 cannot narrow to integer without loss.
    cp, g, s, t, ops, rec = _case_setup("CASE-CP-G01-P03-M04")
    trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
    assert trace["status"] == "blocked"
    assert trace["type_violations"], trace


def test_engine_blocks_changed_operation_id():
    cp, g, s, t, ops, rec = _case_setup("CASE-CP-G01-P02-M05")
    trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
    assert trace["status"] == "blocked"
    assert "catalog.lookup" in (trace["blocked_reason"] or "")


def test_engine_resolves_tool_by_operation_id_not_name():
    # M05 MIGRATION: tool renamed lookup->find_item, operation_id same.
    cp, g, s, t, ops, rec = _case_setup("CASE-CP-G01-P01-M05")
    trace = resume_new(copy.deepcopy(cp), g, s, t, ops, rec)
    assert trace["status"] == "ok"
    intent = next(e for e in trace["events"] if e["event"] == "tool_intent")
    assert intent["tool_name"] == "find_item"
    assert intent["operation_id"] == "catalog.lookup.v1"
    assert trace["tool_name_mismatches"], "rename must be recorded, not silent"


def test_engine_unverifiable_on_unknown_node_kind():
    goldens, _, _ = _load()
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][1]["kind"] = "agent_loop"
    cp = next(c for c in goldens["checkpoints"]
              if c["checkpoint_id"] == "CP-G01-P01")
    ops = cli_mod.build_node_tool_ops(graphs["G01-linear"], goldens["tool_contracts"])
    trace = resume_new(copy.deepcopy(cp), graph, goldens["state_schema"],
                       goldens["tool_contracts"], ops, [])
    assert trace["status"] == "unverifiable"


def test_engine_control_case_resumes_cleanly():
    goldens, mutations, _ = _load()
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    checkpoints = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    case = next(c for c in mutations["control_cases"]
                if c["case_id"] == "CTRL-CP-G04-P04")
    cp = checkpoints[case["checkpoint_id"]]
    old_graph = graphs[cp["graph_id"]]
    ops = cli_mod.build_node_tool_ops(old_graph, goldens["tool_contracts"])
    recorded = cli_mod.build_recorded_calls(cp, old_graph)
    trace = resume_new(copy.deepcopy(cp), old_graph, goldens["state_schema"],
                       goldens["tool_contracts"], ops, recorded)
    assert trace["status"] == "ok"
    assert trace["node_path"] == ["tool.enrich", "task.finalize", "terminal"]
    assert trace["state_loss_paths"] == []
