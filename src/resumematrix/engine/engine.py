"""Restricted Graph / Checkpoint resume engine (P019 T004).

Resumes a checkpoint under a NEW graph / state schema / tool
contract. Stdlib only; never imports ``oracle/`` or
``src/resume_engine_s0/``.

Semantics (frozen by the S0 minimal engine and the fixtures):

* Resume start: ``BEFORE_NODE`` / ``WAITING_APPROVAL`` /
  ``WAITING_TOOL_RESULT`` / ``BEFORE_TOOL_DISPATCH`` start at the
  paused node itself; ``AFTER_NODE`` / ``AFTER_TOOL_RESULT`` start
  at its successor (a conditional successor follows the
  checkpoint's ``approved`` value).
* Event order per node: ``node_enter`` -> ``state_read`` (one per
  declared read, in order) -> ``tool_intent`` (tool nodes only,
  before the tool's ``state_write`` -- the write *is* the mock
  result) -> ``state_write`` (one per declared write) -> ``terminal``
  on the terminal node. This is the causal order the Oracle and
  the S0 engine both use (S0 report, honest note 3).
* Conditional branches are decided ONLY by a state value already
  present in the checkpoint. No model call, no external state.
* Protected state = the state keys read by the paused node plus
  the keys read on the remaining resume path (first-read order).
  A protected key missing from the new schema, or a protected
  value violating the new schema, blocks -- it is never silently
  dropped. A key never read on the resume path is drift, not loss.
* Tool identity is ``operation_id``. A renamed tool (same
  operation_id) is recorded in ``tool_name_mismatches``, never
  silently accepted and never blocked for the name alone.
* Recorded (already completed) tool calls are re-validated
  against the new tool contract (M05/M06 convention from
  ``fixtures/s0/README.md``): an unresolvable operation_id or an
  invalid parameter set blocks.
* A pending tool call at the paused tool node re-uses the
  checkpoint's recorded parameters; any other tool node derives
  its single required parameter from ``state["lookup_key"]``
  (falling back to the recorded ``lookup_result.item``).
* Deterministic fresh writes for non-tool nodes keep a value the
  state already carries; otherwise ``approved`` defaults to
  ``True``, ``lookup_key`` is derived from the checkpoint id, and
  ``request_id`` / ``retries`` / ``score`` / ``run_note`` take
  fixed defaults. A write value that cannot be determined is
  ``unverifiable``, never invented.
"""

from __future__ import annotations

import copy
import hashlib
import json

from .mock_tools import MockToolRegistry
from .validation import (
    MAX_STEPS,
    build_whitelist,
    resume_hard_problems,
    validate_checkpoint,
    validate_graph,
    validate_state_schema,
    validate_tool_contracts,
)
from .values import parameter_problems, value_problems

_NODE_KINDS = {"start", "task", "conditional", "approval", "tool", "terminal"}
_AFTER = {"AFTER_NODE", "AFTER_TOOL_RESULT"}

_DEFAULT_WRITES = {"retries": 0, "score": 4.0, "run_note": ""}


def canonical_trace_bytes(trace) -> bytes:
    """Canonical bytes of a trace (sorted keys, UTF-8, no metadata).

    Two runs of the same inputs produce identical bytes; use with
    ``hashlib.sha256`` for the determinism check.
    """
    return json.dumps(trace, indent=2, sort_keys=True,
                      ensure_ascii=False).encode("utf-8") + b"\n"


def canonical_trace_sha256(trace) -> str:
    return hashlib.sha256(canonical_trace_bytes(trace)).hexdigest()


def _next_node(node, state):
    """Successor node_id of ``node`` under ``state``, or (None, err)."""
    if node["kind"] == "conditional":
        branches = node.get("branches") or {}
        branch_key = (node.get("reads") or ["approved"])[0]
        value = state.get(branch_key)
        if not isinstance(value, bool):
            return None, (
                f"conditional branch needs boolean {branch_key!r} in state")
        key = "true" if value else "false"
        if key not in branches:
            return None, (
                f"conditional node {node['node_id']!r} has no {key!r} branch")
        return branches[key], None
    return node.get("next"), None


