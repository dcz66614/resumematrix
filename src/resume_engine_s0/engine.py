"""P019 T003 -- Minimal new-version resume engine (S0).

Reads an immutable copy of a checkpoint and resumes it under a NEW
graph / state schema / tool contract. Stdlib only. Never imports the
Oracle (``oracle/``): the two implementations are separate code.

Blocking is fail-closed: any protected-state loss, type violation,
unresolvable tool identity, invalid pending/recorded tool call, or
missing resume node blocks the resume with a checkable reason and the
earliest fork point, instead of guessing a continuation.

Inputs
------
- ``checkpoint``: a (copy of a) checkpoint dict.
- ``graph``: new-version graph dict.
- ``state_schema``: new-version state schema dict (``properties``).
- ``tool_contracts``: new-version tool contract list.
- ``node_tool_ops``: ``{node_id: {"operation_id": str, "tool_name": str}}``
  -- the stable tool identity each old tool node invokes. Tool identity
  is the ``operation_id``; the name may have changed.
- ``recorded_calls``: tool calls already completed before the pause,
  ``[{node_id, tool_name, operation_id, parameters}]``. A resume
  re-validates them against the new tool contract (M05/M06 convention
  from fixtures/s0/README.md).

Returns a trace dict: ``checkpoint_id``, ``version`` (new graph
version), ``status`` (``ok`` / ``blocked`` / ``unverifiable``),
``events``, ``node_path``, ``terminal_state``, ``blocked_reason``,
``first_fork``, ``state_loss_paths``, ``type_violations``,
``tool_name_mismatches`` (informational: name changed, operation_id
unchanged -- identity is preserved, so this alone never blocks).
"""

from __future__ import annotations

import copy

_KINDS = {"start", "task", "conditional", "approval", "tool", "terminal"}
_AFTER = {"AFTER_NODE", "AFTER_TOOL_RESULT"}
_STEP_LIMIT = 64


def _value_ok(value, prop, path, problems):
    """Check one state value against one (frozen-subset) schema property."""
    ptype = prop.get("type")
    if ptype == "string":
        if not isinstance(value, str):
            problems.append(f"{path}: expected string, got {value!r}")
        else:
            if "minLength" in prop and len(value) < prop["minLength"]:
                problems.append(f"{path}: shorter than minLength")
            if "maxLength" in prop and len(value) > prop["maxLength"]:
                problems.append(f"{path}: longer than maxLength")
    elif ptype == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            problems.append(f"{path}: expected integer, got {value!r}")
        else:
            if "minimum" in prop and value < prop["minimum"]:
                problems.append(f"{path}: below minimum {prop['minimum']}")
            if "maximum" in prop and value > prop["maximum"]:
                problems.append(f"{path}: above maximum {prop['maximum']}")
    elif ptype == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            problems.append(f"{path}: expected number, got {value!r}")
    elif ptype == "boolean":
        if not isinstance(value, bool):
            problems.append(f"{path}: expected boolean, got {value!r}")
    elif ptype == "object":
        if not isinstance(value, dict):
            problems.append(f"{path}: expected object, got {value!r}")
        else:
            for key in prop.get("required", []):
                if key not in value:
                    problems.append(f"{path}: missing required key {key!r}")
            for key, sub in (prop.get("properties") or {}).items():
                if key in value:
                    _value_ok(value[key], sub, f"{path}.{key}", problems)
    elif ptype == "array":
        if not isinstance(value, list):
            problems.append(f"{path}: expected array, got {value!r}")
        elif "items" in prop:
            for i, item in enumerate(value):
                _value_ok(item, prop["items"], f"{path}[{i}]", problems)
    elif ptype == "null":
        if value is not None:
            problems.append(f"{path}: expected null, got {value!r}")
    else:
        problems.append(f"{path}: unsupported type {ptype!r}")


def _params_ok(params, contract):
    """Validate tool-call parameters against a new tool contract."""
    schema = (contract or {}).get("parameters_schema") or {}
    props = schema.get("properties") or {}
    required = schema.get("required") or []
    problems = []
    if not isinstance(params, dict):
        return ["parameters are not an object"]
    for key in required:
        if key not in params:
            problems.append(f"missing required parameter {key!r}")
    if schema.get("additionalProperties") is False:
        for key in params:
            if key not in props:
                problems.append(f"unknown parameter {key!r}")
    for key, value in params.items():
        if key in props:
            _value_ok(value, props[key], f"parameters.{key}", problems)
    return problems


def _next_node(node, state):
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


