"""Acceptance tests for P019 T001 frozen contracts (resumematrix/v1).

Covers: the four contract types (Graph / State / Tool / Checkpoint),
their required fields, enums, bounds and invalid-input rejection;
the compatibility enums (fail-closed UNVERIFIABLE, six mutation
classes, six pause positions); and the canonical-hash rules
(determinism, key-order invariance, wall-clock/UUID exclusion,
set-array ordering, semantic array order preserved).

Run:  cd <repo> && .venv/bin/python -m pytest -q tests/contracts
"""

import copy
import json
import math
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import (  # noqa: E402
    CONTRACTS_DIR,
    REPO_ROOT,
    assert_invalid,
    assert_valid,
    canonical_bytes,
    canonical_sha256,
    check_checkpoint_semantics,
    check_graph_semantics,
    check_state_schema_semantics,
    load_json,
    validate,
)

GRAPH_SCHEMA = load_json(CONTRACTS_DIR / "GRAPH_SCHEMA.json")
STATE_SCHEMA = load_json(CONTRACTS_DIR / "STATE_SCHEMA.json")
TOOL_CONTRACT = load_json(CONTRACTS_DIR / "TOOL_CONTRACT.json")
CHECKPOINT_SCHEMA = load_json(CONTRACTS_DIR / "CHECKPOINT_SCHEMA.json")
ENUMS = load_json(CONTRACTS_DIR / "COMPATIBILITY_ENUMS.json")


def node(node_id, semantic_key, kind, reads=(), writes=(), next=None, **extra):
    d = {
        "node_id": node_id,
        "semantic_key": semantic_key,
        "kind": kind,
        "reads": list(reads),
        "writes": list(writes),
        "next": next,
    }
    d.update(extra)
    return d


def graph(graph_id, nodes, edges, entry_node="start", version="1.0.0"):
    return {
        "contract_version": "resumematrix/v1",
        "graph_id": graph_id,
        "graph_version": version,
        "nodes": nodes,
        "edges": edges,
        "entry_node": entry_node,
    }


# --- Valid fixtures ---------------------------------------------------------

VALID_GRAPH_G01 = graph(
    "G01-linear",
    [
        node("start", "start", "start", writes=["request_id"], next="prepare"),
        node("prepare", "prepare", "task", reads=["request_id"], writes=["lookup_key"], next="tool.lookup"),
        node("tool.lookup", "lookup", "tool", reads=["lookup_key"], writes=["lookup_result"], next="task.finalize"),
        node("task.finalize", "finalize", "task", reads=["lookup_result"], next="terminal"),
        node("terminal", "terminal", "terminal"),
    ],
    [
        {"from": "start", "to": "prepare"},
        {"from": "prepare", "to": "tool.lookup"},
        {"from": "tool.lookup", "to": "task.finalize"},
        {"from": "task.finalize", "to": "terminal"},
    ],
)

VALID_GRAPH_G02 = graph(
    "G02-conditional",
    [
        node("start", "start", "start", writes=["approved"], next="check.approved"),
        node(
            "check.approved", "check-approved", "conditional",
            reads=["approved"], branches={"true": "task.go", "false": "terminal"},
        ),
        node("task.go", "go", "task", reads=["approved"], next="terminal"),
        node("terminal", "terminal", "terminal"),
    ],
    [
        {"from": "start", "to": "check.approved"},
        {"from": "check.approved", "to": "task.go", "condition": "true"},
        {"from": "check.approved", "to": "terminal", "condition": "false"},
        {"from": "task.go", "to": "terminal"},
    ],
)

VALID_GRAPH_G03 = graph(
    "G03-approval",
    [
        node("start", "start", "start", writes=["request_id"], next="approval.review"),
        node("approval.review", "review", "approval", reads=["request_id"], writes=["approved"], next="task.finalize"),
        node("task.finalize", "finalize", "task", reads=["approved"], next="terminal"),
        node("terminal", "terminal", "terminal"),
    ],
    [
        {"from": "start", "to": "approval.review"},
        {"from": "approval.review", "to": "task.finalize"},
        {"from": "task.finalize", "to": "terminal"},
    ],
)

