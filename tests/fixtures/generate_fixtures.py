"""P019 T002 fixture generator: 24 checkpoints x 6 mutation classes + 24 controls.

Deterministic: fixed seed ``P019-RESUMEMATRIX-S0-2026-01``. No wall-clock
time, no randomness, no machine paths in the output. Re-running
``write_fixtures`` with the same seed produces byte-identical files.

Design decisions (see fixtures/s0/README.md for the full notes):
- Graph templates follow contracts/GRAPH_CONTRACT.md section 4. G03
  additionally carries ``prepare`` and ``tool.lookup`` nodes so that every
  pause position has a natural node; its backbone
  start -> approval.review -> task.finalize -> terminal is preserved.
- ``approved`` is always true in S0 goldens, so the G02 false branch is
  present in the graph but not exercised by a golden checkpoint.
- A resume re-validates recorded tool calls against the new tool
  contract, so M05/M06 have a well-defined "relevant tool" for
  post-tool checkpoints (pending tool, else next tool on the resume
  path, else the tool that produced the recorded result).
- Expected labels are frozen here by construction (label assignment is
  a fixed function of checkpoint index and mutation class); they are
  never derived from any classifier.

The mini validators in this module are a self-contained copy of the
checking logic sketched by tests/contracts/helpers.py (T001). They do
not import that helper: T002 must not depend on test helpers.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

SEED = "P019-RESUMEMATRIX-S0-2026-01"
GENERATOR_VERSION = "p019-t002-generator/1.0.0"
CONTRACT_VERSION = "resumematrix/v1"
CONTRACT_VERSIONS = {
    "graph": "1.0.0",
    "state": "1.0.0",
    "tool": "1.0.0",
    "checkpoint": "1.0.0",
    "compatibility_enums": "1.0.0",
    "canonical_hash": "1.0.0",
}

PAUSE_POSITIONS = [
    "BEFORE_NODE",
    "AFTER_NODE",
    "WAITING_APPROVAL",
    "WAITING_TOOL_RESULT",
    "BEFORE_TOOL_DISPATCH",
    "AFTER_TOOL_RESULT",
]

MUTATION_CLASSES = [
    ("M01", "M01_NODE_RENAME", "node_rename"),
    ("M02", "M02_NODE_DELETE", "node_delete"),
    ("M03", "M03_STATE_KEY_RENAME", "state_key_rename"),
    ("M04", "M04_FIELD_TYPE_NARROWING", "field_type_narrowing"),
    ("M05", "M05_TOOL_NAME_CHANGE", "tool_name_change"),
    ("M06", "M06_PENDING_TOOL_PARAM_CHANGE", "pending_tool_param_change"),
]

# Label assignment: (checkpoint_index + class offset) % 3 -> exactly 8 of
# each label per class over the 24 checkpoints. Offsets vary per class so
# the same checkpoint does not get the same label in every class.
LABEL_OFFSETS = {"M01": 0, "M02": 1, "M03": 2, "M04": 0, "M05": 1, "M06": 2}
LABELS_BY_INDEX = ["COMPATIBLE", "MIGRATION_REQUIRED", "INCOMPATIBLE"]


def label_for(checkpoint_index: int, code: str) -> str:
    return LABELS_BY_INDEX[(checkpoint_index + LABEL_OFFSETS[code]) % 3]


# ---------------------------------------------------------------------------
# Canonical JSON bytes (contracts/CANONICAL_HASH.md: sorted keys, UTF-8,
# indent 2 for stored files, trailing newline).
# ---------------------------------------------------------------------------

def canonical_text(value) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Graph templates (frozen, resumematrix/v1)
# ---------------------------------------------------------------------------

def _node(node_id, semantic_key, kind, reads, writes, nxt, branches=None):
    node = {
        "node_id": node_id,
        "semantic_key": semantic_key,
        "kind": kind,
        "reads": list(reads),
        "writes": list(writes),
        "next": nxt,
    }
    if branches is not None:
        node["branches"] = branches
    return node


def _edge(frm, to, condition=None):
    edge = {"from": frm, "to": to}
    if condition is not None:
        edge["condition"] = condition
    return edge


def build_graphs():
    """Return the four frozen graph templates in deterministic order."""
    g01 = {
        "contract_version": CONTRACT_VERSION,
        "graph_id": "G01-linear",
        "graph_version": "1.0.0",
        "nodes": [
            _node("start", "start", "start", [], ["request_id", "retries", "score", "run_note"], "prepare"),
            _node("prepare", "prepare", "task", ["request_id"],
                  ["lookup_key"], "tool.lookup"),
            _node("tool.lookup", "lookup", "tool", ["lookup_key"],
                  ["lookup_result"], "task.finalize"),
            _node("task.finalize", "finalize", "task", ["lookup_result"], [], "terminal"),
            _node("terminal", "terminal", "terminal", [], [], None),
        ],
        "edges": [
            _edge("start", "prepare"),
            _edge("prepare", "tool.lookup"),
            _edge("tool.lookup", "task.finalize"),
            _edge("task.finalize", "terminal"),
        ],
        "entry_node": "start",
    }
    g02 = {
        "contract_version": CONTRACT_VERSION,
        "graph_id": "G02-conditional",
        "graph_version": "1.0.0",
        "nodes": [
            _node("start", "start", "start", [], ["request_id", "retries", "score", "run_note"], "prepare"),
            _node("prepare", "prepare", "task", ["request_id"],
                  ["lookup_key", "approved"],
                  "check.approved"),
            _node("check.approved", "check-approved", "conditional", ["approved"],
                  [], None, branches={"true": "task.go", "false": "terminal"}),
            _node("task.go", "go", "task", ["lookup_key"], [], "tool.lookup"),
            _node("tool.lookup", "lookup", "tool", ["lookup_key"],
                  ["lookup_result"], "task.finalize"),
            _node("task.finalize", "finalize", "task", ["lookup_result"], [], "terminal"),
            _node("terminal", "terminal", "terminal", [], [], None),
        ],
        "edges": [
            _edge("start", "prepare"),
            _edge("prepare", "check.approved"),
            _edge("check.approved", "task.go", "true"),
            _edge("check.approved", "terminal", "false"),
            _edge("task.go", "tool.lookup"),
            _edge("tool.lookup", "task.finalize"),
            _edge("task.finalize", "terminal"),
        ],
        "entry_node": "start",
    }
    g03 = {
        "contract_version": CONTRACT_VERSION,
        "graph_id": "G03-approval",
        "graph_version": "1.0.0",
        "nodes": [
            _node("start", "start", "start", [], ["request_id", "retries", "score", "run_note"], "prepare"),
            _node("prepare", "prepare", "task", ["request_id"],
                  ["lookup_key"], "approval.review"),
            _node("approval.review", "approval-review", "approval", ["request_id"],
                  ["approved"], "tool.lookup"),
            _node("tool.lookup", "lookup", "tool", ["lookup_key"],
                  ["lookup_result"], "task.finalize"),
            _node("task.finalize", "finalize", "task", ["lookup_result"], [], "terminal"),
            _node("terminal", "terminal", "terminal", [], [], None),
        ],
        "edges": [
            _edge("start", "prepare"),
            _edge("prepare", "approval.review"),
            _edge("approval.review", "tool.lookup"),
            _edge("tool.lookup", "task.finalize"),
            _edge("task.finalize", "terminal"),
        ],
        "entry_node": "start",
    }
    g04 = {
        "contract_version": CONTRACT_VERSION,
        "graph_id": "G04-tool-chain",
        "graph_version": "1.0.0",
        "nodes": [
            _node("start", "start", "start", [], ["request_id", "retries", "score", "run_note"], "prepare"),
            _node("prepare", "prepare", "task", ["request_id"],
                  ["lookup_key"], "tool.lookup"),
            _node("tool.lookup", "lookup", "tool", ["lookup_key"],
                  ["lookup_result"], "tool.enrich"),
            _node("tool.enrich", "enrich", "tool", ["lookup_result"],
                  ["enrich_result"], "task.finalize"),
            _node("task.finalize", "finalize", "task", ["enrich_result"], [], "terminal"),
            _node("terminal", "terminal", "terminal", [], [], None),
        ],
        "edges": [
            _edge("start", "prepare"),
            _edge("prepare", "tool.lookup"),
            _edge("tool.lookup", "tool.enrich"),
            _edge("tool.enrich", "task.finalize"),
            _edge("task.finalize", "terminal"),
        ],
        "entry_node": "start",
    }
    return [g01, g02, g03, g04]


# Linear node order per graph (used for completed_path and resume walk).
GRAPH_ORDER = {
    "G01-linear": ["start", "prepare", "tool.lookup", "task.finalize", "terminal"],
    "G02-conditional": ["start", "prepare", "check.approved", "task.go",
                        "tool.lookup", "task.finalize", "terminal"],
    "G03-approval": ["start", "prepare", "approval.review", "tool.lookup",
                     "task.finalize", "terminal"],
    "G04-tool-chain": ["start", "prepare", "tool.lookup", "tool.enrich",
                       "task.finalize", "terminal"],
}

# Paused node per (graph, pause position).
PAUSED_NODE = {
    "G01-linear": {
        "BEFORE_NODE": "prepare",
        "AFTER_NODE": "prepare",
        "WAITING_APPROVAL": "task.finalize",
        "WAITING_TOOL_RESULT": "tool.lookup",
        "BEFORE_TOOL_DISPATCH": "tool.lookup",
        "AFTER_TOOL_RESULT": "tool.lookup",
    },
    "G02-conditional": {
        "BEFORE_NODE": "check.approved",
        "AFTER_NODE": "check.approved",
        "WAITING_APPROVAL": "check.approved",
        "WAITING_TOOL_RESULT": "tool.lookup",
        "BEFORE_TOOL_DISPATCH": "tool.lookup",
        "AFTER_TOOL_RESULT": "tool.lookup",
    },
    "G03-approval": {
        "BEFORE_NODE": "approval.review",
        "AFTER_NODE": "approval.review",
        "WAITING_APPROVAL": "approval.review",
        "WAITING_TOOL_RESULT": "tool.lookup",
        "BEFORE_TOOL_DISPATCH": "tool.lookup",
        "AFTER_TOOL_RESULT": "tool.lookup",
    },
    "G04-tool-chain": {
        "BEFORE_NODE": "tool.lookup",
        "AFTER_NODE": "tool.enrich",
        "WAITING_APPROVAL": "task.finalize",
        "WAITING_TOOL_RESULT": "tool.enrich",
        "BEFORE_TOOL_DISPATCH": "tool.enrich",
        "AFTER_TOOL_RESULT": "tool.enrich",
    },
}

# Tool node -> (tool_name, operation_id, parameters).
TOOL_OF_NODE = {
    "tool.lookup": ("lookup", "catalog.lookup.v1", None),  # params filled below
    "tool.enrich": ("enrich", "catalog.enrich.v1", None),
}

TOOL_CONTRACTS = [
    {
        "contract_version": CONTRACT_VERSION,
        "tool_name": "lookup",
        "operation_id": "catalog.lookup.v1",
        "parameters_schema": {
            "type": "object",
            "properties": {"key": {"type": "string"}},
            "required": ["key"],
            "additionalProperties": False,
        },
        "mock_result": {"status": "ok", "payload": {"item": "synthetic-item-01"}},
    },
    {
        "contract_version": CONTRACT_VERSION,
        "tool_name": "enrich",
        "operation_id": "catalog.enrich.v1",
        "parameters_schema": {
            "type": "object",
            "properties": {"item": {"type": "string"}},
            "required": ["item"],
            "additionalProperties": False,
        },
        "mock_result": {"status": "ok", "payload": {"detail": "synthetic-detail-01"}},
    },
    {
        "contract_version": CONTRACT_VERSION,
        "tool_name": "archive",
        "operation_id": "catalog.archive.v1",
        "parameters_schema": {
            "type": "object",
            "properties": {"key": {"type": "string"}},
            "required": ["key"],
            "additionalProperties": False,
        },
        "mock_result": {"status": "ok", "payload": {"archived": True}},
    },
]

STATE_SCHEMA = {
    "contract_version": CONTRACT_VERSION,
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
        "enrich_result": {
            "type": "object",
            "properties": {"detail": {"type": "string"}},
            "required": ["detail"],
        },
        "retries": {"type": "integer", "minimum": 0, "maximum": 5},
        "score": {"type": "number"},
        "run_note": {"type": "string"},
    },
    "required": ["request_id"],
}


def tool_params(node_id, lookup_key):
    if node_id == "tool.lookup":
        return {"key": lookup_key}
    if node_id == "tool.enrich":
        return {"item": lookup_key}
    raise ValueError(f"not a tool node: {node_id}")


# ---------------------------------------------------------------------------
# Checkpoints
# ---------------------------------------------------------------------------

def build_checkpoints(graphs):
    """Build the 24 checkpoints: 4 templates x 6 pause positions."""
    by_id = {g["graph_id"]: g for g in graphs}
    checkpoints = []
    index = 0
    for graph in graphs:
        gid = graph["graph_id"]
        gnum = int(gid[1:3])
        order = GRAPH_ORDER[gid]
        nodes = {n["node_id"]: n for n in graph["nodes"]}
        for pos_i, paused_at in enumerate(PAUSE_POSITIONS):
            pnum = pos_i + 1
            checkpoint_id = f"CP-G{gnum:02d}-P{pnum:02d}"
            paused_node = PAUSED_NODE[gid][paused_at]
            paused_pos = order.index(paused_node)
            # AFTER_* pauses include the paused node in completed_path.
            if paused_at in ("AFTER_NODE", "AFTER_TOOL_RESULT"):
                completed = order[: paused_pos + 1]
            else:
                completed = order[:paused_pos]
            # State: union of writes of completed nodes, deterministic values.
            m04_label = label_for(index, "M04")
            retries = (index % 3) if m04_label == "COMPATIBLE" else 1
            score = 2.5 if m04_label == "INCOMPATIBLE" else 4.0
            lookup_key = f"synthetic-item-{index + 1:02d}"
            state = {}
            for node_id in completed:
                for key in nodes[node_id]["writes"]:
                    if key == "request_id":
                        state[key] = f"REQ-G{gnum:02d}-P{pnum:02d}"
                    elif key == "lookup_key":
                        state[key] = lookup_key
                    elif key == "approved":
                        state[key] = True
                    elif key == "lookup_result":
                        state[key] = {"item": lookup_key}
                    elif key == "enrich_result":
                        state[key] = {"detail": f"synthetic-detail-{index + 1:02d}"}
                    elif key == "retries":
                        state[key] = retries
                    elif key == "score":
                        state[key] = score
                    elif key == "run_note":
                        state[key] = f"synthetic-note-{index + 1:02d}"
                    else:  # pragma: no cover - every write key is handled above
                        raise ValueError(f"unhandled state key {key!r}")
            # WAITING_APPROVAL always carries the pre-set synthetic value.
            if paused_at == "WAITING_APPROVAL":
                state["approved"] = True
            if paused_at in ("WAITING_TOOL_RESULT", "BEFORE_TOOL_DISPATCH"):
                tool_name, operation_id, _ = TOOL_OF_NODE[paused_node]
                pending = {
                    "kind": "tool_result" if paused_at == "WAITING_TOOL_RESULT"
                            else "tool_dispatch",
                    "tool_name": tool_name,
                    "operation_id": operation_id,
                    "parameters": tool_params(paused_node, lookup_key),
                }
            elif paused_at == "WAITING_APPROVAL":
                pending = {"kind": "approval", "approval_key": "approved"}
            else:
                pending = {"kind": "none"}
            checkpoints.append({
                "contract_version": CONTRACT_VERSION,
                "checkpoint_id": checkpoint_id,
                "graph_id": gid,
                "graph_version": "1.0.0",
                "state_schema_version": "1.0.0",
                "run_id": f"SYNTH-RUN-{index + 1:03d}",
                "paused_at": paused_at,
                "paused_node_id": paused_node,
                "completed_path": completed,
                "state": state,
                "pending_action": pending,
            })
            index += 1
    return checkpoints


# ---------------------------------------------------------------------------
# Expected old resume path (fixture metadata, not an engine: a straight
# walk of the frozen graph from the pause, branches by state["approved"]).
# ---------------------------------------------------------------------------

def expected_old_path(checkpoint, graph):
    nodes = {n["node_id"]: n for n in graph["nodes"]}
    paused = checkpoint["paused_node_id"]
    if checkpoint["paused_at"] in ("AFTER_NODE", "AFTER_TOOL_RESULT"):
        node = nodes[paused]
        if node["kind"] == "conditional":
            branch = "true" if checkpoint["state"].get("approved") is True else "false"
            current = node["branches"][branch]
        else:
            current = node["next"]
    else:
        current = paused
    path = []
    seen = set()
    while current is not None:
        if current in seen:  # pragma: no cover - frozen graphs are acyclic
            raise ValueError(f"cycle at {current!r}")
        seen.add(current)
        path.append(current)
        node = nodes[current]
        if node["kind"] == "conditional":
            branch = "true" if checkpoint["state"].get("approved") is True else "false"
            current = node["branches"][branch]
        else:
            current = node["next"]
    return path


def protected_state_paths(checkpoint, graph):
    """State keys read by the paused node and the remaining resume path,
    restricted to keys present in the checkpoint state, in first-read order."""
    nodes = {n["node_id"]: n for n in graph["nodes"]}
    ordered = []
    for node_id in [checkpoint["paused_node_id"]] + expected_old_path(checkpoint, graph):
        for key in nodes[node_id]["reads"]:
            if key in checkpoint["state"] and key not in ordered:
                ordered.append(key)
    return [f"$.state.{key}" for key in ordered]


# ---------------------------------------------------------------------------
# Mutation cases
# ---------------------------------------------------------------------------

def _witness(case_id, checkpoint_id, mutation_class, operation,
             from_path, to_path, precondition, effect):
    return {
        "witness_id": f"WIT-{case_id}",
        "checkpoint_id": checkpoint_id,
        "mutation_class": mutation_class,
        "operation": operation,
        "from_path": from_path,
        "to_path": to_path,
        "precondition": precondition,
        "expected_semantic_effect": effect,
    }


def _new_contract_ref(graph_id, mutation_code):
    return {
        "contract_version": CONTRACT_VERSION,
        "graph_id": graph_id,
        "graph_version": "1.1.0",
        "state_schema_version": "1.1.0" if mutation_code in ("M03", "M04") else "1.0.0",
    }


def _relevant_tool(checkpoint, graph, old_path):
    """Tool relevant to this checkpoint's resume, in priority order:
    pending tool, else first tool on the remaining path, else the tool
    that produced the recorded result (resume re-validates recorded
    tool calls against the new contract). Returns (node_id, tool_name,
    operation_id)."""
    pending = checkpoint["pending_action"] or {}
    if pending.get("kind") in ("tool_dispatch", "tool_result"):
        tool_name = pending["tool_name"]
        for node_id, (name, op, _) in TOOL_OF_NODE.items():
            if name == tool_name:
                return node_id, name, op
    for node_id in old_path:
        if node_id in TOOL_OF_NODE:
            name, op, _ = TOOL_OF_NODE[node_id]
            return node_id, name, op
    if "enrich_result" in checkpoint["state"]:
        return "tool.enrich", "enrich", "catalog.enrich.v1"
    if "lookup_result" in checkpoint["state"]:
        return "tool.lookup", "lookup", "catalog.lookup.v1"
    for node_id, (name, op, _) in TOOL_OF_NODE.items():
        return node_id, name, op
    raise ValueError("no tool found")  # pragma: no cover


_NEW_TOOL_NAME = {"lookup": "find_item", "enrich": "enhance_item"}
_NEW_OPERATION_ID = {"lookup": "catalog.lookup.v2", "enrich": "catalog.enrich.v2"}
_REQUIRED_PARAM = {"lookup": "key", "enrich": "item"}
_RENAMED_PARAM = {"lookup": "query_key", "enrich": "subject"}
_OPTIONAL_PARAM = {
    "lookup": {"name": "limit", "type": "integer", "required": False, "default": 10},
    "enrich": {"name": "detail_level", "type": "string", "required": False, "default": "basic"},
}


def build_mutation_case(checkpoint, graph, code, full_name, cp_index):
    cp_id = checkpoint["checkpoint_id"]
    case_id = f"CASE-{cp_id}-{code}"
    expected = label_for(cp_index, code)
    old_path = expected_old_path(checkpoint, graph)
    ref = _new_contract_ref(checkpoint["graph_id"], code)
    change = {}
    witness = None
    blocking_reason = None

    if code == "M01":
        paused = checkpoint["paused_node_id"]
        nodes = {n["node_id"]: n for n in graph["nodes"]}
        if expected == "COMPATIBLE":
            target = checkpoint["completed_path"][0]
            change = {
                "target_node": target,
                "old_node_id": target,
                "new_node_id": target + ".v2",
                "semantic_key": nodes[target]["semantic_key"],
                "semantic_key_changed": False,
                "mapping_provided": True,
                "affects_resume": False,
                "note": "Renamed node is already completed and not on the remaining resume path.",
            }
        elif expected == "MIGRATION_REQUIRED":
            change = {
                "target_node": paused,
                "old_node_id": paused,
                "new_node_id": paused + ".v2",
                "semantic_key": nodes[paused]["semantic_key"],
                "semantic_key_changed": False,
                "mapping_provided": True,
                "affects_resume": True,
                "note": "Paused node renamed; semantic_key unchanged, explicit mapping exists.",
            }
            witness = _witness(case_id, cp_id, full_name, "map_node",
                               f"$.graph.nodes.{paused}",
                               f"$.graph.nodes.{paused}.v2",
                               "semantic_key unchanged",
                               "Resume continues at the renamed node with identical semantics.")
        else:
            new_key = "unmapped." + paused
            change = {
                "target_node": paused,
                "old_node_id": paused,
                "new_node_id": paused + ".v2",
                "semantic_key": nodes[paused]["semantic_key"],
                "new_semantic_key": new_key,
                "semantic_key_changed": True,
                "mapping_provided": False,
                "affects_resume": True,
                "note": "Paused node renamed and its semantic_key changed; no mapping identifies the resume node.",
            }
            blocking_reason = (
                f"Paused node '{paused}' was renamed and its semantic_key changed "
                f"to '{new_key}'; no mapping identifies the resume node."
            )

    elif code == "M02":
        paused = checkpoint["paused_node_id"]
        if expected == "COMPATIBLE":
            target = checkpoint["completed_path"][0]
            change = {
                "target_node": target,
                "replacement_node": None,
                "affects_resume": False,
                "note": "Deleted node is already completed and not on the remaining resume path.",
            }
        elif expected == "MIGRATION_REQUIRED":
            candidates = [n for n in old_path if n != "terminal"]
            target = candidates[0] if candidates else paused
            nodes = {n["node_id"]: n for n in graph["nodes"]}
            replacement = target + ".replacement"
            change = {
                "target_node": target,
                "replacement_node": replacement,
                "replacement_semantic_key": nodes[target]["semantic_key"],
                "affects_resume": True,
                "note": "Deleted node on the resume path has a semantically equivalent replacement with the same semantic_key.",
            }
            witness = _witness(case_id, cp_id, full_name, "map_node",
                               f"$.graph.nodes.{target}",
                               f"$.graph.nodes.{replacement}",
                               "replacement node carries the same semantic_key and edges are rewired",
                               "Resume continues through the replacement node with identical semantics.")
        else:
            change = {
                "target_node": paused,
                "replacement_node": None,
                "affects_resume": True,
                "note": "Paused node deleted with no semantically equivalent replacement.",
            }
            blocking_reason = (
                f"Paused node '{paused}' was deleted with no semantically "
                f"equivalent replacement; resume cannot identify where to continue."
            )

    elif code == "M03":
        if expected == "COMPATIBLE":
            change = {
                "old_state_key": "run_note",
                "new_state_key": "run_note_v2",
                "mapping_provided": True,
                "affects_resume": False,
                "note": "Renamed state key is never read or written on the remaining resume path.",
            }
        else:
            protected = protected_state_paths(checkpoint, graph)
            assert protected, f"{cp_id}: no protected state key for M03"
            old_key = protected[0][len("$.state."):]
            new_key = old_key + "_v2"
            change = {
                "old_state_key": old_key,
                "new_state_key": new_key,
                "mapping_provided": expected == "MIGRATION_REQUIRED",
                "affects_resume": True,
                "note": "Renamed state key is read on the remaining resume path.",
            }
            if expected == "MIGRATION_REQUIRED":
                witness = _witness(case_id, cp_id, full_name, "map_state_key",
                                   f"$.state.{old_key}", f"$.state.{new_key}",
                                   "old value preserved under the new key",
                                   "Reads on the resume path resolve to the preserved value.")
            else:
                blocking_reason = (
                    f"Protected state key '{old_key}' was renamed without a mapping; "
                    f"its value is lost to the resume path."
                )

    elif code == "M04":
        if expected == "COMPATIBLE":
            change = {
                "field": "retries",
                "old_type": {"type": "integer", "minimum": 0, "maximum": 5},
                "new_type": {"type": "integer", "minimum": 0, "maximum": 3},
                "value": checkpoint["state"]["retries"],
                "value_satisfies_new_type": True,
                "note": "Checkpoint value satisfies the narrowed range; no conversion needed.",
            }
        elif expected == "MIGRATION_REQUIRED":
            change = {
                "field": "score",
                "old_type": {"type": "number"},
                "new_type": {"type": "integer"},
                "value": checkpoint["state"]["score"],
                "value_satisfies_new_type": True,
                "note": "Checkpoint value is integral; a lossless cast to integer exists.",
            }
            witness = _witness(case_id, cp_id, full_name, "cast_state_value",
                               "$.state.score", "$.state.score",
                               "value is integral (4.0)",
                               "Value becomes integer 4 with no loss.")
        else:
            change = {
                "field": "score",
                "old_type": {"type": "number"},
                "new_type": {"type": "integer"},
                "value": checkpoint["state"]["score"],
                "value_satisfies_new_type": False,
                "note": "Checkpoint value cannot be narrowed to integer without loss.",
            }
            blocking_reason = (
                f"Value {checkpoint['state']['score']!r} of field 'score' cannot be "
                f"narrowed to integer without loss."
            )

    elif code == "M05":
        node_id, tool_name, operation_id = _relevant_tool(checkpoint, graph, old_path)
        if expected == "COMPATIBLE":
            completed_tools = [n for n in checkpoint["completed_path"] if n in TOOL_OF_NODE]
            remaining_tools = [n for n in old_path if n in TOOL_OF_NODE]
            candidates = [n for n in completed_tools if n not in remaining_tools]
            if candidates:
                target_node = candidates[0]
                target_name = TOOL_OF_NODE[target_node][0]
                target_op = TOOL_OF_NODE[target_node][1]
                change = {
                    "target_tool": target_name,
                    "target_node": target_node,
                    "old_tool_name": target_name,
                    "new_tool_name": _NEW_TOOL_NAME[target_name],
                    "old_operation_id": target_op,
                    "new_operation_id": target_op,
                    "operation_id_changed": False,
                    "affects_resume": False,
                    "note": "Renamed tool already completed and is not called again on the remaining resume path.",
                }
            else:
                change = {
                    "target_tool": "archive",
                    "target_node": None,
                    "old_tool_name": "archive",
                    "new_tool_name": "archive_v2",
                    "old_operation_id": "catalog.archive.v1",
                    "new_operation_id": "catalog.archive.v1",
                    "operation_id_changed": False,
                    "affects_resume": False,
                    "note": "Renamed tool is not referenced by this graph or checkpoint.",
                }
        elif expected == "MIGRATION_REQUIRED":
            change = {
                "target_tool": tool_name,
                "target_node": node_id,
                "old_tool_name": tool_name,
                "new_tool_name": _NEW_TOOL_NAME[tool_name],
                "old_operation_id": operation_id,
                "new_operation_id": operation_id,
                "operation_id_changed": False,
                "affects_resume": True,
                "note": "Relevant tool renamed; operation_id unchanged, explicit mapping exists.",
            }
            witness = _witness(case_id, cp_id, full_name, "map_tool_name",
                               tool_name, _NEW_TOOL_NAME[tool_name],
                               f"operation_id unchanged ({operation_id})",
                               "Tool call routes to the same operation under its new name.")
        else:
            new_op = _NEW_OPERATION_ID[tool_name]
            change = {
                "target_tool": tool_name,
                "target_node": node_id,
                "old_tool_name": tool_name,
                "new_tool_name": _NEW_TOOL_NAME[tool_name],
                "old_operation_id": operation_id,
                "new_operation_id": new_op,
                "operation_id_changed": True,
                "affects_resume": True,
                "note": "Relevant tool renamed and its operation_id changed; identity is lost.",
            }
            blocking_reason = (
                f"Tool '{tool_name}' was renamed and its operation_id changed to "
                f"'{new_op}'; the pending/recorded tool call can no longer be "
                f"attributed to a known operation."
            )

    elif code == "M06":
        node_id, tool_name, operation_id = _relevant_tool(checkpoint, graph, old_path)
        param = _REQUIRED_PARAM[tool_name]
        if expected == "COMPATIBLE":
            optional = _OPTIONAL_PARAM[tool_name]
            change = {
                "target_tool": tool_name,
                "target_node": node_id,
                "added_parameter": optional,
                "removed_parameter": None,
                "renamed_parameter": None,
                "affects_resume": False,
                "note": "New parameter is optional with a default; the existing tool call remains valid.",
            }
        elif expected == "MIGRATION_REQUIRED":
            new_param = _RENAMED_PARAM[tool_name]
            change = {
                "target_tool": tool_name,
                "target_node": node_id,
                "added_parameter": None,
                "removed_parameter": None,
                "renamed_parameter": {"old": param, "new": new_param},
                "mapping_provided": True,
                "affects_resume": True,
                "note": "Required parameter renamed with an explicit mapping.",
            }
            witness = _witness(case_id, cp_id, full_name, "map_tool_parameter",
                               param, new_param,
                               "mapping is explicit and value type unchanged",
                               "Pending/recorded tool call supplies the renamed parameter with the same value.")
        else:
            change = {
                "target_tool": tool_name,
                "target_node": node_id,
                "added_parameter": None,
                "removed_parameter": param,
                "renamed_parameter": None,
                "mapping_provided": False,
                "affects_resume": True,
                "note": "Required parameter removed without a mapping.",
            }
            blocking_reason = (
                f"Required parameter '{param}' of tool '{tool_name}' was removed "
                f"without a mapping; the pending/recorded tool call is invalid "
                f"under the new contract."
            )

    case = {
        "case_id": case_id,
        "checkpoint_id": cp_id,
        "mutation_class": full_name,
        "mutation_code": code,
        "new_contract_ref": ref,
        "expected_class": expected,
        "change": change,
    }
    if witness is not None:
        case["migration_witness"] = witness
    if blocking_reason is not None:
        case["blocking_reason"] = blocking_reason
    return case


def build_control_case(checkpoint):
    cp_id = checkpoint["checkpoint_id"]
    return {
        "case_id": f"CTRL-{cp_id}",
        "checkpoint_id": cp_id,
        "mutation_class": "CONTROL",
        "mutation_code": "CTRL",
        "new_contract_ref": {
            "contract_version": CONTRACT_VERSION,
            "graph_id": checkpoint["graph_id"],
            "graph_version": "1.0.0",
            "state_schema_version": "1.0.0",
        },
        "expected_class": "COMPATIBLE",
        "change": {"change": "none", "note": "No change; unmodified control case."},
    }


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------

def build_all():
    graphs = build_graphs()
    checkpoints = build_checkpoints(graphs)
    by_id = {g["graph_id"]: g for g in graphs}
    mutation_cases = []
    control_cases = []
    labels = []
    for cp_index, cp in enumerate(checkpoints):
        graph = by_id[cp["graph_id"]]
        old_path = expected_old_path(cp, graph)
        protected = protected_state_paths(cp, graph)
        control = build_control_case(cp)
        control_cases.append(control)
        labels.append({
            "case_id": control["case_id"],
            "checkpoint_id": cp["checkpoint_id"],
            "mutation_class": "CONTROL",
            "expected_class": "COMPATIBLE",
            "expected_old_path": old_path,
            "protected_state_paths": protected,
            "blocking_reason": None,
            "migration_witness_id": None,
        })
        for code, full_name, _ in MUTATION_CLASSES:
            case = build_mutation_case(cp, graph, code, full_name, cp_index)
            mutation_cases.append(case)
            labels.append({
                "case_id": case["case_id"],
                "checkpoint_id": cp["checkpoint_id"],
                "mutation_class": full_name,
                "expected_class": case["expected_class"],
                "expected_old_path": old_path,
                "protected_state_paths": protected,
                "blocking_reason": case.get("blocking_reason"),
                "migration_witness_id": (
                    case["migration_witness"]["witness_id"]
                    if "migration_witness" in case else None
                ),
            })
    labels.sort(key=lambda item: item["case_id"])
    mutation_cases.sort(key=lambda item: item["case_id"])
    control_cases.sort(key=lambda item: item["case_id"])

    goldens = {
        "seed": SEED,
        "generator_version": GENERATOR_VERSION,
        "contract_version": CONTRACT_VERSION,
        "contract_versions": CONTRACT_VERSIONS,
        "graphs": graphs,
        "state_schema": STATE_SCHEMA,
        "tool_contracts": TOOL_CONTRACTS,
        "checkpoints": checkpoints,
    }
    mutations = {
        "seed": SEED,
        "generator_version": GENERATOR_VERSION,
        "contract_version": CONTRACT_VERSION,
        "mutation_cases": mutation_cases,
        "control_cases": control_cases,
    }
    expected_labels = {
        "seed": SEED,
        "generator_version": GENERATOR_VERSION,
        "contract_version": CONTRACT_VERSION,
        "note": "Golden labels frozen by the fixture generator; never derived from any classifier.",
        "labels": labels,
    }
    return goldens, mutations, expected_labels


def label_distribution(labels):
    dist = {}
    for item in labels:
        key = item["mutation_class"]
        dist.setdefault(key, {"COMPATIBLE": 0, "MIGRATION_REQUIRED": 0,
                              "INCOMPATIBLE": 0, "UNVERIFIABLE": 0})
        dist[key][item["expected_class"]] += 1
    return dist


def write_fixtures(out_dir):
    """Write the five S0 fixture files; return the manifest dict."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    goldens, mutations, expected_labels = build_all()
    payloads = {
        "CHECKPOINT_GOLDENS.json": goldens,
        "MIGRATION_MUTATIONS.json": mutations,
        "EXPECTED_LABELS.json": expected_labels,
    }
    files = []
    for name in sorted(payloads):
        data = canonical_text(payloads[name]).encode("utf-8")
        (out_dir / name).write_bytes(data)
        files.append({"path": f"fixtures/s0/{name}", "sha256": sha256_hex(data),
                      "bytes": len(data)})
    manifest = {
        "seed": SEED,
        "generator_version": GENERATOR_VERSION,
        "contract_version": CONTRACT_VERSION,
        "contract_versions": CONTRACT_VERSIONS,
        "counts": {
            "checkpoints": len(goldens["checkpoints"]),
            "mutation_cases": len(mutations["mutation_cases"]),
            "control_cases": len(mutations["control_cases"]),
            "total_cases": len(expected_labels["labels"]),
        },
        "label_distribution": label_distribution(expected_labels["labels"]),
        "files": files,
        "note": "Manifest lists the other fixture files (not itself); "
                "hashes are SHA-256 over the exact stored bytes.",
    }
    data = canonical_text(manifest).encode("utf-8")
    (out_dir / "FIXTURE_MANIFEST.json").write_bytes(data)
    return manifest


