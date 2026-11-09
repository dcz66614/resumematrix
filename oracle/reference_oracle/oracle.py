"""P019 T003 -- Independent Python Reference Oracle (resumematrix/v1).

Computes the OLD-version expected resume path for a synthetic checkpoint.

Independence rules (enforced by tests/s0):
- pure Python standard library only;
- never imports anything from ``src/`` (no production engine code);
- never reads production-engine output to build expected values: the
  only ground truth used here is the frozen fixture data handed in
  (old graph, old state schema, old tool contracts, checkpoint) and the
  deterministic rules below. Expected labels / expected paths stored in
  fixtures are checked *against* this module's output by the caller,
  never fed into it.

Semantics (project book SS8.1):
- resume from the checkpoint pause position and walk the OLD graph;
- emit the semantic event sequence
  ``node_enter -> state_read -> [tool_intent] -> state_write -> ... ->
  terminal`` (tool_intent precedes the tool's state_write because the
  write is the mock tool result);
- conditional branches are decided ONLY by a state value already present
  in the checkpoint (``approved``); no model call, no external state;
- tool responses come ONLY from the Mock Tool Contract (``mock_result``).

Resume-start rule (frozen by T002 fixtures):
- BEFORE_NODE / WAITING_APPROVAL / WAITING_TOOL_RESULT /
  BEFORE_TOOL_DISPATCH: start at ``paused_node_id`` itself;
- AFTER_NODE / AFTER_TOOL_RESULT: start at the successor of the paused
  node (conditional successor follows the checkpoint's ``approved``).
"""

from __future__ import annotations

import copy

NODE_KINDS = {"start", "task", "conditional", "approval", "tool", "terminal"}
AFTER_POSITIONS = {"AFTER_NODE", "AFTER_TOOL_RESULT"}
MAX_STEPS = 64


def _successor(node, state):
    """Next node_id after ``node`` under the checkpoint state."""
    if node["kind"] == "conditional":
        branches = node.get("branches") or {}
        branch_key = (node.get("reads") or ["approved"])[0]
        value = state.get(branch_key)
        if not isinstance(value, bool):
            return None, (
                f"conditional branch needs boolean {branch_key!r} in state")
        key = "true" if value else "false"
        if key not in branches:
            return None, f"conditional node {node['node_id']!r} has no {key!r} branch"
        return branches[key], None
    return node.get("next"), None


def _resume_start(checkpoint, nodes):
    """First node_id to enter on resume, or (None, reason)."""
    paused_id = checkpoint.get("paused_node_id")
    if paused_id not in nodes:
        return None, f"paused node {paused_id!r} is not in the old graph"
    if checkpoint.get("paused_at") in AFTER_POSITIONS:
        node = nodes[paused_id]
        nxt, err = _successor(node, checkpoint.get("state") or {})
        if err is not None:
            return None, err
        if nxt is None:
            return None, f"paused node {paused_id!r} has no successor"
        if nxt not in nodes:
            return None, f"successor {nxt!r} of paused node is not in the old graph"
        return nxt, None
    return paused_id, None


def _write_value(key, state, checkpoint, node):
    """Deterministic value a node writes for ``key`` on the old graph.

    - a key already present in the state keeps its value (resume never
      invents a new value for state it already carries);
    - ``approved`` defaults to the pre-set synthetic value ``True``;
    - ``lookup_key`` is derived from the checkpoint id
      (``CP-Gxx-Pyy`` -> ``synthetic-item-yy``), matching the T002
      generator's naming;
    - anything else unseen gets a fixed deterministic default.
    Tool writes are handled separately from the mock contract.
    """
    if key in state:
        return state[key]
    if key == "approved":
        return True
    if key == "lookup_key":
        cp_id = checkpoint.get("checkpoint_id", "")
        suffix = cp_id.rsplit("-P", 1)[-1] if "-P" in cp_id else "01"
        digits = "".join(ch for ch in suffix if ch.isdigit()) or "01"
        return f"synthetic-item-{int(digits):02d}"
    defaults = {
        "request_id": f"REQ-{checkpoint.get('checkpoint_id', 'UNKNOWN')}",
        "retries": 0,
        "score": 4.0,
        "run_note": "",
    }
    return defaults.get(key)


def _tool_contract_for(node, tool_contracts):
    """Old tool contract for a tool node: matched by semantic_key."""
    for contract in tool_contracts:
        if contract.get("tool_name") == node.get("semantic_key"):
            return contract
    return None