VALID_GRAPH_G04 = graph(
    "G04-tool-chain",
    [
        node("start", "start", "start", writes=["lookup_key"], next="tool.lookup"),
        node("tool.lookup", "lookup", "tool", reads=["lookup_key"], writes=["lookup_result"], next="tool.enrich"),
        node("tool.enrich", "enrich", "tool", reads=["lookup_result"], writes=["enriched"], next="task.finalize"),
        node("task.finalize", "finalize", "task", reads=["enriched"], next="terminal"),
        node("terminal", "terminal", "terminal"),
    ],
    [
        {"from": "start", "to": "tool.lookup"},
        {"from": "tool.lookup", "to": "tool.enrich"},
        {"from": "tool.enrich", "to": "task.finalize"},
        {"from": "task.finalize", "to": "terminal"},
    ],
)

VALID_STATE = {
    "contract_version": "resumematrix/v1",
    "schema_version": "1.0.0",
    "properties": {
        "request_id": {"type": "string", "minLength": 1, "maxLength": 64},
        "approved": {"type": "boolean"},
        "lookup_key": {"type": "string"},
        "lookup_result": {
            "type": "object",
            "properties": {"item": {"type": "string"}},
            "required": ["item"],
        },
        "retries": {"type": "integer", "minimum": 0, "maximum": 5},
    },
    "required": ["request_id"],
}

VALID_TOOL = {
    "contract_version": "resumematrix/v1",
    "tool_name": "lookup",
    "operation_id": "catalog.lookup.v1",
    "parameters_schema": {
        "type": "object",
        "properties": {"key": {"type": "string"}},
        "required": ["key"],
        "additionalProperties": False,
    },
    "mock_result": {"status": "ok", "payload": {"item": "synthetic-item-7"}},
}

# Project book §9.2 example, verbatim.
VALID_CHECKPOINT = {
    "contract_version": "resumematrix/v1",
    "checkpoint_id": "CP-G01-P04",
    "graph_id": "G01-linear",
    "graph_version": "1.0.0",
    "state_schema_version": "1.0.0",
    "run_id": "SYNTH-RUN-001",
    "paused_at": "WAITING_TOOL_RESULT",
    "paused_node_id": "tool.lookup",
    "completed_path": ["start", "prepare", "approval.review"],
    "state": {
        "request_id": "REQ-001",
        "approved": True,
        "lookup_key": "synthetic-item-7",
    },
    "pending_action": {
        "kind": "tool_result",
        "tool_name": "lookup",
        "operation_id": "catalog.lookup.v1",
        "parameters": {"key": "synthetic-item-7"},
    },
}


def mutate(obj, **changes):
    out = copy.deepcopy(obj)
    out.update(changes)
    return out


def drop(obj, *keys):
    out = copy.deepcopy(obj)
    for key in keys:
        out.pop(key, None)
    return out


# --- Contract files exist and identify resumematrix/v1 ---------------------

def test_contract_files_present_and_versioned():
    expected = {
        "GRAPH_SCHEMA.json": "GraphContract",
        "STATE_SCHEMA.json": "StateSchema",
        "TOOL_CONTRACT.json": "ToolContract",
        "CHECKPOINT_SCHEMA.json": "Checkpoint",
        "COMPATIBILITY_ENUMS.json": None,
    }
    for name, title in expected.items():
        path = CONTRACTS_DIR / name
        assert path.is_file(), f"missing contract file {name}"
        data = load_json(path)
        assert data["contract"] == "resumematrix/v1", name
        assert data["contract_version"] == "1.0.0", name
        if title is not None:
            assert data["title"] == title, name
            assert data["type"] == "object", name
            assert data["required"], f"{name} must declare required fields"


