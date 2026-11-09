"""Old/new resume-path comparison (P019 T005).

Compares an Oracle old-version expected trace (``reference``) with a
new-engine actual trace (``actual``) and returns a JSON-serialisable
:class:`PathDiff` dict. Stdlib only.

This module operates purely on trace dicts. It never imports the
Oracle (``oracle/``), the production engine
(``src/resumematrix/engine/``), the S0 engine
(``src/resume_engine_s0/``) or the CLI: callers supply the two traces
and, optionally, the frozen protected-state paths and a witness
mapping record. That keeps the comparison independent of how either
trace was produced.

What is compared (the frozen stop condition: this must NOT degenerate
into a JSON Schema Diff):

* **pause / resume start** -- the first node entered on resume
  (``node_path[0]`` on each side; the Oracle and the engine both
  start the walk there), compared by semantic key, not by node id;
* **node routing** -- the full ``node_path`` and the per-node event
  sequence, exact (ids/names/keys) and semantic (``semantic_key`` /
  ``operation_id`` / witness-renamed keys);
* **pending / dispatched tools** -- every ``tool_intent`` event's
  ``operation_id`` (tool identity, never the display name) and its
  parameters, in order; a changed ``operation_id`` or a parameter
  that cannot be mapped back is a routing error, counted in
  ``tool_routing_errors``;
* **protected state** -- the caller-supplied protected state paths
  (``$.state.<key>``) must survive into the actual terminal state
  with an equal value; a loss while the actual trace reports ``ok``
  is a *silent* loss (``silent_state_loss``) and blocks;
* **terminal state / terminal node** -- full key set and value
  comparison of ``terminal_state``, and whether both traces reach a
  terminal node.

Identity rules (frozen contracts):

* a node is identified by its ``semantic_key`` (``node_id`` renames
  are structural, not semantic);
* a tool is identified by its ``operation_id`` (a ``tool_name``
  change alone is never a semantic difference);
* a state/parameter key rename is semantic ONLY when an explicit
  witness mapping (``map_state_key`` / ``map_tool_parameter``) maps
  the new name back to the old name; an unmapped rename is a real
  difference. The witness mapping direction is new -> old:
  ``to_path`` is the new name, ``from_path`` the old name.

Fail-closed: malformed input, a missing trace, a non-``ok`` reference
trace, or an ``unverifiable`` status on either side yields a diff
with ``unverifiable=True`` and ``semantic_equal=False``. The
classifier (``src/resumematrix/classifier/``) must never turn such a
diff into COMPATIBLE.
"""

from __future__ import annotations

import copy

__all__ = [
    "PathDiff",
    "compare_traces",
    "event_signature",
    "semantic_signature",
    "values_equal",
    "witness_key_map",
]

# Trace statuses the comparator understands. Anything else is malformed.
_KNOWN_STATUSES = {"ok", "blocked", "unverifiable"}

# Event kinds the comparator understands. Unknown kinds are kept in
# the exact signature (so they show up as differences) but ignored by
# the semantic signature only if they carry no node/state/tool data;
# in practice the frozen traces only emit the five kinds below.
_EVENT_KINDS = {"node_enter", "state_read", "state_write",
                "tool_intent", "terminal"}


