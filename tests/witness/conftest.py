"""Shared fixtures for T006 tests (test-only helpers).

These helpers import ``resumematrix.cli`` only to reuse the S0
fixture loading / new-contract builder that T003 froze, and the
Oracle + T004 engine to *produce* traces. The witness module under
test never imports any of those: it receives traces, diffs and
contracts, and the engine only as an injected callable.
"""
import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

from resumematrix import cli as cli_mod  # noqa: E402
from resumematrix.compare import compare_traces  # noqa: E402
from resumematrix.engine import resume_new  # noqa: E402
from oracle.reference_oracle import resume_old  # noqa: E402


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
def labels(s0_data):
    _, _, labels_doc = s0_data
    return {i["case_id"]: i for i in labels_doc["labels"]}


def all_cases(s0_data):
    _, mutations, _ = s0_data
    cases = list(mutations["mutation_cases"]) + list(
        mutations["control_cases"])
    cases.sort(key=lambda c: c["case_id"])
    return cases


def case_inputs(s0_data, case):
    """(checkpoint, old_graph, new_graph, new_schema, new_tools, ops, recorded)."""
    goldens, _, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    cp = cps[case["checkpoint_id"]]
    old_graph = graphs[cp["graph_id"]]
    if case["mutation_code"] == "CTRL":
        new_graph = copy.deepcopy(old_graph)
        new_schema = copy.deepcopy(goldens["state_schema"])
        new_tools = copy.deepcopy(goldens["tool_contracts"])
    else:
        new_graph, new_schema, new_tools = cli_mod.build_new_contracts(
            case, cp, old_graph, goldens["state_schema"],
            goldens["tool_contracts"])
    ops = cli_mod.build_node_tool_ops(old_graph, goldens["tool_contracts"])
    recorded = cli_mod.build_recorded_calls(cp, old_graph)
    return cp, old_graph, new_graph, new_schema, new_tools, ops, recorded


def run_pair(s0_data, case):
    """(reference_oracle_trace, actual_t004_trace) for one case."""
    cp, old_graph, ng, ns, nt, ops, rec = case_inputs(s0_data, case)
    ref = resume_old(copy.deepcopy(cp), old_graph,
                     s0_data[0]["tool_contracts"])
    act = resume_new(copy.deepcopy(cp), ng, ns, nt, ops,
                     copy.deepcopy(rec))
    return ref, act


def raw_diff_for(s0_data, case, ref=None, act=None):
    """T005 PathDiff for the raw (pre-migration) run of one case."""
    _, _, labels_doc = s0_data
    labels = {i["case_id"]: i for i in labels_doc["labels"]}
    if ref is None or act is None:
        ref, act = run_pair(s0_data, case)
    protected = labels[case["case_id"]].get("protected_state_paths") or []
    return compare_traces(ref, act, protected_state_paths=protected)


def case_by_id(s0_data, case_id):
    for case in all_cases(s0_data):
        if case["case_id"] == case_id:
            return case
    raise KeyError(case_id)


def witness_kwargs(s0_data, case, ref, act, diff):
    """Keyword arguments for witness.build_minimal_witness for one case."""
    cp, og, ng, ns, nt, ops, rec = case_inputs(s0_data, case)
    return {
        "case_id": case["case_id"],
        "checkpoint_id": case["checkpoint_id"],
        "mutation_class": case.get("mutation_class"),
        "case": case,
        "checkpoint": cp,
        "old_graph": og,
        "new_graph": ng,
        "old_schema": s0_data[0]["state_schema"],
        "new_schema": ns,
        "old_tools": s0_data[0]["tool_contracts"],
        "new_tools": nt,
        "recorded_calls": rec,
    }