def test_schema_examples_validate_against_themselves():
    for schema in (GRAPH_SCHEMA, STATE_SCHEMA, TOOL_CONTRACT, CHECKPOINT_SCHEMA):
        for example in schema.get("examples", []):
            assert_valid(example, schema, f"example in {schema['title']}")
        assert schema.get("invalid_examples_must_be_rejected"), (
            f"{schema['title']} must document invalid examples"
        )


# --- Graph contract ----------------------------------------------------------

@pytest.mark.parametrize("g", [VALID_GRAPH_G01, VALID_GRAPH_G02, VALID_GRAPH_G03, VALID_GRAPH_G04])
def test_all_four_templates_valid(g):
    assert_valid(g, GRAPH_SCHEMA, g["graph_id"])
    assert check_graph_semantics(g) == [], g["graph_id"]


@pytest.mark.parametrize("bad,label", [
    (lambda g: drop(g, "entry_node"), "missing entry_node"),
    (lambda g: drop(g, "nodes"), "missing nodes"),
    (lambda g: mutate(g, contract_version="resumematrix/v2"), "wrong contract_version"),
    (lambda g: mutate(g, graph_version="1.0"), "non-semver graph_version"),
    (lambda g: mutate(g, nodes=[]), "empty nodes"),
    (lambda g: mutate(g, extra_field=1), "additional property"),
    (lambda g: mutate(g, entry_node="Start"), "entry_node bad pattern"),
])
def test_graph_contract_rejects_invalid(bad, label):
    assert_invalid(bad(VALID_GRAPH_G01), GRAPH_SCHEMA, label)


def test_graph_node_rejects_bad_kind_and_patterns():
    bad_kind = copy.deepcopy(VALID_GRAPH_G01)
    bad_kind["nodes"][1]["kind"] = "agent_loop"
    assert_invalid(bad_kind, GRAPH_SCHEMA, "unknown node kind")
    bad_id = copy.deepcopy(VALID_GRAPH_G01)
    bad_id["nodes"][1]["node_id"] = "Prepare!"
    assert_invalid(bad_id, GRAPH_SCHEMA, "bad node_id pattern")
    missing_next = copy.deepcopy(VALID_GRAPH_G01)
    del missing_next["nodes"][1]["next"]
    assert_invalid(missing_next, GRAPH_SCHEMA, "missing next")
    bad_edge = copy.deepcopy(VALID_GRAPH_G01)
    bad_edge["edges"][0]["condition"] = "maybe"
    assert_invalid(bad_edge, GRAPH_SCHEMA, "bad edge condition enum")


def test_graph_semantic_rules():
    dup = copy.deepcopy(VALID_GRAPH_G01)
    dup["nodes"].append(copy.deepcopy(dup["nodes"][1]))
    assert check_graph_semantics(dup), "duplicate node_id must be rejected"
    bad_entry = mutate(VALID_GRAPH_G01, entry_node="nope")
    assert check_graph_semantics(bad_entry), "entry_node outside nodes must be rejected"
    bad_edge = copy.deepcopy(VALID_GRAPH_G01)
    bad_edge["edges"][0]["to"] = "ghost"
    assert check_graph_semantics(bad_edge), "edge to unknown node must be rejected"
    term_next = copy.deepcopy(VALID_GRAPH_G01)
    term_next["nodes"][-1]["next"] = "start"
    assert check_graph_semantics(term_next), "terminal node must have next=null"
    dangling = copy.deepcopy(VALID_GRAPH_G01)
    dangling["nodes"][1]["next"] = None
    assert check_graph_semantics(dangling), "non-terminal node without next/branches must be rejected"
    branches_on_task = copy.deepcopy(VALID_GRAPH_G01)
    branches_on_task["nodes"][1]["branches"] = {"true": "terminal"}
    assert check_graph_semantics(branches_on_task), "branches on non-conditional must be rejected"
    two_starts = copy.deepcopy(VALID_GRAPH_G01)
    two_starts["nodes"][1]["kind"] = "start"
    assert check_graph_semantics(two_starts), "two start nodes must be rejected"


# --- State schema ------------------------------------------------------------

