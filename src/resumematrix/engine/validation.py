"""Frozen-whitelist validation for resumematrix/v1 (P019 T004).

Only structural defects that make a graph / checkpoint / schema /
tool contract *uninterpretable* are hard validation problems (the
engine then reports ``unverifiable``). Semantic mismatches that the
resume walk itself can check -- a renamed state key a node still
reads, a deleted node's predecessor left with ``next=None``, a
branch target that no longer exists -- are deliberately NOT hard
problems here: the walk reports them as ``blocked`` with a reason
and first fork, exactly as the S0 minimal engine did. Rejecting
them up front would change the trace status for the frozen
mutation cases (M02/M03) and break S0 equivalence.

Hard problems include:

* wrong / missing ``contract_version`` (must be ``resumematrix/v1``);
* node count / edge count / reads-writes count outside frozen bounds;
* unknown node kind (whitelist is exactly the six frozen kinds);
* duplicate ``node_id`` or duplicate ``semantic_key``;
* a node carrying any field outside the frozen node field set --
  in particular any code-like field (``code``, ``expression``,
  ``script``, ``eval``, ``function``, ``command``, ...) -- because
  the restricted DSL has no place to put executable code;
* a node declaring an explicit outcome/return, above all
  ``"UNVERIFIABLE"``: nodes have no outcome channel for that value;
  ``UNVERIFIABLE`` is a trace-level engine verdict, never a node
  result (see ``engine/__init__.py``);
* ``branches`` on a non-conditional node, or branch keys outside
  ``{"true", "false"}``;
* ``entry_node`` not a declared node, zero or multiple ``start``
  nodes, zero ``terminal`` nodes, a ``terminal`` node with a
  non-null ``next``, or an edge referencing an undeclared node --
  these are reported by :func:`validate_graph` but are NOT hard
  problems for a *resume*: the frozen mutation cases legitimately
  produce them (M02 deletes an already-completed ``start`` node,
  leaving zero starts; a deleted node's predecessor is left with
  ``next=None``), and the S0 minimal engine resumes such graphs
  fine -- the walk then blocks with a reason and first fork, or
  reaches the terminal, exactly as S0 did. The engine therefore
  only treats the codes in :data:`RESUME_HARD_PROBLEM_CODES` as
  ``unverifiable``; see :func:`resume_hard_problems`.
* unknown pause position / pending-action kind;
* state property type outside the frozen seven-type set;
* tool contract missing ``operation_id`` / ``mock_result``,
  duplicate ``operation_id``, or a mock status outside
  ``{"ok", "error"}``.

Validation is pure and deterministic: same input, same problems,
in a fixed order.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CONTRACT_VERSION = "resumematrix/v1"

ALLOWED_NODE_KINDS = frozenset(
    {"start", "task", "conditional", "approval", "tool", "terminal"})
ALLOWED_PAUSE_POSITIONS = frozenset(
    {"BEFORE_NODE", "AFTER_NODE", "WAITING_APPROVAL",
     "WAITING_TOOL_RESULT", "BEFORE_TOOL_DISPATCH", "AFTER_TOOL_RESULT"})
ALLOWED_PENDING_KINDS = frozenset(
    {"none", "tool_dispatch", "tool_result", "approval"})
ALLOWED_STATE_TYPES = frozenset(
    {"string", "integer", "number", "boolean", "array", "object", "null"})
ALLOWED_MOCK_STATUSES = frozenset({"ok", "error"})

# Frozen graph templates (contracts/GRAPH_CONTRACT.md §4).
GRAPH_TEMPLATES = ("G01-linear", "G02-conditional", "G03-approval",
                   "G04-tool-chain")

MAX_NODES = 64
MAX_EDGES = 128
MAX_READS_WRITES_PER_NODE = 32
MAX_STEPS = 64
MAX_STATE_KEYS = 128
MAX_TOOL_PARAMETERS = 64

_NODE_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")
_GRAPH_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
_SEMVER_RE = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_STATE_KEY_RE = re.compile(r"^[a-z][a-zA-Z0-9_]{0,63}$")
_OP_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]+\.v[0-9]+$")

# Fields a frozen GraphNode may carry. Anything else -- above all
# anything that could smuggle executable code or an explicit outcome
# -- is a hard problem.
_NODE_FIELDS = frozenset(
    {"node_id", "semantic_key", "kind", "reads", "writes", "next",
     "branches"})
# Fields that look like code / an executable payload / an explicit
# node outcome. Listed explicitly so the rejection reason names them.
_CODE_LIKE_FIELDS = frozenset(
    {"code", "expression", "expr", "script", "eval", "exec", "function",
     "callback", "handler", "command", "shell", "source", "lambda",
     "python", "javascript", "js"})
_OUTCOME_FIELDS = frozenset({"returns", "return", "outcome", "result"})


@dataclass(frozen=True)
class ValidationProblem:
    """One hard validation problem. ``code`` is stable for tests."""

    code: str
    message: str
    node_id: str | None = None

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message


@dataclass
class ValidationReport:
    """Result of validating one input object."""

    valid: bool
    problems: list = field(default_factory=list)

    def __bool__(self) -> bool:
        return self.valid


# Problem codes that make a graph uninterpretable for a resume
# (engine -> ``unverifiable``). All other validate_graph codes are
# contract-shape notes the walk handles with S0 semantics (blocked
# with a reason, or terminal reached): start_count, no_terminal,
# terminal_next_not_null, bad_entry_node, edge_unknown_node,
# bad_edge_condition, edge_not_object.
RESUME_HARD_PROBLEM_CODES = frozenset({
    "graph_not_object", "bad_contract_version", "bad_graph_id",
    "bad_graph_version", "graph_no_nodes", "too_many_nodes",
    "too_many_edges", "edges_not_array", "node_not_object",
    "node_code_field", "node_explicit_outcome",
    "node_explicit_unverifiable", "node_unknown_field", "bad_node_id",
    "duplicate_node_id", "bad_semantic_key", "duplicate_semantic_key",
    "unsupported_node_kind", "bad_reads", "bad_writes",
    "too_many_reads", "too_many_writes", "duplicate_reads",
    "duplicate_writes", "bad_reads_key", "bad_writes_key",
    "branches_on_non_conditional", "bad_branches", "bad_branch_key",
})


def resume_hard_problems(report):
    """The subset of a graph report that blocks a resume as unverifiable."""
    return [p for p in report.problems
            if p.code in RESUME_HARD_PROBLEM_CODES]


def _problem(code, message, node_id=None):
    return ValidationProblem(code=code, message=message, node_id=node_id)


def validate_graph(graph) -> ValidationReport:
    """Validate a graph dict against the frozen Graph contract."""
    problems = []
    if not isinstance(graph, dict):
        return ValidationReport(False, [_problem(
            "graph_not_object", "graph must be a JSON object")])
    if graph.get("contract_version") != CONTRACT_VERSION:
        problems.append(_problem(
            "bad_contract_version",
            "graph contract_version must be 'resumematrix/v1'"))
    graph_id = graph.get("graph_id")
    if not isinstance(graph_id, str) or not _GRAPH_ID_RE.match(graph_id):
        problems.append(_problem("bad_graph_id",
                                 f"bad graph_id {graph_id!r}"))
    version = graph.get("graph_version")
    if not isinstance(version, str) or not _SEMVER_RE.match(version):
        problems.append(_problem("bad_graph_version",
                                 f"graph_version must be semver, got {version!r}"))
    nodes_list = graph.get("nodes")
    if not isinstance(nodes_list, list) or not nodes_list:
        problems.append(_problem("graph_no_nodes", "graph has no nodes"))
        return ValidationReport(False, problems)
    if len(nodes_list) > MAX_NODES:
        problems.append(_problem(
            "too_many_nodes", f"graph has {len(nodes_list)} nodes, max {MAX_NODES}"))
    edges = graph.get("edges") or []
    if not isinstance(edges, list):
        problems.append(_problem("edges_not_array", "graph edges must be an array"))
        edges = []
    elif len(edges) > MAX_EDGES:
        problems.append(_problem(
            "too_many_edges", f"graph has {len(edges)} edges, max {MAX_EDGES}"))

    seen_ids: set = set()
    seen_semantic: set = set()
    starts = 0
    terminals = 0
    node_ids: set = set()
    for node in nodes_list:
        if not isinstance(node, dict):
            problems.append(_problem("node_not_object", "graph node must be an object"))
            continue
        node_id = node.get("node_id")
        # --- No arbitrary code, no explicit node outcome. ---
        extra = set(node) - _NODE_FIELDS
        if extra:
            code_like = sorted(extra & _CODE_LIKE_FIELDS)
            outcome = sorted(extra & _OUTCOME_FIELDS)
            if code_like:
                problems.append(_problem(
                    "node_code_field",
                    f"node {node_id!r} carries code-like field(s) "
                    f"{', '.join(code_like)}; restricted DSL executes no "
                    f"arbitrary code", node_id))
            elif outcome:
                problems.append(_problem(
                    "node_explicit_outcome",
                    f"node {node_id!r} declares explicit outcome field(s) "
                    f"{', '.join(outcome)}; nodes may not return a verdict",
                    node_id))
            else:
                problems.append(_problem(
                    "node_unknown_field",
                    f"node {node_id!r} carries unknown field(s) "
                    f"{', '.join(sorted(extra))}", node_id))
        # A node value that literally is UNVERIFIABLE is never a legal
        # node result: UNVERIFIABLE is a trace-level engine verdict.
        for key, value in node.items():
            if isinstance(value, str) and value == "UNVERIFIABLE":
                problems.append(_problem(
                    "node_explicit_unverifiable",
                    f"node {node_id!r} field {key!r} is 'UNVERIFIABLE'; "
                    f"nodes may not explicitly return UNVERIFIABLE",
                    node_id))
        if not isinstance(node_id, str) or not _NODE_ID_RE.match(node_id or ""):
            problems.append(_problem(
                "bad_node_id", f"bad node_id {node_id!r}", node_id))
            continue
        node_ids.add(node_id)
        if node_id in seen_ids:
            problems.append(_problem(
                "duplicate_node_id", f"duplicate node_id {node_id!r}", node_id))
        seen_ids.add(node_id)
        semantic = node.get("semantic_key")
        if not isinstance(semantic, str) or not semantic:
            problems.append(_problem(
                "bad_semantic_key",
                f"node {node_id!r} has no semantic_key", node_id))
        elif semantic in seen_semantic:
            problems.append(_problem(
                "duplicate_semantic_key",
                f"duplicate semantic_key {semantic!r}", node_id))
        else:
            seen_semantic.add(semantic)
        kind = node.get("kind")
        if kind not in ALLOWED_NODE_KINDS:
            problems.append(_problem(
                "unsupported_node_kind",
                f"unsupported node kind {kind!r} at node {node_id!r}", node_id))
        if kind == "start":
            starts += 1
        if kind == "terminal":
            terminals += 1
            if node.get("next") is not None:
                problems.append(_problem(
                    "terminal_next_not_null",
                    f"terminal node {node_id!r} must have next=null", node_id))
        for field in ("reads", "writes"):
            values = node.get(field)
            if not isinstance(values, list):
                problems.append(_problem(
                    f"bad_{field}",
                    f"node {node_id!r} {field} must be an array", node_id))
            elif len(values) > MAX_READS_WRITES_PER_NODE:
                problems.append(_problem(
                    f"too_many_{field}",
                    f"node {node_id!r} has {len(values)} {field}, "
                    f"max {MAX_READS_WRITES_PER_NODE}", node_id))
            elif len(set(values)) != len(values):
                problems.append(_problem(
                    f"duplicate_{field}",
                    f"node {node_id!r} has duplicate entries in {field}",
                    node_id))
            elif any(not isinstance(v, str) or not _STATE_KEY_RE.match(v)
                     for v in values):
                problems.append(_problem(
                    f"bad_{field}_key",
                    f"node {node_id!r} has a bad state key in {field}",
                    node_id))
        branches = node.get("branches")
        if branches is not None:
            if kind != "conditional":
                problems.append(_problem(
                    "branches_on_non_conditional",
                    f"branches only allowed on conditional nodes, "
                    f"found on {node_id!r}", node_id))
            elif not isinstance(branches, dict):
                problems.append(_problem(
                    "bad_branches",
                    f"node {node_id!r} branches must be an object", node_id))
            else:
                for key in branches:
                    if key not in ("true", "false"):
                        problems.append(_problem(
                            "bad_branch_key",
                            f"node {node_id!r} has branch key {key!r}",
                            node_id))
    if starts != 1:
        problems.append(_problem(
            "start_count", f"graph must have exactly one start node, got {starts}"))
    if terminals < 1:
        problems.append(_problem(
            "no_terminal", "graph must have at least one terminal node"))
    entry = graph.get("entry_node")
    if entry not in node_ids:
        problems.append(_problem(
            "bad_entry_node",
            f"entry_node {entry!r} is not a declared node"))
    for edge in edges:
        if not isinstance(edge, dict):
            problems.append(_problem("edge_not_object", "graph edge must be an object"))
            continue
        if edge.get("from") not in node_ids or edge.get("to") not in node_ids:
            problems.append(_problem(
                "edge_unknown_node",
                f"edge {edge.get('from')!r} -> {edge.get('to')!r} "
                f"references an undeclared node"))
        if edge.get("condition") not in (None, "true", "false"):
            problems.append(_problem(
                "bad_edge_condition",
                f"edge {edge.get('from')!r} -> {edge.get('to')!r} has "
                f"bad condition {edge.get('condition')!r}"))
    return ValidationReport(not problems, problems)


def validate_checkpoint(checkpoint) -> ValidationReport:
    """Validate a checkpoint dict against the frozen Checkpoint contract."""
    problems = []
    if not isinstance(checkpoint, dict):
        return ValidationReport(False, [_problem(
            "checkpoint_not_object", "checkpoint must be a JSON object")])
    if checkpoint.get("contract_version") != CONTRACT_VERSION:
        problems.append(_problem(
            "bad_contract_version",
            "checkpoint contract_version must be 'resumematrix/v1'"))
    if checkpoint.get("paused_at") not in ALLOWED_PAUSE_POSITIONS:
        problems.append(_problem(
            "bad_paused_at",
            f"bad paused_at {checkpoint.get('paused_at')!r}; must be one "
            f"of the six frozen pause positions"))
    paused = checkpoint.get("paused_node_id")
    if not isinstance(paused, str) or not _NODE_ID_RE.match(paused or ""):
        problems.append(_problem(
            "bad_paused_node_id", f"bad paused_node_id {paused!r}"))
    state = checkpoint.get("state")
    if not isinstance(state, dict):
        problems.append(_problem("bad_state", "checkpoint state must be an object"))
    elif len(state) > MAX_STATE_KEYS:
        problems.append(_problem(
            "too_many_state_keys",
            f"checkpoint state has {len(state)} keys, max {MAX_STATE_KEYS}"))
    completed = checkpoint.get("completed_path")
    if not isinstance(completed, list) or len(completed) > MAX_NODES:
        problems.append(_problem(
            "bad_completed_path",
            "checkpoint completed_path must be an array of at most "
            f"{MAX_NODES} node ids"))
    pending = checkpoint.get("pending_action")
    if pending is not None:
        if not isinstance(pending, dict):
            problems.append(_problem(
                "bad_pending_action", "pending_action must be an object or null"))
        elif pending.get("kind") not in ALLOWED_PENDING_KINDS:
            problems.append(_problem(
                "bad_pending_kind",
                f"bad pending_action kind {pending.get('kind')!r}"))
        elif pending.get("kind") in ("tool_dispatch", "tool_result"):
            if not isinstance(pending.get("operation_id"), str) or \
                    not _OP_ID_RE.match(pending.get("operation_id") or ""):
                problems.append(_problem(
                    "bad_pending_operation_id",
                    f"bad pending operation_id {pending.get('operation_id')!r}"))
    return ValidationReport(not problems, problems)


def validate_state_schema(state_schema) -> ValidationReport:
    """Validate a state schema dict (``properties`` + ``required``)."""
    problems = []
    if not isinstance(state_schema, dict):
        return ValidationReport(False, [_problem(
            "schema_not_object", "state schema must be a JSON object")])
    props = state_schema.get("properties")
    if not isinstance(props, dict) or not props:
        problems.append(_problem(
            "bad_schema_properties",
            "state schema must declare at least one property"))
        return ValidationReport(False, problems)
    if len(props) > MAX_STATE_KEYS:
        problems.append(_problem(
            "too_many_schema_keys",
            f"state schema has {len(props)} properties, max {MAX_STATE_KEYS}"))

    def _check_prop(prop, path):
        if not isinstance(prop, dict):
            problems.append(_problem(
                "bad_property", f"property {path} must be an object"))
            return
        ptype = prop.get("type")
        if ptype not in ALLOWED_STATE_TYPES:
            problems.append(_problem(
                "unsupported_state_type",
                f"property {path} has unsupported type {ptype!r}"))
        for key, sub in (prop.get("properties") or {}).items():
            _check_prop(sub, f"{path}.{key}")
        if "items" in prop:
            _check_prop(prop["items"], f"{path}[]")

    for key, prop in props.items():
        if not _STATE_KEY_RE.match(key):
            problems.append(_problem(
                "bad_schema_key", f"state schema key {key!r} has a bad name"))
        _check_prop(prop, key)
    for key in state_schema.get("required") or []:
        if key not in props:
            problems.append(_problem(
                "required_key_undeclared",
                f"required state key {key!r} is not declared in properties"))
    return ValidationReport(not problems, problems)


def validate_tool_contracts(tool_contracts) -> ValidationReport:
    """Validate a list of tool contract dicts."""
    problems = []
    if not isinstance(tool_contracts, list) or not tool_contracts:
        return ValidationReport(False, [_problem(
            "bad_tool_contracts", "tool contracts must be a non-empty array")])
    seen_ops: set = set()
    for contract in tool_contracts:
        if not isinstance(contract, dict):
            problems.append(_problem(
                "tool_not_object", "tool contract must be an object"))
            continue
        name = contract.get("tool_name")
        op = contract.get("operation_id")
        if contract.get("contract_version") != CONTRACT_VERSION:
            problems.append(_problem(
                "bad_contract_version",
                f"tool {name!r} contract_version must be 'resumematrix/v1'"))
        if not isinstance(op, str) or not _OP_ID_RE.match(op or ""):
            problems.append(_problem(
                "bad_operation_id", f"tool {name!r} has bad operation_id {op!r}"))
        elif op in seen_ops:
            problems.append(_problem(
                "duplicate_operation_id", f"duplicate operation_id {op!r}"))
        else:
            seen_ops.add(op)
        schema = contract.get("parameters_schema") or {}
        props = schema.get("properties") or {}
        if len(props) > MAX_TOOL_PARAMETERS:
            problems.append(_problem(
                "too_many_tool_parameters",
                f"tool {name!r} declares {len(props)} parameters, "
                f"max {MAX_TOOL_PARAMETERS}"))
        mock = contract.get("mock_result")
        if not isinstance(mock, dict):
            problems.append(_problem(
                "bad_mock_result",
                f"tool {name!r} has no mock_result object"))
        else:
            if mock.get("status") not in ALLOWED_MOCK_STATUSES:
                problems.append(_problem(
                    "bad_mock_status",
                    f"tool {name!r} mock status {mock.get('status')!r} "
                    f"must be 'ok' or 'error'"))
            if not isinstance(mock.get("payload"), dict):
                problems.append(_problem(
                    "bad_mock_payload",
                    f"tool {name!r} mock payload must be an object"))
    return ValidationReport(not problems, problems)


def build_whitelist(graph, state_schema, tool_contracts):
    """The restricted whitelist a trace was executed under.

    Returned as plain JSON data so it can be stored in the trace:
    allowed node kinds, the graph's node ids + semantic keys, the
    declared state keys, the tool operation ids the engine may call,
    and the six pause positions. Anything outside this whitelist is
    never executed -- it blocks or is unverifiable.
    """
    nodes = graph.get("nodes") or [] if isinstance(graph, dict) else []
    props = state_schema.get("properties") or {} \
        if isinstance(state_schema, dict) else {}
    return {
        "node_kinds": sorted(ALLOWED_NODE_KINDS),
        "node_ids": sorted(n.get("node_id") for n in nodes
                           if isinstance(n, dict) and n.get("node_id")),
        "semantic_keys": sorted(n.get("semantic_key") for n in nodes
                                if isinstance(n, dict) and n.get("semantic_key")),
        "state_keys": sorted(props),
        "tool_operation_ids": sorted(
            c.get("operation_id") for c in (tool_contracts or [])
            if isinstance(c, dict) and c.get("operation_id")),
        "pause_positions": sorted(ALLOWED_PAUSE_POSITIONS),
    }