def _start_node(checkpoint, nodes):
    paused = checkpoint.get("paused_node_id")
    if paused not in nodes:
        return None, f"paused node {paused!r} is not in the new graph"
    if checkpoint.get("paused_at") in _AFTER:
        node = nodes[paused]
        nxt, err = _next_node(node, checkpoint.get("state") or {})
        if err is not None:
            return None, err
        if nxt is None or nxt not in nodes:
            return None, f"paused node {paused!r} has no successor in the new graph"
        return nxt, None
    return paused, None


def _reachable_reads(start, nodes, state):
    """State keys read by the paused node and the resume path from it.

    Starts at the PAUSED node (not the resume-start successor): the
    frozen fixtures define protected state as the paused node's reads
    plus the remaining path's reads, so a key the paused node read is
    protected even for AFTER_* pauses. Follows the deterministic branch
    taken under the current state. Used to decide which state keys are
    protected (a renamed-but-unread key is drift, not a silent loss).
    """
    keys = []
    seen = set()
    current = start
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
    defaults = {"request_id": f"REQ-{checkpoint.get('checkpoint_id', 'UNKNOWN')}",
                "retries": 0, "score": 4.0, "run_note": ""}
    return defaults.get(key)


def _derive_params(node, contract, state):
    """Parameters for a freshly dispatched tool call on the new graph.

    The single required parameter takes its value from
    ``state["lookup_key"]`` (falling back to the recorded
    ``lookup_result.item``), the same rule the fixtures were built with.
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


def resume_new(checkpoint, graph, state_schema, tool_contracts,
               node_tool_ops, recorded_calls=None):
    """Resume ``checkpoint`` under the NEW contracts. See module docstring."""
    recorded_calls = recorded_calls or []
    trace = {
        "checkpoint_id": checkpoint.get("checkpoint_id"),
        "version": graph.get("graph_version"),
        "status": "blocked",
        "events": [],
        "node_path": [],
        "terminal_state": None,
        "blocked_reason": None,
        "first_fork": None,
        "state_loss_paths": [],
        "type_violations": [],
        "tool_name_mismatches": [],
    }

    def block(reason, fork=None):
        trace["status"] = "blocked"
        trace["blocked_reason"] = reason
        trace["first_fork"] = fork
        return trace

    def unverifiable(reason, fork=None):
        trace["status"] = "unverifiable"
        trace["blocked_reason"] = reason
        trace["first_fork"] = fork
        return trace

    nodes_list = graph.get("nodes") or []
    if not isinstance(nodes_list, list) or not nodes_list:
        return unverifiable("new graph has no nodes")
    nodes = {}
    for node in nodes_list:
        if node.get("kind") not in _KINDS:
            return unverifiable(
                f"unsupported node kind {node.get('kind')!r} "
                f"at node {node.get('node_id')!r}", node.get("node_id"))
        if node.get("node_id") in nodes:
            return unverifiable(f"duplicate node_id {node.get('node_id')!r}",
                                node.get("node_id"))
        nodes[node["node_id"]] = node

    props = (state_schema or {}).get("properties") or {}
    state = copy.deepcopy(checkpoint.get("state") or {})

    # 1. Resume start + protected reads (decides what counts as loss).
    start, err = _start_node(checkpoint, nodes)
    if err is not None:
        return block(err, checkpoint.get("paused_node_id"))
    protected = _reachable_reads(checkpoint.get("paused_node_id"),
                                 nodes, state)

    # 2. Whole-state check against the new schema. Unknown keys that are
    #    protected reads are silent-loss candidates -> block. Unknown
    #    keys never read on the resume path are drift, not loss.
    violations = []
    loss = []
    for key, value in state.items():
        if key in props:
            _value_ok(value, props[key], f"$.state.{key}", violations)
        elif key in protected:
            loss.append(f"$.state.{key}")
    if loss:
        trace["state_loss_paths"] = loss
        return block(
            "protected state key(s) " + ", ".join(loss) +
            " not present in the new state schema; value would be lost",
            start)
    if violations:
        trace["type_violations"] = violations
        return block("state value violates the new state schema: " +
                     "; ".join(violations), start)

    # 3. Re-validate recorded (already completed) tool calls against the
    #    new tool contract. Identity is operation_id; a name change with
    #    the same operation_id is recorded, not blocking.
    by_op = {c.get("operation_id"): c for c in (tool_contracts or [])}
    mismatches = []
    for call in recorded_calls:
        op = call.get("operation_id")
        contract = by_op.get(op)
        if contract is None:
            return block(
                f"recorded tool call for operation {op!r} cannot be "
                f"attributed to any tool in the new contract",
                call.get("node_id"))
        if contract.get("tool_name") != call.get("tool_name"):
            mismatches.append({
                "node_id": call.get("node_id"),
                "operation_id": op,
                "old_tool_name": call.get("tool_name"),
                "new_tool_name": contract.get("tool_name")})
        problems = _params_ok(call.get("parameters") or {}, contract)
        if problems:
            return block(
                "recorded tool call for "
                f"{call.get('tool_name')!r} is invalid under the new "
                f"contract: {'; '.join(problems)}", call.get("node_id"))
    trace["tool_name_mismatches"] = mismatches

    # 4. Walk the new graph from the resume start.
    events = []
    node_path = []
    current = start
    steps = 0
    while current is not None:
        steps += 1
        if steps > _STEP_LIMIT:
            return unverifiable(
                "resume walk exceeded step limit (possible cycle)", current)
        node = nodes.get(current)
        if node is None:
            return block(f"walk reached unknown node {current!r}", current)
        node_path.append(current)
        events.append({"event": "node_enter", "node_id": current,
                       "semantic_key": node.get("semantic_key"),
                       "kind": node.get("kind")})
        for key in node.get("reads") or []:
            if key not in props:
                trace["state_loss_paths"] = [f"$.state.{key}"]
                trace["events"] = events
                trace["node_path"] = node_path
                return block(
                    f"node {current!r} reads state key {key!r} which is "
                    f"not in the new state schema", current)
            if key not in state:
                trace["state_loss_paths"] = [f"$.state.{key}"]
                trace["events"] = events
                trace["node_path"] = node_path
                return block(
                    f"node {current!r} reads missing state key {key!r}",
                    current)
            events.append({"event": "state_read", "node_id": current,
                           "key": key,
                           "value": copy.deepcopy(state[key])})
        if node.get("kind") == "tool":
            binding = (node_tool_ops or {}).get(current)
            if binding is None:
                trace["events"] = events
                trace["node_path"] = node_path
                return unverifiable(
                    f"no tool binding for tool node {current!r}", current)
            contract = by_op.get(binding.get("operation_id"))
            if contract is None:
                trace["events"] = events
                trace["node_path"] = node_path
                return block(
                    f"tool node {current!r} operation "
                    f"{binding.get('operation_id')!r} is not in the new "
                    f"tool contract", current)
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
                    return block(
                        f"pending tool call operation "
                        f"{pending.get('operation_id')!r} does not match "
                        f"tool node {current!r}", current)
                params = dict(pending.get("parameters") or {})
            else:
                params = _derive_params(node, contract, state)
                if params is None:
                    trace["events"] = events
                    trace["node_path"] = node_path
                    return block(
                        f"cannot derive parameters for tool node {current!r}",
                        current)
            problems = _params_ok(params, contract)
            if problems:
                trace["events"] = events
                trace["node_path"] = node_path
                return block(
                    f"tool call for {contract.get('tool_name')!r} is invalid "
                    f"under the new contract: {'; '.join(problems)}",
                    current)
            events.append({"event": "tool_intent", "node_id": current,
                           "tool_name": contract.get("tool_name"),
                           "operation_id": contract.get("operation_id"),
                           "parameters": copy.deepcopy(params)})
            mock = (contract.get("mock_result") or {}).get("payload")
            for key in node.get("writes") or []:
                state[key] = copy.deepcopy(mock)
                events.append({"event": "state_write", "node_id": current,
                               "key": key,
                               "value": copy.deepcopy(state[key])})
        else:
            for key in node.get("writes") or []:
                value = _fresh_write(key, state, checkpoint)
                if value is None:
                    trace["events"] = events
                    trace["node_path"] = node_path
                    return unverifiable(
                        f"cannot determine write value for {key!r} "
                        f"at node {current!r}", current)
                state[key] = copy.deepcopy(value)
                events.append({"event": "state_write", "node_id": current,
                               "key": key,
                               "value": copy.deepcopy(state[key])})
        if node.get("kind") == "terminal":
            events.append({"event": "terminal", "node_id": current})
            trace.update({"status": "ok", "events": events,
                          "node_path": node_path, "terminal_state": state})
            return trace
        nxt, err = _next_node(node, state)
        if err is not None:
            trace["events"] = events
            trace["node_path"] = node_path
            return unverifiable(err, current)
        if nxt is None or nxt not in nodes:
            trace["events"] = events
            trace["node_path"] = node_path
            return block(
                f"node {current!r} has no successor in the new graph",
                current)
        current = nxt
    trace["events"] = events
    trace["node_path"] = node_path
    return block("resume walk ended without reaching a terminal node",
                 node_path[-1] if node_path else None)