def test_state_schema_valid_and_invalid():
    assert_valid(VALID_STATE, STATE_SCHEMA, "valid state schema")
    assert check_state_schema_semantics(VALID_STATE) == []
    assert_invalid(drop(VALID_STATE, "properties"), STATE_SCHEMA, "missing properties")
    assert_invalid(drop(VALID_STATE, "required"), STATE_SCHEMA, "missing required")
    assert_invalid(mutate(VALID_STATE, contract_version="other/v1"), STATE_SCHEMA, "wrong contract")
    bad_type = copy.deepcopy(VALID_STATE)
    bad_type["properties"]["approved"]["type"] = "date"
    assert_invalid(bad_type, STATE_SCHEMA, "unsupported type 'date'")
    bad_required = copy.deepcopy(VALID_STATE)
    bad_required["required"] = ["request_id", "ghost_key"]
    assert_valid(bad_required, STATE_SCHEMA, "JSON Schema cannot check required-subset")
    assert check_state_schema_semantics(bad_required), "required key outside properties must be rejected"
    deep = copy.deepcopy(VALID_STATE)
    deep["properties"]["deep"] = {
        "type": "object",
        "properties": {
            "l2": {
                "type": "object",
                "properties": {
                    "l3": {
                        "type": "object",
                        "properties": {"l4": {"type": "string"}},
                    }
                },
            }
        },
    }
    assert_invalid_nested = check_state_schema_semantics(deep)
    assert assert_invalid_nested, "nesting deeper than 3 must be rejected"
    assert check_state_schema_semantics(VALID_STATE) == []


def test_state_supported_types_frozen():
    assert set(ENUMS["supported_state_types"]) == {
        "string", "integer", "number", "boolean", "array", "object", "null",
    }


# --- Tool contract -----------------------------------------------------------

def test_tool_contract_valid_and_invalid():
    assert_valid(VALID_TOOL, TOOL_CONTRACT, "valid tool contract")
    assert_invalid(drop(VALID_TOOL, "mock_result"), TOOL_CONTRACT, "missing mock_result")
    assert_invalid(drop(VALID_TOOL, "operation_id"), TOOL_CONTRACT, "missing operation_id")
    bad_op = mutate(VALID_TOOL, operation_id="catalog.lookup")
    assert_invalid(bad_op, TOOL_CONTRACT, "operation_id without .vN suffix")
    bad_name = mutate(VALID_TOOL, tool_name="Lookup!")
    assert_invalid(bad_name, TOOL_CONTRACT, "bad tool_name pattern")
    bad_status = copy.deepcopy(VALID_TOOL)
    bad_status["mock_result"]["status"] = "pending"
    assert_invalid(bad_status, TOOL_CONTRACT, "mock_result status outside ok/error")
    loose_params = copy.deepcopy(VALID_TOOL)
    loose_params["parameters_schema"]["additionalProperties"] = True
    assert_invalid(loose_params, TOOL_CONTRACT, "undeclared parameters must be forbidden")
    bad_param_type = copy.deepcopy(VALID_TOOL)
    bad_param_type["parameters_schema"]["properties"]["key"]["type"] = "datetime"
    assert_invalid(bad_param_type, TOOL_CONTRACT, "unsupported parameter type")


# --- Checkpoint --------------------------------------------------------------

def test_checkpoint_valid_and_invalid():
    assert_valid(VALID_CHECKPOINT, CHECKPOINT_SCHEMA, "spec §9.2 example")
    assert check_checkpoint_semantics(VALID_CHECKPOINT) == []
    assert_invalid(drop(VALID_CHECKPOINT, "paused_node_id"), CHECKPOINT_SCHEMA, "missing paused_node_id")
    assert_invalid(drop(VALID_CHECKPOINT, "state"), CHECKPOINT_SCHEMA, "missing state")
    bad_pause = mutate(VALID_CHECKPOINT, paused_at="MID_NODE")
    assert_invalid(bad_pause, CHECKPOINT_SCHEMA, "pause position outside enum")
    bad_id = mutate(VALID_CHECKPOINT, checkpoint_id="cp-1")
    assert_invalid(bad_id, CHECKPOINT_SCHEMA, "bad checkpoint_id pattern")
    extra = mutate(VALID_CHECKPOINT, session_token="secret")
    assert_invalid(extra, CHECKPOINT_SCHEMA, "additional property")
    bad_pending = copy.deepcopy(VALID_CHECKPOINT)
    bad_pending["pending_action"]["kind"] = "model_call"
    assert_invalid(bad_pending, CHECKPOINT_SCHEMA, "pending_action kind outside enum")


