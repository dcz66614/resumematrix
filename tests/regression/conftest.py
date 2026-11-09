"""Shared fixtures for T011 regression tests (test-only helpers).

Reuses the frozen S0 fixture loader from ``resumematrix.cli`` (the
same entry point the S0 gate uses); the tests never write to
``fixtures/s0`` and never edit a golden label.
"""
import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

from resumematrix import cli as cli_mod  # noqa: E402

EXPECTED_HASHES = {
    "compatibility_matrix_sha256":
        "8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75",
    "oracle_comparison_sha256":
        "e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4",
    "migration_witnesses_sha256":
        "37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91",
}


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


@pytest.fixture(scope="module")
def labels_by_id(s0_data):
    _, _, labels_doc = s0_data
    return {item["case_id"]: item for item in labels_doc["labels"]}


@pytest.fixture(scope="module")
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
    """Same as case_setup, for a CTRL case id."""
    goldens, mutations, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    case = next(c for c in mutations["control_cases"]
                if c["case_id"] == case_id)
    cp = cps[case["checkpoint_id"]]
    old_graph = graphs[cp["graph_id"]]
    new_graph, new_schema, new_tools = cli_mod.build_new_contracts(
        case, cp, old_graph, goldens["state_schema"],
        goldens["tool_contracts"])
    ops = cli_mod.build_node_tool_ops(old_graph, goldens["tool_contracts"])
    recorded = cli_mod.build_recorded_calls(cp, old_graph)
    return cp, new_graph, new_schema, new_tools, ops, recorded


def fresh_matrix(s0_data):
    """Run the full 168-case matrix once (0.11s) and return its parts."""
    goldens, mutations, labels_doc = s0_data
    return cli_mod.run_matrix_data(goldens, mutations, labels_doc)


def canonical_json_bytes(value) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True,
                       ensure_ascii=False) + "\n").encode("utf-8")