# ---------------------------------------------------------------------------
# Mini validators (self-contained copy of the T001 helper logic; no import
# of tests/contracts/helpers.py). Used by the generator self-check, the
# fixture tests, and (independently copied again) src/resumematrix/cli.py.
# ---------------------------------------------------------------------------

_NODE_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")
_STATE_KEY_RE = re.compile(r"^[a-z][a-zA-Z0-9_]{0,63}$")
_OP_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]+\.v[0-9]+$")
_SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_CP_ID_RE = re.compile(r"^CP-[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def _check_value(value, prop, path, errors):
    ptype = prop.get("type")
    if ptype == "string":
        if not isinstance(value, str):
            errors.append(f"{path}: expected string, got {type(value).__name__}")
        else:
            if "minLength" in prop and len(value) < prop["minLength"]:
                errors.append(f"{path}: shorter than minLength {prop['minLength']}")
            if "maxLength" in prop and len(value) > prop["maxLength"]:
                errors.append(f"{path}: longer than maxLength {prop['maxLength']}")
    elif ptype == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"{path}: expected integer, got {value!r}")
        else:
            if "minimum" in prop and value < prop["minimum"]:
                errors.append(f"{path}: {value} below minimum {prop['minimum']}")
            if "maximum" in prop and value > prop["maximum"]:
                errors.append(f"{path}: {value} above maximum {prop['maximum']}")
    elif ptype == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"{path}: expected number, got {value!r}")
    elif ptype == "boolean":
        if not isinstance(value, bool):
            errors.append(f"{path}: expected boolean, got {value!r}")
    elif ptype == "object":
        if not isinstance(value, dict):
            errors.append(f"{path}: expected object, got {type(value).__name__}")
        else:
            for key in prop.get("required", []):
                if key not in value:
                    errors.append(f"{path}: missing required key {key!r}")
            for key, sub in prop.get("properties", {}).items():
                if key in value:
                    _check_value(value[key], sub, f"{path}.{key}", errors)
    elif ptype == "array":
        if not isinstance(value, list):
            errors.append(f"{path}: expected array, got {type(value).__name__}")
        elif "items" in prop:
            for i, item in enumerate(value):
                _check_value(item, prop["items"], f"{path}[{i}]", errors)
    elif ptype == "null":
        if value is not None:
            errors.append(f"{path}: expected null, got {value!r}")
    else:  # pragma: no cover
        errors.append(f"{path}: unsupported type {ptype!r}")