def test_checkpoint_pending_action_semantic_rules():
    no_tool = copy.deepcopy(VALID_CHECKPOINT)
    del no_tool["pending_action"]["tool_name"]
    assert check_checkpoint_semantics(no_tool), "tool_result without tool_name must be rejected"
    none_with_tool = copy.deepcopy(VALID_CHECKPOINT)
    none_with_tool["pending_action"] = {"kind": "none", "tool_name": "lookup"}
    assert check_checkpoint_semantics(none_with_tool), "kind none must not carry tool fields"
    approval = copy.deepcopy(VALID_CHECKPOINT)
    approval["pending_action"] = {"kind": "approval", "approval_key": "approved"}
    assert check_checkpoint_semantics(approval) == []
    approval_no_key = copy.deepcopy(VALID_CHECKPOINT)
    approval_no_key["pending_action"] = {"kind": "approval"}
    assert check_checkpoint_semantics(approval_no_key), "approval without approval_key must be rejected"
    assert check_checkpoint_semantics({"pending_action": None}) == []


@pytest.mark.parametrize("pause", [
    "BEFORE_NODE", "AFTER_NODE", "WAITING_APPROVAL",
    "WAITING_TOOL_RESULT", "BEFORE_TOOL_DISPATCH", "AFTER_TOOL_RESULT",
])
def test_all_six_pause_positions_accepted(pause):
    cp = mutate(VALID_CHECKPOINT, paused_at=pause)
    assert_valid(cp, CHECKPOINT_SCHEMA, pause)


# --- Compatibility enums -----------------------------------------------------

def test_compatibility_enums():
    assert ENUMS["classification"]["values"] == [
        "COMPATIBLE", "MIGRATION_REQUIRED", "INCOMPATIBLE", "UNVERIFIABLE",
    ]
    assert ENUMS["classification"]["fail_closed"] is True
    assert ENUMS["classification"]["default_for_unknown"] == "UNVERIFIABLE"
    assert [m["code"] for m in ENUMS["mutation_classes"]] == ["M01", "M02", "M03", "M04", "M05", "M06"]
    assert [m["name"] for m in ENUMS["mutation_classes"]] == [
        "M01_NODE_RENAME", "M02_NODE_DELETE", "M03_STATE_KEY_RENAME",
        "M04_FIELD_TYPE_NARROWING", "M05_TOOL_NAME_CHANGE",
        "M06_PENDING_TOOL_PARAM_CHANGE",
    ]
    assert ENUMS["pause_positions"] == [
        "BEFORE_NODE", "AFTER_NODE", "WAITING_APPROVAL",
        "WAITING_TOOL_RESULT", "BEFORE_TOOL_DISPATCH", "AFTER_TOOL_RESULT",
    ]
    assert ENUMS["graph_templates"] == [
        "G01-linear", "G02-conditional", "G03-approval", "G04-tool-chain",
    ]
    assert set(ENUMS["witness_operations"]) == {
        "map_node", "map_state_key", "cast_state_value",
        "map_tool_name", "map_tool_parameter",
    }
    assert set(ENUMS["node_kinds"]) == {
        "start", "task", "conditional", "approval", "tool", "terminal",
    }


# --- Canonical hash ----------------------------------------------------------