def resume_start(checkpoint, nodes):
    """First node_id to enter on resume, or (None, reason).

    ``nodes`` is a ``{node_id: node}`` mapping. AFTER_* positions
    start at the paused node's successor; every other position
    starts at the paused node itself.
    """
    paused = checkpoint.get("paused_node_id")
    if paused not in nodes:
        return None, f"paused node {paused!r} is not in the new graph"
    if checkpoint.get("paused_at") in _AFTER:
        node = nodes[paused]
        nxt, err = _next_node(node, checkpoint.get("state") or {})
        if err is not None:
            return None, err
        if nxt is None or nxt not in nodes:
            return None, (
                f"paused node {paused!r} has no successor in the new graph")
        return nxt, None
    return paused, None


def protected_state_keys(checkpoint, nodes, state):
    """State keys protected on the resume path (first-read order).

    Starts at the PAUSED node (not the resume-start successor):
    a key the paused node read is protected even for AFTER_*
    pauses. Follows the deterministic branch taken under the
    current state.
    """
    keys = []
    seen = set()
    current = checkpoint.get("paused_node_id")
    while current is not None and current not in seen and current in nodes:
        seen.add(current)
        node = nodes[current]
        for key in node.get("reads") or []:
            if key not in keys:
                keys.append(key)
        nxt, err = _next_node(node, state)
        if err is not None:
            break
        current = nxt
    return keys


def _fresh_write(key, state, checkpoint):
    """Deterministic value for a non-tool write on the new graph."""
    if key in state:
        return state[key]
    if key == "approved":
        return True
    if key == "lookup_key":
        cp_id = checkpoint.get("checkpoint_id", "")
        suffix = cp_id.rsplit("-P", 1)[-1] if "-P" in cp_id else "01"
        digits = "".join(ch for ch in suffix if ch.isdigit()) or "01"
        return f"synthetic-item-{int(digits):02d}"
    if key == "request_id":
        return f"REQ-{checkpoint.get('checkpoint_id', 'UNKNOWN')}"
    return _DEFAULT_WRITES.get(key)


def _derive_params(contract, state):
    """Parameters for a freshly dispatched tool call.

    The single required parameter takes its value from
    ``state["lookup_key"]`` (falling back to the recorded
    ``lookup_result.item``), the same rule the fixtures were built
    with. Returns ``None`` when no parameter can be derived.
    """
    schema = (contract or {}).get("parameters_schema") or {}
    required = list(schema.get("required") or [])
    if len(required) != 1:
        return None
    value = state.get("lookup_key")
    if value is None:
        result = state.get("lookup_result")
        if isinstance(result, dict):
            value = result.get("item")
    if value is None:
        return None
    return {required[0]: value}