def values_equal(a, b):
    """Strict value equality: bools only equal bools, numbers compare
    numerically (``4 == 4.0``), dicts/lists compare recursively."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return False
        return all(values_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(
            values_equal(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def _last_segment(path):
    """Last ``.``-segment of a ``$.state.<key>`` / ``$.graph...`` path."""
    if not isinstance(path, str):
        return None
    return path.split(".")[-1] if path else None


def witness_key_map(witness):
    """New-name -> old-name maps implied by a witness record.

    Returns ``(state_map, param_map)``. Only the two key-renaming
    witness operations imply a mapping; ``map_node`` /
    ``map_tool_name`` / ``cast_state_value`` imply none (nodes are
    compared by ``semantic_key``, tools by ``operation_id``, casts by
    numeric value equality).
    """
    state_map, param_map = {}, {}
    if not isinstance(witness, dict):
        return state_map, param_map
    op = witness.get("operation")
    if op == "map_state_key":
        new_key = _last_segment(witness.get("to_path"))
        old_key = _last_segment(witness.get("from_path"))
        if new_key and old_key and new_key != old_key:
            state_map[new_key] = old_key
    elif op == "map_tool_parameter":
        new_p = witness.get("to_path")
        old_p = witness.get("from_path")
        if (isinstance(new_p, str) and isinstance(old_p, str)
                and new_p and old_p and new_p != old_p):
            param_map[new_p] = old_p
    return state_map, param_map


def event_signature(trace):
    """Exact event signature: ids, names, keys, values-as-written.

    One tuple per event, in order. Tool intents carry the tool name,
    operation_id and sorted parameters; state events carry node and
    key; terminal events carry the node id.
    """
    sig = []
    for e in (trace or {}).get("events") or []:
        if not isinstance(e, dict):
            sig.append(("malformed-event", repr(e)))
            continue
        kind = e.get("event")
        if kind == "node_enter":
            sig.append(("node_enter", e.get("node_id"),
                        e.get("semantic_key"), e.get("kind")))
        elif kind in ("state_read", "state_write"):
            sig.append((kind, e.get("node_id"), e.get("key")))
        elif kind == "tool_intent":
            params = e.get("parameters") or {}
            items = tuple(sorted(params.items())) if isinstance(params, dict) \
                else (("malformed-parameters", repr(params)),)
            sig.append(("tool_intent", e.get("node_id"),
                        e.get("tool_name"), e.get("operation_id"), items))
        elif kind == "terminal":
            sig.append(("terminal", e.get("node_id")))
        else:
            sig.append(("unknown-event", kind, repr(e)))
    return sig


def semantic_signature(trace, witness=None):
    """Semantic event signature after witness normalisation.

    Node ids become ``semantic_key`` (falling back to the node id),
    tool names disappear (identity is ``operation_id``), state and
    parameter keys are mapped new -> old via the witness, and the
    terminal event carries no node id. Two traces with equal semantic
    signatures took the same semantic path.
    """
    state_map, param_map = witness_key_map(witness)
    sig = []
    for e in (trace or {}).get("events") or []:
        if not isinstance(e, dict):
            sig.append(("malformed-event",))
            continue
        kind = e.get("event")
        if kind == "node_enter":
            sig.append(("node_enter",
                        e.get("semantic_key") or e.get("node_id")))
        elif kind in ("state_read", "state_write"):
            sig.append((kind, state_map.get(e.get("key"), e.get("key"))))
        elif kind == "tool_intent":
            params = e.get("parameters") or {}
            if isinstance(params, dict):
                items = tuple(sorted(
                    (param_map.get(k, k), v) for k, v in params.items()))
            else:
                items = (("malformed-parameters",),)
            sig.append(("tool_intent", e.get("operation_id"), items))
        elif kind == "terminal":
            sig.append(("terminal",))
        else:
            sig.append(("unknown-event", kind))
    return sig


def _semantic_node_path(trace, witness=None):
    """Node path with each node replaced by its semantic key."""
    state_map, _ = witness_key_map(witness)
    _ = state_map
    path = []
    for e in (trace or {}).get("events") or []:
        if isinstance(e, dict) and e.get("event") == "node_enter":
            path.append(e.get("semantic_key") or e.get("node_id"))
    return path


def _tool_intents(trace, witness=None):
    """Ordered tool intents as (operation_id, sorted params, node)."""
    _, param_map = witness_key_map(witness)
    out = []
    for e in (trace or {}).get("events") or []:
        if isinstance(e, dict) and e.get("event") == "tool_intent":
            params = e.get("parameters") or {}
            items = tuple(sorted(
                (param_map.get(k, k), v) for k, v in params.items())) \
                if isinstance(params, dict) else ()
            out.append({"node_id": e.get("node_id"),
                        "tool_name": e.get("tool_name"),
                        "operation_id": e.get("operation_id"),
                        "parameters": dict(items)})
    return out


def _terminal_state(trace, witness=None):
    """Terminal state with keys mapped new -> old via the witness."""
    state_map, _ = witness_key_map(witness)
    raw = (trace or {}).get("terminal_state")
    if not isinstance(raw, dict):
        return None
    return {state_map.get(k, k): v for k, v in raw.items()}


def _malformed_reason(trace, name):
    """Reason string when ``trace`` is not a usable trace dict, else None."""
    if not isinstance(trace, dict):
        return f"{name} trace is not an object"
    for field in ("status", "events", "node_path"):
        if field not in trace:
            return f"{name} trace is missing required field {field!r}"
    if trace.get("status") not in _KNOWN_STATUSES:
        return (f"{name} trace has unknown status "
                f"{trace.get('status')!r}")
    if not isinstance(trace.get("events"), list):
        return f"{name} trace events are not a list"
    if not isinstance(trace.get("node_path"), list):
        return f"{name} trace node_path is not a list"
    for e in trace["events"]:
        if not isinstance(e, dict) or "event" not in e:
            return f"{name} trace contains a malformed event"
    return None


def compare_traces(reference, actual, protected_state_paths=None,
                   witness=None):
    """Compare an Oracle trace (``reference``) with a new-engine trace.

    ``protected_state_paths`` is a list of ``$.state.<key>`` paths
    that must survive the resume (frozen per case in
    ``fixtures/s0/EXPECTED_LABELS.json``); ``witness`` is an optional
    witness mapping record (``operation`` / ``from_path`` /
    ``to_path``) used only for semantic normalisation.

    Returns a JSON-serialisable dict (``PathDiff``) with at least:
    statuses, exact/semantic equality flags, ``first_fork`` (first
    node id where the semantic paths diverge, else None),
    ``differences`` (human-readable strings), terminal-state diffs,
    ``protected_state_loss``, ``silent_state_loss``,
    ``wrong_recovery_node``, ``tool_routing_errors`` and the
    ``tool_intents`` on both sides. Never raises on bad input:
    malformed traces yield ``unverifiable=True``.
    """
    protected = list(protected_state_paths or [])
    diff = {
        "reference_status": None,
        "actual_status": None,
        "unverifiable": False,
        "malformed_reason": None,
        "reference_checkpoint_id": None,
        "actual_checkpoint_id": None,
        "checkpoint_ids_match": None,
        "resume_start_equal": None,
        "resume_start_reference": None,
        "resume_start_actual": None,
        "node_path_exact_equal": False,
        "node_path_semantic_equal": False,
        "node_path_reference": [],
        "node_path_actual": [],
        "first_fork": None,
        "first_divergence_index": None,
        "event_exact_equal": False,
        "event_semantic_equal": False,
        "event_semantic_equal_without_witness": False,
        "exact_equal": False,
        "semantic_equal": False,
        "terminal_state_equal": False,
        "terminal_state_only_reference": [],
        "terminal_state_only_actual": [],
        "terminal_state_changed": [],
        "protected_state_loss": [],
        "reported_state_loss": [],
        "silent_state_loss": False,
        "wrong_recovery_node": False,
        "tool_routing_errors": 0,
        "tool_intent_reference": [],
        "tool_intent_actual": [],
        "tool_intent_operation_ids_equal": False,
        "differences": [],
    }

    ref_bad = _malformed_reason(reference, "reference")
    act_bad = _malformed_reason(actual, "actual")
    if ref_bad is not None or act_bad is not None:
        diff["malformed_reason"] = ref_bad or act_bad
        diff["unverifiable"] = True
        diff["differences"].append(
            "malformed trace input: " + (ref_bad or act_bad))
        if isinstance(reference, dict):
            diff["reference_status"] = reference.get("status")
        if isinstance(actual, dict):
            diff["actual_status"] = actual.get("status")
        return diff

    diff["reference_status"] = reference.get("status")
    diff["actual_status"] = actual.get("status")
    diff["reference_checkpoint_id"] = reference.get("checkpoint_id")
    diff["actual_checkpoint_id"] = actual.get("checkpoint_id")
    diff["checkpoint_ids_match"] = (
        reference.get("checkpoint_id") == actual.get("checkpoint_id"))
    if not diff["checkpoint_ids_match"]:
        diff["differences"].append(
            "checkpoint_id differs: reference="
            f"{reference.get('checkpoint_id')!r} actual="
            f"{actual.get('checkpoint_id')!r}")
    if reference.get("status") != "ok":
        diff["unverifiable"] = True
        diff["differences"].append(
            "reference (Oracle) trace is not ok: status="
            f"{reference.get('status')!r} reason="
            f"{reference.get('blocked_reason')!r}")
    if actual.get("status") == "unverifiable":
        diff["unverifiable"] = True
        diff["differences"].append(
            "actual (new-engine) trace is unverifiable: reason="
            f"{actual.get('blocked_reason')!r}")

    ref_path = list(reference.get("node_path") or [])
    act_path = list(actual.get("node_path") or [])
    diff["node_path_reference"] = ref_path
    diff["node_path_actual"] = act_path
    diff["node_path_exact_equal"] = ref_path == act_path
    ref_sem = _semantic_node_path(reference)
    act_sem = _semantic_node_path(actual)
    diff["node_path_semantic_equal"] = ref_sem == act_sem

    # Resume start: first node entered on each side, by semantic key.
    diff["resume_start_reference"] = ref_sem[0] if ref_sem else None
    diff["resume_start_actual"] = act_sem[0] if act_sem else None
    if ref_sem and act_sem:
        diff["resume_start_equal"] = ref_sem[0] == act_sem[0]
        diff["wrong_recovery_node"] = ref_sem[0] != act_sem[0]
        if diff["wrong_recovery_node"]:
            diff["differences"].append(
                "wrong recovery node: resume starts at semantic node "
                f"{act_sem[0]!r}, expected {ref_sem[0]!r}")
    elif not ref_sem and not act_sem:
        diff["resume_start_equal"] = True
    else:
        diff["resume_start_equal"] = False

    # First fork: first index where the semantic node paths diverge.
    for i, (r, a) in enumerate(zip(ref_sem, act_sem)):
        if r != a:
            diff["first_divergence_index"] = i
            diff["first_fork"] = act_path[i] if i < len(act_path) else None
            diff["differences"].append(
                f"paths diverge at position {i}: reference semantic node "
                f"{r!r}, actual semantic node {a!r} "
                f"(actual node id {diff['first_fork']!r})")
            break
    else:
        if len(ref_sem) != len(act_sem):
            i = min(len(ref_sem), len(act_sem))
            diff["first_divergence_index"] = i
            diff["first_fork"] = act_path[i] if i < len(act_path) else None
            diff["differences"].append(
                f"paths diverge at position {i}: one path ends "
                f"(reference {len(ref_sem)} nodes, actual {len(act_sem)} "
                f"nodes)")
    if not diff["node_path_exact_equal"]:
        diff["differences"].append(
            "node_path differs (exact ids): old=" + ",".join(ref_path)
            + " new=" + ",".join(act_path))

    # Event sequences, exact and semantic (with / without witness).
    ref_exact = event_signature(reference)
    act_exact = event_signature(actual)
    diff["event_exact_equal"] = ref_exact == act_exact
    ref_sem_sig = semantic_signature(reference, witness)
    act_sem_sig = semantic_signature(actual, witness)
    diff["event_semantic_equal"] = ref_sem_sig == act_sem_sig
    diff["event_semantic_equal_without_witness"] = (
        semantic_signature(reference) == semantic_signature(actual))
    if not diff["event_exact_equal"]:
        diff["differences"].append(
            "semantic event sequence differs (node/state/tool events, "
            "exact ids/names/keys)")
    if not diff["event_semantic_equal"]:
        diff["differences"].append(
            "event sequence differs even after semantic normalisation "
            "(semantic_key / operation_id / witness key mapping)")

    # Terminal state (keys mapped new -> old via the witness).
    ref_state = _terminal_state(reference, witness)
    act_state = _terminal_state(actual, witness)
    if ref_state is None or act_state is None:
        diff["terminal_state_equal"] = False
        if actual.get("status") == "ok":
            diff["differences"].append(
                "actual trace reports ok but has no terminal state")
        elif reference.get("status") == "ok":
            diff["differences"].append(
                "actual trace did not reach a terminal state")
    else:
        only_ref = sorted(set(ref_state) - set(act_state))
        only_act = sorted(set(act_state) - set(ref_state))
        changed = sorted(k for k in set(ref_state) & set(act_state)
                         if not values_equal(ref_state[k], act_state[k]))
        diff["terminal_state_only_reference"] = only_ref
        diff["terminal_state_only_actual"] = only_act
        diff["terminal_state_changed"] = changed
        diff["terminal_state_equal"] = (
            not only_ref and not only_act and not changed)
        if only_ref:
            diff["differences"].append(
                "terminal state keys lost: " + ",".join(only_ref))
        if only_act:
            diff["differences"].append(
                "terminal state keys added: " + ",".join(only_act))
        for key in changed:
            diff["differences"].append(
                f"terminal state {key!r} differs: old={ref_state[key]!r} "
                f"new={act_state[key]!r}")

    # Protected state: must survive with an equal value.
    state_map, _ = witness_key_map(witness)
    loss = []
    for path in protected:
        key = _last_segment(path)
        if key is None:
            continue
        if ref_state is None:
            loss.append(path)
            continue
        if act_state is None:
            loss.append(path)
            continue
        # The protected key is named in old terms; the actual state
        # was already mapped new -> old, so compare under the old key.
        if key not in act_state:
            loss.append(path)
        elif key in ref_state and not values_equal(ref_state[key],
                                                   act_state[key]):
            loss.append(path)
    diff["protected_state_loss"] = sorted(set(loss))
    diff["reported_state_loss"] = sorted(set(
        actual.get("state_loss_paths") or []))
    if loss and actual.get("status") == "ok":
        diff["silent_state_loss"] = True
        diff["differences"].append(
            "SILENT protected-state loss while actual trace reports ok: "
            + ",".join(sorted(set(loss))))
    elif loss:
        diff["differences"].append(
            "protected-state loss: " + ",".join(sorted(set(loss))))

    # Tool routing: operation_id sequence + parameters, in order.
    ref_tools = _tool_intents(reference, witness)
    act_tools = _tool_intents(actual, witness)
    diff["tool_intent_reference"] = copy.deepcopy(ref_tools)
    diff["tool_intent_actual"] = copy.deepcopy(act_tools)
    ref_ops = [t["operation_id"] for t in ref_tools]
    act_ops = [t["operation_id"] for t in act_tools]
    diff["tool_intent_operation_ids_equal"] = ref_ops == act_ops
    errors = 0
    if ref_ops != act_ops:
        errors += abs(len(ref_ops) - len(act_ops))
        for r, a in zip(ref_ops, act_ops):
            if r != a:
                errors += 1
        diff["differences"].append(
            "tool routing differs: reference operation_ids="
            + ",".join(str(o) for o in ref_ops)
            + " actual operation_ids=" + ",".join(str(o) for o in act_ops))
    for r, a in zip(ref_tools, act_tools):
        if r["operation_id"] != a["operation_id"]:
            continue
        if r["parameters"] != a["parameters"]:
            errors += 1
            diff["differences"].append(
                "tool parameters differ for operation "
                f"{r['operation_id']!r}: reference={r['parameters']!r} "
                f"actual={a['parameters']!r}")
    diff["tool_routing_errors"] = errors
    if errors and actual.get("status") == "ok":
        diff["differences"].append(
            f"tool mis-routing while actual trace reports ok: "
            f"{errors} routing error(s)")

    # Blocked actual trace: record why (the classifier turns this
    # into INCOMPATIBLE unless a verified witness rescues it).
    if actual.get("status") == "blocked":
        diff["differences"].append(
            "actual (new-engine) trace blocked: "
            f"{actual.get('blocked_reason')!r}")

    ref_raw_state = _terminal_state(reference)
    act_raw_state = _terminal_state(actual)
    exact_state_equal = (
        ref_raw_state is not None and act_raw_state is not None
        and set(ref_raw_state) == set(act_raw_state)
        and all(values_equal(ref_raw_state[k], act_raw_state[k])
                for k in ref_raw_state))
    diff["exact_equal"] = (
        diff["event_exact_equal"] and diff["node_path_exact_equal"]
        and exact_state_equal
        and reference.get("status") == "ok"
        and actual.get("status") == "ok")
    # Semantic equality requires the same semantic events AND the same
    # terminal state AND the same semantic node path (implied by the
    # event sequence, but checked explicitly for clarity).
    diff["semantic_equal"] = (
        diff["event_semantic_equal"] and diff["terminal_state_equal"]
        and diff["node_path_semantic_equal"]
        and reference.get("status") == "ok"
        and actual.get("status") == "ok")
    return diff


# Backwards-friendly alias: a PathDiff is the dict compare_traces returns.
PathDiff = dict