def test_canonical_hash_deterministic_and_order_invariant():
    obj = {
        "case_id": "CASE-CP-G01-P04-M05",
        "classification": "MIGRATION_REQUIRED",
        "state_loss_paths": [],
        "old_path": ["tool.lookup", "task.finalize", "terminal"],
    }
    assert canonical_sha256(obj) == canonical_sha256(obj)
    shuffled = {
        "old_path": ["tool.lookup", "task.finalize", "terminal"],
        "state_loss_paths": [],
        "classification": "MIGRATION_REQUIRED",
        "case_id": "CASE-CP-G01-P04-M05",
    }
    assert canonical_sha256(obj) == canonical_sha256(shuffled)
    assert canonical_bytes(obj) == (
        b'{"case_id":"CASE-CP-G01-P04-M05","classification":"MIGRATION_REQUIRED",'
        b'"old_path":["tool.lookup","task.finalize","terminal"],"state_loss_paths":[]}'
    )


def test_canonical_hash_set_arrays_sorted():
    a = {"required": ["b", "a"], "reads": ["z", "a"]}
    b = {"required": ["a", "b"], "reads": ["a", "z"]}
    assert canonical_sha256(a) == canonical_sha256(b)
    nodes_shuffled = copy.deepcopy(VALID_GRAPH_G01)
    nodes_shuffled["nodes"] = list(reversed(nodes_shuffled["nodes"]))
    nodes_shuffled["edges"] = list(reversed(nodes_shuffled["edges"]))
    assert canonical_sha256(VALID_GRAPH_G01) == canonical_sha256(nodes_shuffled)


def test_canonical_hash_semantic_array_order_preserved():
    a = {"completed_path": ["start", "prepare", "terminal"]}
    b = {"completed_path": ["prepare", "start", "terminal"]}
    assert canonical_sha256(a) != canonical_sha256(b)


def test_canonical_hash_excludes_wall_clock():
    base = {"case_id": "CASE-1", "classification": "COMPATIBLE"}
    with_clock = dict(base, created_at="2026-11-08T01:30:00Z", wall_clock=1730000000,
                      ui_state={"selected": True})
    assert canonical_sha256(base) == canonical_sha256(with_clock)
    assert b"created_at" not in canonical_bytes(with_clock)


def test_canonical_hash_rejects_uuid_and_machine_path():
    with pytest.raises(ValueError, match="UUID"):
        canonical_sha256({"run_id": "550e8400-e29b-41d4-a716-446655440000"})
    with pytest.raises(ValueError, match="machine path"):
        canonical_sha256({"export_path": "/home/hatch/workspace/out.json"})
    with pytest.raises(ValueError, match="machine path"):
        canonical_sha256({"export_path": "C:\\Users\\sam\\out.json"})
    with pytest.raises(ValueError, match="non-finite"):
        canonical_sha256({"score": math.inf})
    with pytest.raises(ValueError, match="non-finite"):
        canonical_sha256({"score": float("nan")})


def test_canonical_hash_number_rendering_fixed():
    assert canonical_bytes(1) == b"1"
    assert canonical_bytes(1.0) == b"1.0"
    assert canonical_bytes(1) != canonical_bytes(1.0)
    assert canonical_bytes(0.1) == b"0.1"
    assert canonical_bytes(-0.5) == b"-0.5"
    # UTF-8, not ASCII escapes.
    assert "续程".encode("utf-8") in canonical_bytes({"name": "续程矩阵"})
    assert b"\\u7eed" not in canonical_bytes({"name": "续程矩阵"})
    # No non-deterministic whitespace.
    assert b": " not in canonical_bytes({"a": 1, "b": [1, 2]})


def test_canonical_hash_matches_documented_example():
    doc = (REPO_ROOT / "contracts" / "CANONICAL_HASH.md").read_text(encoding="utf-8")
    match = re.search(r"```json example\n(.*?)```", doc, re.S)
    assert match, "CANONICAL_HASH.md must contain a ```json example block"
    example = json.loads(match.group(1))
    expected = re.search(r"SHA-256:\s*([0-9a-f]{64})", doc)
    assert expected, "CANONICAL_HASH.md must state the example SHA-256"
    assert canonical_sha256(example) == expected.group(1)
