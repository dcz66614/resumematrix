"""Shared fixtures for T005 tests (test-only helpers).

These helpers import ``resumematrix.cli`` only to reuse the S0
fixture loading / new-contract builder / witness applier that T003
froze, and the Oracle + T004 engine to *produce* traces. The
compare/classifier modules under test never import any of those.
"""
import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

from resumematrix import cli as cli_mod  # noqa: E402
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


def run_witnessed(s0_data, case):
    """Actual T004 trace after applying the case witness (temp copies).

    Returns (trace, apply_error). Mirrors the S0 witness flow in
    ``resumematrix.cli``: deep copies only, originals untouched, and
    the node->tool-op binding remapped for ``map_node`` witnesses.
    """
    goldens, _, _ = s0_data
    cp, old_graph, _, _, _, ops, rec = case_inputs(s0_data, case)
    witness = case.get("migration_witness")
    assert witness is not None
    cp2 = copy.deepcopy(cp)
    g2, s2, t2 = cli_mod.build_new_contracts(
        case, cp, old_graph, goldens["state_schema"],
        goldens["tool_contracts"])
    rec2 = copy.deepcopy(rec)
    err = cli_mod.apply_witness(witness, cp2, g2, s2, t2, rec2)
    ops2 = ops
    if witness.get("operation") == "map_node":
        prefix = "$.graph.nodes."
        old_id = witness.get("from_path", "")[len(prefix):]
        new_id = witness.get("to_path", "")[len(prefix):]
        ops2 = {new_id if k == old_id else k: v
                for k, v in ops.items()}
    if err is not None:
        return None, err
    return resume_new(cp2, g2, s2, t2, ops2, rec2), None


def make_trace(node_path, events, terminal_state, status="ok",
               checkpoint_id="CP-G01-P01", blocked_reason=None):
    """Minimal synthetic trace dict for unit tests."""
    return {
        "checkpoint_id": checkpoint_id,
        "version": "1.0.0",
        "status": status,
        "events": events,
        "node_path": list(node_path),
        "terminal_state": terminal_state,
        "blocked_reason": blocked_reason,
        "first_fork": None,
    }


def enter(node_id, semantic_key, kind="task"):
    return {"event": "node_enter", "node_id": node_id,
            "semantic_key": semantic_key, "kind": kind}


def read(node_id, key, value=None):
    return {"event": "state_read", "node_id": node_id, "key": key,
            "value": value}


def write(node_id, key, value=None):
    return {"event": "state_write", "node_id": node_id, "key": key,
            "value": value}


def intent(node_id, tool_name, operation_id, parameters):
    return {"event": "tool_intent", "node_id": node_id,
            "tool_name": tool_name, "operation_id": operation_id,
            "parameters": dict(parameters)}


def terminal(node_id="terminal"):
    return {"event": "terminal", "node_id": node_id}


def simple_pair():
    """(reference, actual) synthetic traces: identical, ok, 3 nodes."""
    events = [enter("prepare", "prepare"),
              read("prepare", "request_id", "REQ-1"),
              enter("tool.lookup", "lookup", "tool"),
              intent("tool.lookup", "lookup", "catalog.lookup.v1",
                     {"key": "synthetic-item-01"}),
              write("tool.lookup", "lookup_result", {"item": "x"}),
              enter("terminal", "terminal", "terminal"),
              terminal()]
    ref = make_trace(["prepare", "tool.lookup", "terminal"], events,
                     {"request_id": "REQ-1",
                      "lookup_result": {"item": "x"}})
    act = copy.deepcopy(ref)
    return ref, act