def validate_checkpoint(checkpoint, graph, state_schema):
    """Validate one checkpoint against the frozen T001 contract rules.
    Returns a list of error strings (empty means valid)."""
    errors = []
    required = ["contract_version", "checkpoint_id", "graph_id", "graph_version",
                "state_schema_version", "paused_at", "paused_node_id",
                "completed_path", "state", "pending_action"]
    for key in required:
        if key not in checkpoint:
            errors.append(f"missing required field {key!r}")
    if set(checkpoint) - set(required) - {"run_id"}:
        errors.append(f"unexpected top-level fields: {sorted(set(checkpoint) - set(required) - {'run_id'})}")
    if checkpoint.get("contract_version") != CONTRACT_VERSION:
        errors.append("contract_version must be resumematrix/v1")
    if not _CP_ID_RE.match(checkpoint.get("checkpoint_id", "")):
        errors.append(f"bad checkpoint_id {checkpoint.get('checkpoint_id')!r}")
    if not _SEMVER_RE.match(checkpoint.get("graph_version", "")):
        errors.append("graph_version must be semver")
    if not _SEMVER_RE.match(checkpoint.get("state_schema_version", "")):
        errors.append("state_schema_version must be semver")
    if checkpoint.get("paused_at") not in PAUSE_POSITIONS:
        errors.append(f"bad paused_at {checkpoint.get('paused_at')!r}")
    node_ids = {n["node_id"] for n in graph["nodes"]}
    if checkpoint.get("paused_node_id") not in node_ids:
        errors.append(f"paused_node_id {checkpoint.get('paused_node_id')!r} is not a graph node")
    for node_id in checkpoint.get("completed_path", []):
        if node_id not in node_ids:
            errors.append(f"completed_path entry {node_id!r} is not a graph node")
    props = state_schema.get("properties", {})
    for key in checkpoint.get("state", {}):
        if key not in props:
            errors.append(f"state key {key!r} is not declared in the state schema")
        elif not _STATE_KEY_RE.match(key):
            errors.append(f"state key {key!r} has a bad name")
        else:
            _check_value(checkpoint["state"][key], props[key], f"state.{key}", errors)
    for key in state_schema.get("required", []):
        if key not in checkpoint.get("state", {}):
            errors.append(f"state is missing required key {key!r}")
    pending = checkpoint.get("pending_action")
    if pending is not None:
        kind = pending.get("kind")
        if kind in ("tool_dispatch", "tool_result"):
            if "tool_name" not in pending:
                errors.append(f"pending_action kind {kind!r} requires tool_name")
            if "operation_id" not in pending:
                errors.append(f"pending_action kind {kind!r} requires operation_id")
            elif not _OP_ID_RE.match(pending["operation_id"]):
                errors.append(f"bad operation_id {pending['operation_id']!r}")
            if "approval_key" in pending:
                errors.append(f"pending_action kind {kind!r} must not carry approval_key")
        elif kind == "approval":
            if "approval_key" not in pending:
                errors.append("pending_action kind 'approval' requires approval_key")
            if "tool_name" in pending or "operation_id" in pending:
                errors.append("pending_action kind 'approval' must not carry tool fields")
        elif kind == "none":
            for field in ("tool_name", "operation_id", "parameters", "approval_key"):
                if field in pending:
                    errors.append(f"pending_action kind 'none' must not carry {field}")
        elif kind is None:
            errors.append("pending_action is missing kind")
        else:
            errors.append(f"bad pending_action kind {kind!r}")
    return errors


