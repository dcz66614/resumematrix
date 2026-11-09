"""Shared fixtures for T004 engine tests (test-only helpers).

These helpers import ``resumematrix.cli`` only to reuse the S0
fixture loading / new-contract builder that T003 froze. The engine
under test never imports the CLI, the Oracle, or the S0 engine.
"""
import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

from resumematrix import cli as cli_mod  # noqa: E402
from resumematrix.engine import ResumeEngine, resume_new  # noqa: E402


@pytest.fixture(scope="module")
def s0_data():
    goldens, mutations, labels = cli_mod.load_s0_fixtures(
        ROOT / "fixtures" / "s0")
    return goldens, mutations, labels


@pytest.fixture(scope="module")
def graphs(s0_data):
    goldens, _, _ = s0_data
    return {g["graph_id"]: g for g in goldens["graphs"]}


@pytest.fixture(scope="module")
def checkpoints(s0_data):
    goldens, _, _ = s0_data
    return {c["checkpoint_id"]: c for c in goldens["checkpoints"]}


def old_contracts(s0_data):
    goldens, _, _ = s0_data
    return goldens["state_schema"], goldens["tool_contracts"]


def case_setup(s0_data, case_id):
    """(checkpoint, new_graph, new_schema, new_tools, ops, recorded)."""
    goldens, mutations, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    case = next(c for c in mutations["mutation_cases"]
                if c["case_id"] == case_id)
    cp = cps[case["checkpoint_id"]]
    old_graph = graphs[cp["graph_id"]]
    new_graph, new_schema, new_tools = cli_mod.build_new_contracts(
        case, cp, old_graph, goldens["state_schema"],
        goldens["tool_contracts"])
    ops = cli_mod.build_node_tool_ops(old_graph, goldens["tool_contracts"])
    recorded = cli_mod.build_recorded_calls(cp, old_graph)
    return cp, new_graph, new_schema, new_tools, ops, recorded


def control_setup(s0_data, case_id):
    """(checkpoint, old_graph, schema, tools, ops, recorded) for a control."""
    goldens, mutations, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    case = next(c for c in mutations["control_cases"]
                if c["case_id"] == case_id)
    cp = cps[case["checkpoint_id"]]
    old_graph = graphs[cp["graph_id"]]
    ops = cli_mod.build_node_tool_ops(old_graph, goldens["tool_contracts"])
    recorded = cli_mod.build_recorded_calls(cp, old_graph)
    return (cp, old_graph, goldens["state_schema"],
            goldens["tool_contracts"], ops, recorded)


def run_new(s0_data, case_id):
    cp, g, s, t, ops, rec = case_setup(s0_data, case_id)
    return resume_new(copy.deepcopy(cp), g, s, t, ops, copy.deepcopy(rec))