def _tool_params(node, contract, state, checkpoint):
    """Parameters for a tool call, from the checkpoint state.

    Mirrors the T002 generator rule: the single required parameter takes
    its value from ``state["lookup_key"]`` (falling back to the recorded
    ``lookup_result.item``). The pending action, when the checkpoint is
    paused at this tool node, overrides with its recorded parameters.
    """
    pending = checkpoint.get("pending_action") or {}
    if checkpoint.get("paused_node_id") == node["node_id"] and pending.get(
            "kind") in ("tool_dispatch", "tool_result"):
        return dict(pending.get("parameters") or {})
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


def resume_old(checkpoint, graph, tool_contracts):
    """Compute the old-version expected resume trace for ``checkpoint``.

    Returns a dict with keys: ``checkpoint_id``, ``version`` (old graph
    version), ``status`` (``ok`` / ``unverifiable``), ``events``,
    ``node_path`` (node_enter order), ``terminal_state``,
    ``blocked_reason`` (None when ok) and ``first_fork``.
    """
    cp_id = checkpoint.get("checkpoint_id")
    result = {
        "checkpoint_id": cp_id,
        "version": graph.get("graph_version"),
        "status": "unverifiable",
        "events": [],
        "node_path": [],
        "terminal_state": None,
        "blocked_reason": None,
        "first_fork": None,
    }

    def fail(reason, fork=None):
        result["status"] = "unverifiable"
        result["blocked_reason"] = reason
        result["first_fork"] = fork
        return result

    nodes_list = graph.get("nodes") or []
    if not isinstance(nodes_list, list) or not nodes_list:
        return fail("old graph has no nodes")
    nodes = {}
    for node in nodes_list:
        if node.get("kind") not in NODE_KINDS:
            return fail(
                f"unsupported node kind {node.get('kind')!r} "
                f"at node {node.get('node_id')!r}", node.get("node_id"))
        if node.get("node_id") in nodes:
            return fail(f"duplicate node_id {node.get('node_id')!r}",
                        node.get("node_id"))
        nodes[node["node_id"]] = node
    if graph.get("entry_node") not in nodes:
        return fail("old graph entry_node is not a declared node")

    state = copy.deepcopy(checkpoint.get("state") or {})
    current, err = _resume_start(checkpoint, nodes)
    if err is not None:
        return fail(err, checkpoint.get("paused_node_id"))

    events = []
    node_path = []
    steps = 0
    while current is not None:
        steps += 1
        if steps > MAX_STEPS:
            return fail("resume walk exceeded step limit (possible cycle)",
                        current)
        node = nodes.get(current)
        if node is None:
            return fail(f"walk reached unknown node {current!r}", current)
        node_path.append(current)
        events.append({"event": "node_enter", "node_id": current,
                       "semantic_key": node.get("semantic_key"),
                       "kind": node.get("kind")})
        for key in node.get("reads") or []:
            if key not in state:
                return fail(
                    f"node {current!r} reads missing state key {key!r}",
                    current)
            events.append({"event": "state_read", "node_id": current,
                           "key": key, "value": copy.deepcopy(state[key])})
        if node.get("kind") == "tool":
            contract = _tool_contract_for(node, tool_contracts or [])
            if contract is None:
                return fail(
                    f"no old tool contract for tool node {current!r}",
                    current)
            params = _tool_params(node, contract, state, checkpoint)
            if params is None:
                return fail(
                    f"cannot derive parameters for tool node {current!r}",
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
                value = _write_value(key, state, checkpoint, node)
                if value is None:
                    return fail(
                        f"cannot determine write value for {key!r} "
                        f"at node {current!r}", current)
                state[key] = copy.deepcopy(value)
                events.append({"event": "state_write", "node_id": current,
                               "key": key,
                               "value": copy.deepcopy(state[key])})
        if node.get("kind") == "terminal":
            events.append({"event": "terminal", "node_id": current})
            result.update({"status": "ok", "events": events,
                           "node_path": node_path,
                           "terminal_state": state})
            return result
        nxt, err = _successor(node, state)
        if err is not None:
            return fail(err, current)
        if nxt is None:
            return fail(f"node {current!r} has no successor", current)
        if nxt not in nodes:
            return fail(f"node {current!r} leads to unknown node {nxt!r}",
                        current)
        current = nxt
    return fail("resume walk ended without reaching a terminal node",
                node_path[-1] if node_path else None)