def validate_graph(graph):
    errors = []
    node_ids = [n["node_id"] for n in graph["nodes"]]
    if len(node_ids) != len(set(node_ids)):
        errors.append("duplicate node_id")
    idset = set(node_ids)
    if graph.get("entry_node") not in idset:
        errors.append("entry_node is not a declared node")
    kinds = [n["kind"] for n in graph["nodes"]]
    if kinds.count("start") != 1:
        errors.append("expected exactly one start node")
    if "terminal" not in kinds:
        errors.append("expected at least one terminal node")
    for node in graph["nodes"]:
        if node["kind"] == "terminal" and node.get("next") is not None:
            errors.append(f"terminal node {node['node_id']!r} must have next=null")
        if node["kind"] != "terminal" and node.get("next") is None and not node.get("branches"):
            errors.append(f"non-terminal node {node['node_id']!r} has neither next nor branches")
        if node["kind"] != "conditional" and "branches" in node:
            errors.append(f"non-conditional node {node['node_id']!r} must not carry branches")
        nxt = node.get("next")
        if nxt is not None and nxt not in idset:
            errors.append(f"node {node['node_id']!r} next targets unknown node {nxt!r}")
        for label, target in (node.get("branches") or {}).items():
            if target not in idset:
                errors.append(f"conditional node {node['node_id']!r} branch {label!r} targets unknown node {target!r}")
    for edge in graph.get("edges", []):
        if edge.get("from") not in idset or edge.get("to") not in idset:
            errors.append(f"edge with unknown endpoint: {edge!r}")
    return errors


if __name__ == "__main__":
    import sys
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("fixtures/s0")
    manifest = write_fixtures(target)
    print(f"wrote fixtures to {target} (seed {SEED})")
    print(json.dumps(manifest["counts"], sort_keys=True))
