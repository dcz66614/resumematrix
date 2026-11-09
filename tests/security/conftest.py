"""Shared fixtures for T012 security tests (test-only helpers).

Loads the frozen S0 fixtures through the same CLI helpers T003 froze.
The code under test never imports the test helpers.
"""
import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

from resumematrix import cli as cli_mod  # noqa: E402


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