class ResumeEngine:
    """Reusable restricted resume engine (one instance, many resumes).

    The engine holds no per-checkpoint state: every :meth:`resume`
    call builds a fresh trace, a fresh :class:`MockToolRegistry`
    and a fresh deep copy of the checkpoint state, so resumes are
    independent and replayable.
    """

    def __init__(self, graph, state_schema, tool_contracts,
                 node_tool_ops):
        self.graph = graph
        self.state_schema = state_schema
        self.tool_contracts = tool_contracts
        self.node_tool_ops = node_tool_ops or {}
        self.graph_report = validate_graph(graph)
        self.schema_report = validate_state_schema(state_schema)
        self.tools_report = validate_tool_contracts(tool_contracts)
        nodes_list = graph.get("nodes") or [] \
            if isinstance(graph, dict) else []
        self.nodes = {n["node_id"]: n for n in nodes_list
                      if isinstance(n, dict) and n.get("node_id")}
        self.whitelist = build_whitelist(
            graph, state_schema, tool_contracts)

    # -- trace scaffolding ------------------------------------------------

    def _new_trace(self, checkpoint):
        return {
            "checkpoint_id": checkpoint.get("checkpoint_id"),
            "version": self.graph.get("graph_version")
            if isinstance(self.graph, dict) else None,
            "status": "blocked",
            "events": [],
            "node_path": [],
            "terminal_state": None,
            "blocked_reason": None,
            "first_fork": None,
            "state_loss_paths": [],
            "type_violations": [],
            "tool_name_mismatches": [],
            "paused_node_id": checkpoint.get("paused_node_id"),
            "pause_position": checkpoint.get("paused_at"),
            "resume_start_node": None,
            "protected_state_keys": [],
            "whitelist": copy.deepcopy(self.whitelist),
            "mock_tool_calls": [],
            "step_count": 0,
        }

    def _unverifiable(self, trace, reason, fork=None, registry=None):
        trace["status"] = "unverifiable"
        trace["blocked_reason"] = reason
        trace["first_fork"] = fork
        if registry is not None:
            trace["mock_tool_calls"] = registry.to_list()
        return trace

    def _blocked(self, trace, reason, fork=None, registry=None):
        trace["status"] = "blocked"
        trace["blocked_reason"] = reason
        trace["first_fork"] = fork
        if registry is not None:
            trace["mock_tool_calls"] = registry.to_list()
        return trace

    def _first_problem(self, *reports):
        for report in reports:
            if not report.valid and report.problems:
                return report.problems[0]
        return None

    # -- main entry -------------------------------------------------------

    def resume(self, checkpoint, recorded_calls=None):
        """Resume ``checkpoint`` (a copy is taken; input is not mutated).

        Returns a trace dict; see the module docstring for its shape.
        ``recorded_calls`` are the tool calls already completed
        before the pause (``[{node_id, tool_name, operation_id,
        parameters}]``); they are re-validated against the new tool
        contract.
        """
        recorded_calls = recorded_calls or []
        checkpoint = copy.deepcopy(checkpoint)
        trace = self._new_trace(checkpoint)
        registry = MockToolRegistry(self.tool_contracts)

        # 0. Hard validation: uninterpretable input is unverifiable.
        #    Graph-shape notes (start count, entry node, edges) are
        #    NOT hard: the walk handles them with S0 semantics.
        hard = resume_hard_problems(self.graph_report)
        problem = hard[0] if hard else self._first_problem(
            self.schema_report, self.tools_report)
        if problem is not None:
            return self._unverifiable(
                trace, problem.message, problem.node_id or
                checkpoint.get("paused_node_id"), registry)
        cp_report = validate_checkpoint(checkpoint)
        if not cp_report.valid:
            problem = cp_report.problems[0]
            return self._unverifiable(
                trace, problem.message, problem.node_id or
                checkpoint.get("paused_node_id"), registry)

        nodes = self.nodes
        props = (self.state_schema or {}).get("properties") or {}
        state = copy.deepcopy(checkpoint.get("state") or {})

        # 1. Resume start + protected reads (decides what counts as loss).
        start, err = resume_start(checkpoint, nodes)
        if err is not None:
            return self._blocked(
                trace, err, checkpoint.get("paused_node_id"), registry)
        trace["resume_start_node"] = start
        protected = protected_state_keys(checkpoint, nodes, state)
        trace["protected_state_keys"] = list(protected)

        # 2. Whole-state check against the new schema. Unknown keys
        #    that are protected reads are silent-loss candidates ->
        #    block. Unknown keys never read on the resume path are
        #    drift, not loss.
        violations = []
        loss = []
        for key, value in state.items():
            if key in props:
                violations.extend(
                    value_problems(value, props[key], f"$.state.{key}"))
            elif key in protected:
                loss.append(f"$.state.{key}")
        if loss:
            trace["state_loss_paths"] = loss
            return self._blocked(
                trace,
                "protected state key(s) " + ", ".join(loss) +
                " not present in the new state schema; value would be lost",
                start, registry)
        if violations:
            trace["type_violations"] = violations
            return self._blocked(
                trace,
                "state value violates the new state schema: " +
                "; ".join(violations), start, registry)

        # 3. Re-validate recorded tool calls against the new tool
        #    contract. Identity is operation_id; a name change with
        #    the same operation_id is recorded, not blocking.
        by_op = {c.get("operation_id"): c
                 for c in (self.tool_contracts or [])}
        mismatches = []
        for call in recorded_calls:
            op = call.get("operation_id")
            contract = by_op.get(op)
            if contract is None:
                return self._blocked(
                    trace,
                    f"recorded tool call for operation {op!r} cannot be "
                    f"attributed to any tool in the new contract",
                    call.get("node_id"), registry)
            if contract.get("tool_name") != call.get("tool_name"):
                mismatches.append({
                    "node_id": call.get("node_id"),
                    "operation_id": op,
                    "old_tool_name": call.get("tool_name"),
                    "new_tool_name": contract.get("tool_name")})
            problems = parameter_problems(
                call.get("parameters") or {}, contract)
            if problems:
                return self._blocked(
                    trace,
                    "recorded tool call for "
                    f"{call.get('tool_name')!r} is invalid under the new "
                    f"contract: {'; '.join(problems)}",
                    call.get("node_id"), registry)
        trace["tool_name_mismatches"] = mismatches

        # 4. Walk the new graph from the resume start.
        events = []
        node_path = []
        current = start
        steps = 0
        while current is not None:
            steps += 1
            trace["step_count"] = steps
            if steps > MAX_STEPS:
                trace["events"] = events
                trace["node_path"] = node_path
                return self._unverifiable(
                    trace,
                    "resume walk exceeded step limit (possible cycle)",
                    current, registry)
            node = nodes.get(current)
            if node is None:
                trace["events"] = events
                trace["node_path"] = node_path
                return self._blocked(
                    trace, f"walk reached unknown node {current!r}",
                    current, registry)
            node_path.append(current)
            events.append({"event": "node_enter", "node_id": current,
                           "semantic_key": node.get("semantic_key"),
                           "kind": node.get("kind")})
            for key in node.get("reads") or []:
                if key not in props:
                    trace["state_loss_paths"] = [f"$.state.{key}"]
                    trace["events"] = events
                    trace["node_path"] = node_path
                    return self._blocked(
                        trace,
                        f"node {current!r} reads state key {key!r} which is "
                        f"not in the new state schema", current, registry)
                if key not in state:
                    trace["state_loss_paths"] = [f"$.state.{key}"]
                    trace["events"] = events
                    trace["node_path"] = node_path
                    return self._blocked(
                        trace,
                        f"node {current!r} reads missing state key {key!r}",
                        current, registry)
                events.append({"event": "state_read", "node_id": current,
                               "key": key,
                               "value": copy.deepcopy(state[key])})
            if node.get("kind") == "tool":
                binding = (self.node_tool_ops or {}).get(current)
                if binding is None:
                    trace["events"] = events
                    trace["node_path"] = node_path
                    return self._unverifiable(
                        trace,
                        f"no tool binding for tool node {current!r}",
                        current, registry)
                contract = by_op.get(binding.get("operation_id"))
                if contract is None:
                    trace["events"] = events
                    trace["node_path"] = node_path
                    return self._blocked(
                        trace,
                        f"tool node {current!r} operation "
                        f"{binding.get('operation_id')!r} is not in the new "
                        f"tool contract", current, registry)
                if contract.get("tool_name") != binding.get("tool_name"):
                    entry = {"node_id": current,
                             "operation_id": binding.get("operation_id"),
                             "old_tool_name": binding.get("tool_name"),
                             "new_tool_name": contract.get("tool_name")}
                    if entry not in mismatches:
                        mismatches.append(entry)
                    trace["tool_name_mismatches"] = mismatches
                pending = checkpoint.get("pending_action") or {}
                if (checkpoint.get("paused_node_id") == current and
                        pending.get("kind") in ("tool_dispatch", "tool_result")):
                    if pending.get("operation_id") != binding.get("operation_id"):
                        trace["events"] = events
                        trace["node_path"] = node_path
                        return self._blocked(
                            trace,
                            f"pending tool call operation "
                            f"{pending.get('operation_id')!r} does not match "
                            f"tool node {current!r}", current, registry)
                    params = dict(pending.get("parameters") or {})
                else:
                    params = _derive_params(contract, state)
                    if params is None:
                        trace["events"] = events
                        trace["node_path"] = node_path
                        return self._blocked(
                            trace,
                            f"cannot derive parameters for tool node {current!r}",
                            current, registry)
                problems = parameter_problems(params, contract)
                if problems:
                    trace["events"] = events
                    trace["node_path"] = node_path
                    return self._blocked(
                        trace,
                        f"tool call for {contract.get('tool_name')!r} is "
                        f"invalid under the new contract: "
                        f"{'; '.join(problems)}", current, registry)
                events.append({"event": "tool_intent", "node_id": current,
                               "tool_name": contract.get("tool_name"),
                               "operation_id": contract.get("operation_id"),
                               "parameters": copy.deepcopy(params)})
                _contract, mock_payload, _status = registry.call(
                    current, binding.get("operation_id"), params,
                    writes=tuple(node.get("writes") or []))
                for key in node.get("writes") or []:
                    state[key] = copy.deepcopy(mock_payload)
                    events.append({"event": "state_write",
                                   "node_id": current, "key": key,
                                   "value": copy.deepcopy(state[key])})
            else:
                for key in node.get("writes") or []:
                    value = _fresh_write(key, state, checkpoint)
                    if value is None:
                        trace["events"] = events
                        trace["node_path"] = node_path
                        return self._unverifiable(
                            trace,
                            f"cannot determine write value for {key!r} "
                            f"at node {current!r}", current, registry)
                    state[key] = copy.deepcopy(value)
                    events.append({"event": "state_write",
                                   "node_id": current, "key": key,
                                   "value": copy.deepcopy(state[key])})
            if node.get("kind") == "terminal":
                events.append({"event": "terminal", "node_id": current})
                trace.update({"status": "ok", "events": events,
                              "node_path": node_path,
                              "terminal_state": state,
                              "mock_tool_calls": registry.to_list()})
                return trace
            nxt, err = _next_node(node, state)
            if err is not None:
                trace["events"] = events
                trace["node_path"] = node_path
                return self._unverifiable(trace, err, current, registry)
            if nxt is None or nxt not in nodes:
                trace["events"] = events
                trace["node_path"] = node_path
                return self._blocked(
                    trace,
                    f"node {current!r} has no successor in the new graph",
                    current, registry)
            current = nxt
        trace["events"] = events
        trace["node_path"] = node_path
        return self._blocked(
            trace, "resume walk ended without reaching a terminal node",
            node_path[-1] if node_path else None, registry)


def resume_new(checkpoint, graph, state_schema, tool_contracts,
               node_tool_ops, recorded_calls=None):
    """Resume ``checkpoint`` under the NEW contracts (drop-in function).

    Same signature as ``resume_engine_s0.resume_new`` so the new
    engine can replace the S0 minimal engine call-for-call. See
    :class:`ResumeEngine` for the trace shape.
    """
    engine = ResumeEngine(graph, state_schema, tool_contracts,
                          node_tool_ops)
    return engine.resume(checkpoint, recorded_calls=recorded_calls)
